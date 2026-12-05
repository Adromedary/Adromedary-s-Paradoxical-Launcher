"""
Project Zomboid: what each mod does, and what goes wrong when mods are used together.

Builds the same kind of result as analysis.analyze (an Analysis with facts, issues and file conflicts) so
the Conflicts, Library, Playsets and Crashes tabs work unchanged. The rules come from the game's code
(Build 42.22):

* Files: one map of relative path -> file. The game's files first, then each mod in load order (its
  common folder, then its version folder). A later mod's file with the same path replaces the earlier one
  (or the game's) whole; the game logs `mod "X" overrides <path>`.
* Lua (media/lua/shared, then client; server on servers): the game's files run first, then each mod's in
  load order, every path once, from the winning file. Functions are plain globals: a mod that sets
  ISFoo.bar = function... replaces it for everyone; one that saves the old function first and calls it
  (a hook) keeps the others working. The last one loaded wins when they don't hook.
* Scripts (media/scripts): the game's files, then all mods' files sorted by path (template_ files first).
  An item, recipe... defined again in a later file replaces the earlier definition whole (vehicles merge).
  So which one wins depends on file names, not the load order.
* Translations (media/lua/shared/Translate/<LANG>): later mods win per key.
* fileGuidTable.xml is merged from every mod; one clothing GUID with two different files mixes clothes up.
* tiledef numbers (mod.info) must be unique; maps with the same .lotheader cell conflict (the first in the
  map order wins).
* require= mods load before the mod even when they're off in the list; a missing one means the mod isn't
  loaded at all. versionMin / versionMax outside the game version: not loaded either.
"""
import hashlib
import json
import os
import pickle
import re
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

from app.analysis import analysis as A
from app.analysis import roles as R
from app.games import zomboid as Z

ENGINE = "zomboid"
FACTS_VERSION = 3
KNOWLEDGE_VERSION = 1 + 1  # 3.0 update: Windows line ends
TEXT_LIMIT = 4 * 1024 * 1024           # bigger text files are generated data; not read
# files the game reads from every mod and merges (never replaced by another mod's copy)
MERGED = {"media/registries.lua", "media/perks.txt", "media/fileguidtable.xml", "media/sandbox-options.txt",
          "media/clothing/clothing.xml", "media/hairstyles/hairstyles.xml", "media/hairstyles/beardstyles.xml",
          "media/clothing/clothingdecals.xml", "media/voicestyles/voicestyles.xml"}


def merged_file(rel):
    """Read from every mod and merged by the game (translations, sandbox options, GUID tables...)."""
    return rel in MERGED or rel.startswith("media/lua/shared/translate/") or rel.endswith(("mod.info", "poster.png"))

# ================================================================== issue kinds and what they mean
A.DIAG.update({
    "pz_missing_mod": ("The mod isn't loaded at all: the game skips a mod whose required mods are missing.",
                       "certain", "enable"),
    "pz_unavailable": ("The mod isn't loaded at all.", "certain", "update"),
    "pz_shadowed": ("Your other copy of the mod is ignored: the game uses the first one it finds.", "certain", "choose"),
    "lua_override": ("One mod's version of these functions never runs: the menus, actions or rules it changes "
                     "behave like the other mod's (or break).", "likely", "order"),
    "script_override": ("These items or recipes come from one mod only: the other mod's version of them is "
                        "gone, whatever the load order.", "certain", "compatch"),
    "vanilla_file": ("Usually fine. After a game update its copy of the game file can be outdated and undo "
                     "the game's fixes, or break things the game changed.", "possible", "author"),
    "outdated_copy": ("The game's newer code in that file is replaced by the mod's older copy: fixes and "
                      "features of the current version can be missing.", "likely", "update"),
    "map_overlap": ("Where the maps overlap, only one of them is there; buildings or roads of the other are "
                    "missing.", "certain", "choose"),
    "tiledef_clash": ("Tiles of one mod show up as the other's (or as missing tiles): wrong furniture, walls "
                      "and floors.", "certain", "choose"),
    "pack_missing": ("Missing textures: items, tiles or icons show up blank or as the wrong picture.",
                     "certain", "enable"),
    "guid_clash": ("Clothing of one mod looks like the other's: wrong models or textures on characters and "
                   "zombies.", "likely", "choose"),
    "sandbox_clash": ("One mod's settings page or option replaces the other's.", "likely", "compatch"),
    "loot_wipe": ("Loot one mod adds to containers can disappear: the other mod empties those loot lists.",
                  "likely", "order"),
    "event_removed": ("Something the other mod does at that moment (game start, every hour...) never "
                      "happens.", "likely", "order"),
    "global_clash": ("Both mods use the same global name for different things: errors or one mod's "
                     "code calling the other's.", "possible", "compatch"),
    "patch_override": ("Nothing, as long as the patch loads after the mod it changes.", "certain", "order"),
})
A.ISSUE_KINDS.update({
    "pz_missing_mod": "Needs a mod that isn't there",
    "pz_unavailable": "Won't load in this game version",
    "pz_shadowed": "Same mod ID twice",
    "lua_override": "Same game function replaced by both",
    "script_override": "Same item or recipe defined by both",
    "vanilla_file": "Replaces the game's own files",
    "outdated_copy": "Old copy of a game file",
    "map_overlap": "Maps on the same spot",
    "tiledef_clash": "Same tile number",
    "pack_missing": "Texture pack missing",
    "guid_clash": "Same clothing ID",
    "sandbox_clash": "Same sandbox option",
    "loot_wipe": "Empties loot the other adds",
    "event_removed": "Removes the other's game hooks",
    "global_clash": "Same global name",
    "patch_override": "A patch replacing the other's files",
})
A.PATCHABLE = set(getattr(A, "PATCHABLE", set())) | {"lua_override", "script_override", "file_clash"}

# ================================================================== roles
PZ_ROLES = [
    R.Role("pz_tiles", "Tiles & textures", "#a5682a", "◫", 0, "tile definitions and texture packs other mods use"),
    R.Role("pz_map", "Map", "#8d6e63", "▦", 1, "new map cells, towns or buildings"),
    R.Role("pz_framework", "Framework", "#5f3dc4", "⚙", 2, "shared code other mods build on"),
    R.Role("pz_gameplay", "Gameplay", "#1971c2", "⚔", 3, "changes how the game plays: zombies, skills, health, rules"),
    R.Role("pz_vehicles", "Vehicles", "#d9480f", "➜", 4, "new or changed vehicles"),
    R.Role("pz_items", "Items & weapons", "#c92a2a", "✚", 5, "new or changed items, weapons, food"),
    R.Role("pz_clothing", "Clothing & armor", "#c2255c", "◆", 6, "clothes, bags and armor"),
    R.Role("pz_building", "Building & crafting", "#e67700", "⚒", 7, "recipes, building and crafting"),
    R.Role("pz_traits", "Traits & professions", "#0c8599", "✦", 8, "new or changed traits and professions"),
    R.Role("pz_loot", "Loot", "#5c940d", "⚖", 9, "where items spawn"),
    R.Role("pz_audio", "Music & sound", "#7048e8", "♫", 10, "music and sound"),
    R.Role("pz_anim", "Animations", "#1098ad", "↻", 11, "character animations"),
    R.Role("pz_cosmetic", "Models & textures", "#0b7285", "◐", 12, "looks only: models, textures, icons"),
    R.Role("pz_ui", "Interface & QoL", "#3b5bdb", "▣", 13, "menus, windows and conveniences"),
    R.Role("pz_compatch", "Patch", "#2b8a3e", "⇄", 14, "makes other mods work (together)"),
    R.Role("pz_modpack", "Modpack", "#495057", "⊞", 15, "many mods in one"),
    R.Role("pz_translation", "Translation", "#868e96", "Aä", 16, "texts only"),
    R.Role("pz_b41", "Build 41 only", "#868e96", "41", 17, "made for Build 41: Build 42 doesn't load it"),
]
for _r in PZ_ROLES:
    R.BY_ID[_r.id] = _r
PZ_BY_ID = {r.id: r for r in PZ_ROLES}


# ================================================================== reading Lua (statically)
_LUA_COMMENT = re.compile(r"--\[(=*)\[.*?\]\1\]|--[^\n]*", re.S)
_LUA_LONGSTR = re.compile(r"\[(=*)\[.*?\]\1\]", re.S)
_LUA_STR = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
_NAME = r"[A-Za-z_]\w*"
_DOTTED = rf"{_NAME}(?:\s*[.:]\s*{_NAME}|\s*\[\s*[\"'][^\"'\n]+[\"']\s*\])*"
_FUNC_DEF = re.compile(rf"(?m)^[ \t]*(local[ \t]+)?function[ \t]+({_DOTTED})[ \t]*\(")
_ASSIGN_FN = re.compile(rf"(?m)^[ \t]*(local[ \t]+)?({_DOTTED})[ \t]*=[ \t]*function\b")
_ASSIGN_REF = re.compile(rf"(?m)^[ \t]*({_NAME}(?:\.{_NAME})+)[ \t]*=[ \t]*({_NAME}(?:[.:]{_NAME})*)[ \t]*;?[ \t]*$")
_SAVE = re.compile(rf"(?m)^[ \t]*(?:local[ \t]+)?{_NAME}(?:\.{_NAME})*[ \t]*=[ \t]*({_NAME}(?:\.{_NAME})+)[ \t]*;?[ \t]*$")
_SAVE2 = re.compile(rf"=[ \t]*({_NAME}(?:\.{_NAME})+)[ \t]*(?:,|\}}|$|;|or\b)", re.M)
# kept copies written with brackets (ISFoo["bar"]) or handed to a hook helper: x = Hook(ISFoo.bar, ...)
_SAVE3 = re.compile(rf"=[ \t]*({_NAME}(?:\.{_NAME}|\[[ \t]*[\"'][^\"'\n]+[\"'][ \t]*\])+)[ \t]*(?:,|\}}|$|;|or\b|\))", re.M)
_SAVE_CALL = re.compile(rf"\b\w*(?:[Hh]ook|[Ww]rap|[Pp]atch|[Oo]verride|[Dd]ecorate)\w*[ \t]*\([ \t]*({_NAME}(?:\.{_NAME})+)")
_TABLE_DEF = re.compile(rf"(?m)^({_NAME})[ \t]*=[ \t]*(?:{{|\1[ \t]+or[ \t]+{{|ISBaseObject:derive|ISPanel:derive|"
                        rf"ISPanelJoypad:derive|ISCollapsableWindow:derive|ISUIElement:derive|\w+:derive)")
_REQUIRE = re.compile(r"\brequire[ \t]*\(?[ \t]*[\"']([^\"']+)[\"']")
_EV_ADD = re.compile(rf"\bEvents\.({_NAME})\.Add[ \t]*\(")
_EV_REMOVE = re.compile(rf"\bEvents\.({_NAME})\.Remove[ \t]*\([ \t]*({_DOTTED})")
_ACTIVE = re.compile(r"(?:getActivatedMods\(\)\s*:\s*contains|isModActive|getModInfoByID|ActiveMods\.\w+\(\)\s*:\s*"
                     r"isModActive)\s*\(\s*[\"']\\?([^\"']+)[\"']")
_DIST_ADD = re.compile(r"\b(?:ProceduralDistributions\.list|SuburbsDistributions|Distributions\[\d+\]|"
                       r"VehicleDistributions)\s*(?:\.\s*(\w+)|\[\s*[\"'](\w+)[\"']\s*\])")
_DIST_WIPE = re.compile(r"(?:table\.wipe\s*\(\s*|^[ \t]*)(?:ProceduralDistributions\.list)\s*(?:\.\s*(\w+)|"
                        r"\[\s*[\"'](\w+)[\"']\s*\])\s*(?:\.items\s*)?(?:\)|=\s*\{)", re.M)
_ROOT_USE = re.compile(rf"(?<![\w.:])({_NAME})\s*[.:]\s*{_NAME}")
_LOCALS = re.compile(rf"\blocal[ \t]+(?:function[ \t]+)?({_NAME}(?:[ \t]*,[ \t]*{_NAME})*)")
_PARAMS = re.compile(r"\bfunction\b[^(\n]*\(([^)]*)\)")
_FOR = re.compile(rf"\bfor[ \t]+({_NAME}(?:[ \t]*,[ \t]*{_NAME})*)[ \t]+(?:in|=)")


def _norm_name(s):
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"\[[\"']([^\"']+)[\"']\]", r".\1", s)
    return s.replace(":", ".")


def strip_lua(text):
    """Code without comments and string contents (strings become "")."""
    text = _LUA_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    text = _LUA_LONGSTR.sub(lambda m: '""' + "\n" * m.group(0).count("\n"), text)
    return text


def scan_lua(text):
    """What one Lua file defines and touches (names normalised to dots)."""
    raw = text
    code = strip_lua(text)
    out = {"defs": {}, "saves": set(), "requires": set(), "ev_add": set(), "ev_remove": set(), "optional": set(),
           "dist_add": set(), "dist_wipe": set(), "tables": set(), "roots": set(), "globals": set()}
    local = {"self", "_G"}
    for rx in (_LOCALS, _PARAMS, _FOR):
        for m in rx.finditer(code):
            local.update(x.strip() for x in m.group(1).replace("...", "").split(",") if x.strip())

    def global_name(n):
        return n.split(".", 1)[0] not in local
    for rx in (_FUNC_DEF, _ASSIGN_FN):
        for m in rx.finditer(code):
            if m.group(1):
                continue
            n = _norm_name(m.group(2))
            if not global_name(n):
                continue
            out["defs"][n] = "def"
            if "." not in n:
                out["globals"].add(n)
    for m in _ASSIGN_REF.finditer(code):
        lhs, rhs = _norm_name(m.group(1)), _norm_name(m.group(2))
        if "." in rhs and lhs != rhs and global_name(lhs):
            out["defs"].setdefault(lhs, "ref")         # X.y = Other.func: replaces X.y with another function
    for rx in (_SAVE, _SAVE2, _SAVE3, _SAVE_CALL):
        for m in rx.finditer(code):
            out["saves"].add(_norm_name(m.group(1)))
    nostr = _LUA_STR.sub('""', code)
    for m in _TABLE_DEF.finditer(nostr):
        if m.group(1) not in local:
            out["tables"].add(m.group(1))
    for m in _ROOT_USE.finditer(nostr):
        if m.group(1) not in local:
            out["roots"].add(m.group(1))
    out["requires"] = set(_REQUIRE.findall(code))
    out["ev_add"] = set(_EV_ADD.findall(code))
    # only global handlers: Events.X.Remove(onTick) with a local onTick is the mod's own function, whatever
    # another mod calls its own function
    out["ev_remove"] = {(e, _norm_name(f)) for e, f in _EV_REMOVE.findall(code) if global_name(_norm_name(f))}
    out["optional"] = {x.strip() for x in _ACTIVE.findall(raw)}
    out["dist_add"] = {a or b for a, b in _DIST_ADD.findall(code)}
    out["dist_wipe"] = {a or b for a, b in _DIST_WIPE.findall(code)}
    return out


# ================================================================== reading scripts
_SCRIPT_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)


def scan_scripts(text):
    """{(type, Module.Name): body hash} for every object in a script file (module blocks)."""
    text = _SCRIPT_COMMENT.sub("", text)
    out = {}
    pos = 0
    for mm in re.finditer(r"\bmodule\s+([\w.]+)\s*\{", text):
        if mm.start() < pos:
            continue
        module = mm.group(1)
        i, depth, start = mm.end(), 1, mm.end()
        n = len(text)
        while i < n and depth:
            c = text[i]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            i += 1
        body = text[start:i - 1]
        pos = i
        # objects at the top of the module block
        j, d, hstart = 0, 0, 0
        L = len(body)
        while j < L:
            c = body[j]
            if c == "{":
                if d == 0:
                    header = body[hstart:j].strip().split(",")[-1].strip()
                    obj_start = j + 1
                d += 1
            elif c == "}":
                d -= 1
                if d == 0:
                    toks = header.split()
                    if toks and toks[0] != "imports":
                        typ = toks[0]
                        name = " ".join(toks[1:])
                        if typ == "template" and len(toks) > 2:
                            typ, name = "template " + toks[1], " ".join(toks[2:])
                        if name:
                            obj = re.sub(r"\s+", " ", body[obj_start:j]).strip()
                            out[(typ.lower(), f"{module}.{name}")] = zlib.crc32(obj.encode("utf-8", "replace"))
                    hstart = j + 1
            elif c in ";\n" and d == 0:
                pass
            j += 1
    return out


def scan_translation(rel, text):
    """{key: hash of its text} from a B42 .json or a B41 .txt translation file."""
    out = {}
    if rel.endswith(".json"):
        try:
            d = json.loads(text)
        except ValueError:
            return out
        if isinstance(d, dict):
            for k, v in d.items():
                out[str(k)] = zlib.crc32(str(v).encode("utf-8", "replace"))
        return out
    for m in re.finditer(r'(?m)^\s*([\w.\-]+)\s*=\s*"((?:\\.|[^"\\])*)"', text):
        out[m.group(1)] = zlib.crc32(m.group(2).encode("utf-8", "replace"))
    return out


def scan_guids(text):
    """{GUID: file path} from a fileGuidTable.xml."""
    out = {}
    for m in re.finditer(r"<files>\s*<path>([^<]+)</path>\s*<guid>([^<]+)</guid>\s*</files>", text, re.I):
        out[m.group(2).strip().lower()] = m.group(1).strip().replace("\\", "/").lower()
    return out


def scan_sandbox(text):
    return set(re.findall(r"(?m)^\s*option\s+([\w.]+)\s*\{", _SCRIPT_COMMENT.sub("", text)))


# ================================================================== one mod's facts
class PZFacts(A.ModFacts):
    """ModFacts plus what a Zomboid mod defines."""

    def __init__(self, mod, wid=""):
        super().__init__(mod, wid)
        self.lua = {}             # rel -> scan_lua result (sets turned to sorted lists for pickling)
        self.fn_defs = {}         # function name -> [rel]
        self.saves = set()        # functions it keeps a copy of (hooks)
        self.tables = set()       # global tables it creates
        self.roots = set()        # global names it uses
        self.requires_lua = set()
        self.ev_add, self.ev_remove = set(), set()
        self.optional_ids = set()
        self.dist_add, self.dist_wipe = set(), set()
        self.globals = set()
        self.script_objs = {}     # (type, Module.Name) -> (rel, hash)
        self.trans = {}           # key -> (rel, hash)   English
        self.guids = {}           # guid -> path
        self.sandbox = set()
        self.lotheaders = {}      # map folder -> set of .lotheader names
        self.file_hash = {}       # rel -> hash of its text (text files only)
        self.counts = {}          # what it ships, by area (for roles)
        self.java = False


def _area(rel):
    p = rel.split("/")
    sub = p[1] if len(p) > 2 else ""
    if sub == "lua":
        if len(p) > 3 and p[3] == "translate":
            return "translate"
        side = p[2] if len(p) > 3 else ""
        return {"client": "lua_client", "server": "lua_server", "shared": "lua_shared"}.get(side, "lua_shared")
    if sub == "scripts":
        return "scripts"
    if sub == "maps":
        return "maps"
    if sub in ("texturepacks",) or rel.endswith((".pack", ".tiles")):
        return "tiles"
    if sub in ("textures", "ui", "models", "models_x", "inventory", "items"):
        return "graphics"
    if sub in ("sound", "music") or rel.endswith((".bank", ".ogg", ".wav")):
        return "audio"
    if sub in ("animsets", "anims_x", "actiongroups", "animstates"):
        return "anim"
    if sub == "clothing" or rel.endswith("fileguidtable.xml"):
        return "clothing"
    if sub == "java":
        return "java"
    return "misc"


def _is_text(rel):
    return rel.endswith((".lua", ".txt", ".json", ".xml", ".info"))


def read_facts(m, wid=""):
    """Reads one mod (its text files) into PZFacts."""
    f = PZFacts(m, wid)
    f.description = getattr(m, "description", "") or ""
    for rel in sorted(m.files):
        a = _area(rel)
        f.counts[a] = f.counts.get(a, 0) + 1
        if a == "java":
            f.java = True
        if a == "maps":
            mm = re.match(r"media/maps/([^/]+)/([^/]+)$", rel)
            if mm and mm.group(2).endswith(".lotheader"):
                folder = Z._real_name(m.paths[rel])
                f.lotheaders.setdefault(folder, set()).add(mm.group(2))
            continue
        if not _is_text(rel) or m.sizes.get(rel, 0) > TEXT_LIMIT:
            continue
        try:
            text = Z.read_text(m.paths[rel])
        except OSError:
            continue
        f.file_hash[rel] = zlib.crc32(text.encode("utf-8", "replace"))
        if rel.endswith(".lua"):
            s = scan_lua(text)
            f.lua[rel] = {k: (sorted(v) if isinstance(v, set) else v) for k, v in s.items()}
            for n in s["defs"]:
                f.fn_defs.setdefault(n, []).append(rel)
            f.saves |= s["saves"]
            f.tables |= s["tables"]
            f.roots |= s["roots"]
            f.requires_lua |= s["requires"]
            f.ev_add |= s["ev_add"]
            f.ev_remove |= s["ev_remove"]
            f.optional_ids |= s["optional"]
            f.dist_add |= s["dist_add"]
            f.dist_wipe |= s["dist_wipe"]
            f.globals |= s["globals"]
        elif rel.startswith("media/scripts/") and rel.endswith(".txt"):
            for k, h in scan_scripts(text).items():
                f.script_objs[k] = (rel, h)
        elif "/translate/en/" in rel or rel.endswith(("_en.txt",)):
            for k, h in scan_translation(rel, text).items():
                f.trans[k] = (rel, h)
        elif rel.endswith("fileguidtable.xml"):
            f.guids.update(scan_guids(text))
        elif rel.endswith("sandbox-options.txt"):
            f.sandbox |= scan_sandbox(text)
    f.total = max(1, sum(f.counts.values()))
    return f


# ================================================================== the game's own files
class Vanilla:
    """What the game itself ships (from its media folder), learned once per game version."""

    def __init__(self, install, cache_dir="", game_version=""):
        self.install = install or ""
        self.media = Z.media_dir(self.install)
        self.cache_dir = cache_dir
        self.version = game_version
        self.roots = [self.media] if self.media else []
        self.stamp = f"pz:{game_version}:{int(os.path.getmtime(self.media)) if self.media else 0}"
        self._k = None
        self._lock = threading.Lock()

    def knowledge(self):
        with self._lock:
            if self._k is None:
                self._k = self._load() or self._learn()
            return self._k

    def _cache(self):
        v = re.sub(r"[^\w.]", "_", self.version or "unknown")
        return os.path.join(self.cache_dir, f"pz_knowledge_{v}.pkl") if self.cache_dir else ""

    def _load(self):
        p = self._cache()
        try:
            with open(p, "rb") as fh:
                k = pickle.load(fh)
            if k.get("v") == KNOWLEDGE_VERSION and k.get("stamp") == self.stamp:
                return k
        except Exception:
            pass
        return None

    def _learn(self):
        k = {"v": KNOWLEDGE_VERSION, "stamp": self.stamp, "files": set(), "fns": set(), "tables": set(),
             "objs": {}, "trans": set(), "dist": set()}
        if not self.media:
            return k
        base = os.path.dirname(self.media)
        for root, dirs, files in os.walk(self.media):
            rel_dir = os.path.relpath(root, base).replace(os.sep, "/").lower()
            for fn in files:
                rel = f"{rel_dir}/{fn.lower()}"
                k["files"].add(rel)
                full = os.path.join(root, fn)
                try:
                    if rel.endswith(".lua") and "/translate/" not in rel:
                        s = scan_lua(Z.read_text(full))
                        k["fns"] |= set(s["defs"])
                        k["tables"] |= s["tables"]
                    elif rel.startswith("media/scripts/") and rel.endswith(".txt"):
                        k["objs"].update({o: rel for o in scan_scripts(Z.read_text(full))})
                    elif "/translate/en/" in rel and rel.endswith((".json", ".txt")):
                        k["trans"] |= set(scan_translation(rel, Z.read_text(full)))
                except OSError:
                    continue
        p = self._cache()
        if p:
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p + ".tmp", "wb") as fh:
                    pickle.dump(k, fh, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(p + ".tmp", p)
            except OSError:
                pass
        return k

    def path(self, rel):
        if not self.media:
            return ""
        p = os.path.join(os.path.dirname(self.media), *rel.split("/"))
        if os.path.isfile(p):
            return p
        # the game's files keep their case; ours are lower-case
        d = os.path.dirname(self.media)
        for part in rel.split("/"):
            try:
                hit = next((e for e in os.listdir(d) if e.lower() == part), None)
            except OSError:
                return ""
            if hit is None:
                return ""
            d = os.path.join(d, hit)
        return d if os.path.isfile(d) else ""


_VAN = {}


def vanilla_for(install, cache_dir="", game_version=""):
    key = (os.path.normcase(install or ""), game_version)
    if key not in _VAN:
        _VAN[key] = Vanilla(install, cache_dir, game_version)
    return _VAN[key]


# ================================================================== facts store (so mods are read once)
class FactStore:
    """Each mod's facts on disk (.work/pzfacts), keyed by its folder; read again only when its files change."""

    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def _file(self, m):
        h = hashlib.sha1(os.path.normcase(os.path.abspath(m.folder or m.modfile)).encode("utf-8", "replace"))
        return os.path.join(self.folder, h.hexdigest()[:20] + ".pkl")

    @staticmethod
    def signature(m, van=None):
        return f"{FACTS_VERSION}|{m.key}|{m.sig}|{getattr(m, 'version_dir_name', '')}"

    def has(self, m, van=None):
        try:
            with open(self._file(m), "rb") as fh:
                return pickle.load(fh).get("sig") == self.signature(m)
        except Exception:
            return False

    def load(self, m, wid=""):
        try:
            with open(self._file(m), "rb") as fh:
                head = pickle.load(fh)
                if head.get("sig") != self.signature(m):
                    return None
                state = pickle.load(fh)
        except Exception:
            return None
        f = PZFacts.__new__(PZFacts)
        f.__dict__.update(state)
        f.mod, f.key, f.name, f.wid = m, m.key, m.name, wid
        f.files = set(m.files)
        return f

    def save(self, f):
        state = {k: v for k, v in f.__dict__.items() if k not in ("mod", "role")}
        try:
            p = self._file(f.mod)
            with open(p + ".tmp", "wb") as fh:
                pickle.dump({"sig": self.signature(f.mod)}, fh, protocol=pickle.HIGHEST_PROTOCOL)
                pickle.dump(state, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(p + ".tmp", p)
        except Exception:
            pass

    def prune(self, mods):
        keep = {os.path.basename(self._file(m)) for m in mods}
        try:
            for fn in os.listdir(self.folder):
                if fn.endswith(".pkl") and fn not in keep:
                    os.remove(os.path.join(self.folder, fn))
        except OSError:
            pass


# ================================================================== roles
_LIB = re.compile(r"\b(lib|library|framework|api|core|common|utils?|toolkit|helper)\b", re.I)
_PATCH = re.compile(r"\b(patch|compat\w*|fix(es)?|bridge|tweaks? for|integration|addon|add-on)\b", re.I)
_NAME_HINTS = [
    ("pz_items", re.compile(r"\b(weapons?|guns?|firearms?|ammo|melee|knives|swords?|rifles?|pistols?)\b", re.I), 15,
     "its name says weapons"),
    ("pz_clothing", re.compile(r"\b(armou?r|clothing|clothes|uniforms?|outfits?|jackets?|backpacks?|hair|shirts?|"
                               r"ponchos?|gear|wardrobe)\b", re.I), 15, "its name says clothing"),
    ("pz_audio", re.compile(r"\b(music|moozic|radio|sounds?|voices?|jukebox|mixtape|soundtrack)\b", re.I), 15,
     "its name says music / sound"),
    ("pz_building", re.compile(r"\b(build(ing)?|crafting|craftable|carpentry|construction)\b", re.I), 12,
     "its name says building / crafting"),
    ("pz_traits", re.compile(r"\b(traits?|professions?|occupations?)\b", re.I), 15, "its name says traits"),
    ("pz_loot", re.compile(r"\b(loot|spawns?|distributions?)\b", re.I), 10, "its name says loot"),
    ("pz_gameplay", re.compile(r"\b(npcs?|bandits?|survivors?|companions?|dogs?|a-life)\b", re.I), 12,
     "its name says NPCs / zombies"),
]
_UI = re.compile(r"\b(UI|interface|menu|tooltips?|inventory|hud|map symbols?|sort(ing)?|minimap|moodles?)\b", re.I)
_TRANS = re.compile(r"\b(translation|traducci[oó]n|tradu[cç][aã]o|übersetzung|перевод|翻译|번역|traduction)\b", re.I)


# how much one file of an area says about what a mod is (code is more work per file than a picture)
_AREA_W = {"lua_client": 3.0, "lua_server": 3.0, "lua_shared": 3.0, "scripts": 3.0, "maps": 0.5, "clothing": 1.0,
           "graphics": 0.25, "audio": 0.5, "anim": 0.6, "tiles": 2.0, "translate": 0.4, "java": 2.0, "misc": 0.1}


def classify(f, facts):
    """The mod's role, from what its files are (weighted by area), its mod.info and who needs it."""
    m = f.mod
    c = f.counts
    ev = []

    def add(rid, pts, why):
        ev.append((rid, pts, why))
    if m.layout == "b41" and (not m.game_version or Z.version_int(m.game_version) >= Z.MIN_B42):
        add("pz_b41", 200, "only has the Build 41 layout")
    if m.category == "modpack":
        add("pz_modpack", 60, "its mod.info says modpack")
    wsum = sum(_AREA_W.get(a, 0.1) * n for a, n in c.items()) or 1.0

    def share(*areas):
        return sum(_AREA_W.get(a, 0.1) * c.get(a, 0) for a in areas) / wsum
    lua = c.get("lua_client", 0) + c.get("lua_server", 0) + c.get("lua_shared", 0)
    kinds = {}
    for (typ, _), _v in f.script_objs.items():
        kinds[typ] = kinds.get(typ, 0) + 1
    if c.get("translate", 0) and share("translate") >= 0.9:
        add("pz_translation", 80, "it only ships texts")
    if _TRANS.search(m.name):
        add("pz_translation", 15, "its name says translation")
    cells = sum(len(v) for v in f.lotheaders.values())
    if cells:
        add("pz_map", 20 + min(60, cells * 2) + 40 * share("maps"),
            f"it adds map{'s' if len(m.maps) != 1 else ''} ({', '.join(m.maps[:3])}; {cells} cells)")
    if m.category == "map":
        add("pz_map", 25, "its mod.info says map")
    if m.tiledefs or m.packs or c.get("tiles"):
        add("pz_tiles", 10 + 60 * share("tiles") + (15 if m.tiledefs else 0), "it ships tile definitions / texture packs")
    needed = sum(1 for o in facts.values() if o is not f and m.mod_id in o.mod.require)
    built = sum(1 for o in facts.values() if o is not f and f.key in o.builds_on)
    if needed or built:
        n = max(needed, built)
        add("pz_framework", 20 + 10 * min(n, 4), f"{n} other mod{'s' if n != 1 else ''} need it")
    if _LIB.search(m.name.replace("_", " ")) or re.search(r"lib|api|framework|core", m.mod_id, re.I):
        if lua and not kinds.get("item"):
            add("pz_framework", 50, "a code library by its name")
        elif lua and re.search(r"\b(library|lib|framework|api)\b", m.name.replace("_", " "), re.I):
            add("pz_framework", 40, "a library by its name")
    for rid, rx, pts, why in _NAME_HINTS:
        if rx.search(m.name.replace("_", " ")):
            add(rid, pts, why)
    if m.require and (_PATCH.search(m.name) or len(m.require) >= 2) and len(m.files) <= 40:
        add("pz_compatch", 40 + (20 if _PATCH.search(m.name) and len(m.require) >= 2 else 0),
            "a small mod that requires " + ", ".join(m.require[:2]))
    elif _PATCH.search(m.name) and m.require:
        add("pz_compatch", 25, "its name says patch / fix, and it requires another mod")
    veh = kinds.get("vehicle", 0) + kinds.get("template vehicle", 0)
    veh_lua = sum(1 for r in m.files if r.endswith(".lua") and ("/vehicles/" in r or r.endswith("_spawnlist.lua")
                                                                  or "vehiclezonedistribution" in r))
    n_items = kinds.get("item", 0)
    if veh:                               # one vehicle script is a whole car (unless it's one car among many items)
        add("pz_vehicles", (25 + min(45, veh * 5) if n_items < 10 else 15 + min(30, veh * 3)) +
            20 * share("scripts"), f"{veh} vehicle script{'s' if veh != 1 else ''}")
    if m.category == "vehicle":
        add("pz_vehicles", 25, "its mod.info says vehicle")
    if veh_lua:
        add("pz_vehicles", 10 + min(20, veh_lua * 3), "vehicle spawn / part code")
    if re.search(r"\b(vehicles?|cars?|trucks?|trailers?)\b", m.name, re.I):
        add("pz_vehicles", 10, "its name says vehicle")
    items = kinds.get("item", 0)
    clo = c.get("clothing", 0) + len(f.guids)
    if clo:
        add("pz_clothing", 10 + min(30, clo // 3) + 40 * share("clothing"), f"{clo} clothing files")
    if items:
        add("pz_items", 10 + min(30, items // 2) + 20 * share("scripts"), f"{items} item{'s' if items != 1 else ''}")
    rec = kinds.get("craftrecipe", 0) + kinds.get("recipe", 0) + kinds.get("entity", 0) + kinds.get("fixing", 0)
    if rec:
        add("pz_building", 8 + min(25, rec * 0.7), f"{rec} recipe{'s' if rec != 1 else ''} / buildables")
    models = kinds.get("model", 0)
    if models >= 5 and not items and not veh and lua <= 3:
        add("pz_cosmetic", 30 + min(25, models / 10), f"{models} model definitions")
    if c.get("misc", 0) and not lua and any(r.startswith("media/shaders/") for r in m.files):
        add("pz_cosmetic", 35, "shaders")
    tr = kinds.get("character_trait_definition", 0) + kinds.get("character_profession_definition", 0)
    if tr or {"TraitFactory", "ProfessionFactory", "CharacterTraitDefinition"} & f.roots:
        add("pz_traits", 22 + min(20, tr * 2), "traits or professions")
    if (f.dist_add or f.dist_wipe) and not items and not clo:
        add("pz_loot", 30 + min(40, len(f.dist_add) / 20), "changes loot tables")
    if c.get("audio", 0):
        add("pz_audio", 5 + 60 * share("audio"), "sounds or music")
    if c.get("anim", 0):
        add("pz_anim", 5 + 60 * share("anim"), "animations")
    if c.get("graphics", 0) and not items and not lua and not clo:
        add("pz_cosmetic", 30 + 30 * share("graphics"), "only models and textures")
    if _UI.search(m.name):
        add("pz_ui", 15, "its name says interface")
    if c.get("lua_client", 0) and c.get("lua_client", 0) >= lua * 0.6 and not items and not veh and not clo:
        add("pz_ui", 15 + min(20, c["lua_client"]) + 20 * share("lua_client"), "mostly interface code (client Lua)")
    srv = c.get("lua_server", 0) + c.get("lua_shared", 0)
    if srv or f.sandbox:
        add("pz_gameplay", 8 + min(20, srv + len(f.sandbox)) + 20 * share("lua_server", "lua_shared"),
            "gameplay code" + (" and sandbox options" if f.sandbox else ""))
    if not ev:
        add("pz_gameplay", 1, "no stronger sign")
    best = {}
    for rid, pts, why in ev:
        best[rid] = best.get(rid, 0) + pts
    # a small add-on of one mod (extra textures, a variant, a tweak): it's the same kind of mod as that one
    base = [o for o in facts.values() if o is not f and o.mod.mod_id in m.require]
    top = max(best.values()) if best else 0
    if len(base) == 1 and len(m.files) <= 25 and top < 45 and base[0].role is not None and \
            not _PATCH.search(m.name) and \
            base[0].role.role.id not in ("pz_framework", "pz_b41", "pz_modpack"):
        rid = base[0].role.role.id
        add(rid, 40, f'an add-on for "{base[0].name}"')
        best[rid] = best.get(rid, 0) + 40
    order = sorted(best, key=lambda r: -best[r])
    role = PZ_BY_ID[order[0]]
    sec = [PZ_BY_ID[r] for r in order[1:3] if best[r] >= 20]
    why = "; ".join(w for r, p, w in sorted(ev, key=lambda e: -e[1]) if r == role.id)
    return R.RoleResult(role, why, sec, "", {}, sorted(ev, key=lambda e: -e[1]))


# ================================================================== the analysis
def analyze(mods, game_dir="", workshop=None, workshop_ids=None, stop=None, progress=None, cache_dir="",
            game_version="", store=None, workers=None):
    t0 = time.time()
    prog = progress or (lambda txt, p: None)
    an = A.Analysis()
    an.engine = ENGINE
    gv = game_version or next((getattr(m, "game_version", "") for m in mods if getattr(m, "game_version", "")), "")
    an.game_version = gv
    van = vanilla_for(game_dir, cache_dir, gv)
    prog("Learning the game's own files", 0.02)
    k = van.knowledge()
    an.used_vanilla = bool(van.media)
    wids = workshop_ids or {}
    facts = {}
    todo = []
    for m in mods:
        f = store.load(m, wids.get(m.key, "")) if store is not None else None
        if f is None:
            todo.append(m)
        else:
            facts[m.key] = f
    done = [0]
    lock = threading.Lock()

    def one(m):
        if stop is not None and stop.is_set():
            return None
        f = read_facts(m, wids.get(m.key, ""))
        if store is not None:
            store.save(f)
        with lock:
            done[0] += 1
            prog(f"Reading mods ({done[0]}/{len(todo)}): {m.name}", 0.05 + 0.7 * done[0] / max(1, len(todo)))
        return f
    if todo:
        with ThreadPoolExecutor(max_workers=max(1, min(workers or 4, len(todo)))) as ex:
            for f in ex.map(one, todo):
                if f is not None:
                    facts[f.key] = f
    if stop is not None and stop.is_set():
        return an
    an.facts = {m.key: facts[m.key] for m in mods if m.key in facts}
    for f in an.facts.values():
        f.ws_tags = []
        txt = (workshop or {}).get(f.wid)
        if isinstance(txt, dict):
            f.ws_tags = [t.lower() for t in txt.get("tags", [])]
    prog("Comparing the mods", 0.8)
    _relations(an, k)
    for f in an.facts.values():
        f.role = None
    for f in an.facts.values():
        f.role = classify(f, an.facts)
    for f in an.facts.values():           # add-ons take their base mod's kind (needs the base's role first)
        if len(f.mod.require) == 1:
            f.role = classify(f, an.facts)
    _issues(an, van, k)
    an.seconds = time.time() - t0
    prog("Done", 1.0)
    return an


def _relations(an, k):
    """builds_on / used_by from global tables: a mod using a table only another mod creates."""
    owners = {}
    for f in an.facts.values():
        for t in f.tables:
            if t not in k["tables"]:
                owners.setdefault(t, set()).add(f.key)
    for f in an.facts.values():
        f.builds_on, f.used_by, f.uses_examples, f.optional = {}, {}, {}, {}
    by_id = {f.mod.mod_id: f for f in an.facts.values()}
    for f in an.facts.values():
        for root in f.roots:
            own = owners.get(root)
            if not own or f.key in own or len(own) > 1:
                continue
            o = next(iter(own))
            f.builds_on[o] = f.builds_on.get(o, 0) + 1
            f.uses_examples.setdefault(o, []).append(root)
        for oid in f.optional_ids:
            o = by_id.get(oid)
            if o is not None and o is not f:
                f.optional[o.key] = [oid]
                f.builds_on.pop(o.key, None)
        for rid in f.mod.require:
            o = by_id.get(rid)
            if o is not None:
                f.builds_on[o.key] = max(f.builds_on.get(o.key, 0), 10)
    for f in an.facts.values():
        for o, n in f.builds_on.items():
            if o in an.facts:
                an.facts[o].used_by[f.key] = n


def _pair(a, b):
    return tuple(sorted((a, b)))


def _names(facts, keys):
    return " and ".join(f'"{facts[k].name}"' for k in keys)


def _requires_all(f, by_id, seen=None):
    """Mod IDs this mod requires, directly or through what it requires."""
    seen = set() if seen is None else seen
    for rid in f.mod.require:
        if rid not in seen:
            seen.add(rid)
            o = by_id.get(rid)
            if o is not None:
                _requires_all(o, by_id, seen)
    return seen


def _alnum(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _patcher(a, b, rels, by_id, clash_count):
    """The one of a / b that replaces the other's files on purpose (a patch), or None. Signs: it requires the
    other (or says loadModAfter it); the shared files are named after the other mod (Specific Loot ships
    "70fordescort_containerdistro.lua" for the '70 Ford Escort mod); or it replaces files of many mods (a patch
    pack) while the other replaces nobody's."""
    for x, y in ((a, b), (b, a)):
        if y.mod.mod_id in _requires_all(x, by_id) or y.mod.mod_id in x.mod.load_after:
            return x
    for x, y in ((a, b), (b, a)):
        tag = _alnum(y.mod.mod_id)
        if len(tag) >= 4 and all(tag in _alnum(r.rsplit("/", 1)[-1]) for r in rels):
            if not (len(_alnum(x.mod.mod_id)) >= 4 and all(_alnum(x.mod.mod_id) in _alnum(r) for r in rels)):
                return x
    ca, cb = clash_count.get(a.key, 0), clash_count.get(b.key, 0)
    if max(ca, cb) >= 3 and min(ca, cb) <= 1:
        return a if ca > cb else b
    return None


def _issues(an, van, k):
    facts = an.facts
    out = []
    an._van_fns = set(k.get("fns", ()))
    keys = sorted(facts)
    by_id = {f.mod.mod_id: f for f in facts.values() if not f.mod.shadowed_by}
    gv = an.game_version

    # ---- each mod on its own
    for key in keys:
        f = facts[key]
        m = f.mod
        if m.shadowed_by:
            w = facts.get(m.shadowed_by) or next((o for o in facts.values() if o.key == m.shadowed_by), None)
            out.append(A.Issue("pz_shadowed", "medium", [key], f'Mod ID "{m.mod_id}" is installed twice',
                               f'The game uses the copy in {where(w.mod) if w else "another folder"} and ignores this '
                               f'one (in {where(m)}). Updating or editing this copy changes nothing in game.',
                               items=[m.folder] + ([w.mod.folder] if w else []),
                               fix="Delete the copy you don't want", score=6))
            continue
        why = Z.availability(m, gv)
        if why:
            out.append(A.Issue("pz_unavailable", "critical", [key], f'"{f.name}" won\'t load: {why}',
                               "The game leaves it out of the game. " +
                               ("Look for its Build 42 version (often a separate Workshop item)."
                                if m.layout == "b41" else "Look for an update, or play the version it's made for."),
                               fix="Update or remove it", score=30))
        for err in getattr(m, "info_errors", []):
            out.append(A.Issue("pz_unavailable", "critical", [key], f'"{f.name}" has a broken mod.info',
                               f"{err}. The game refuses to load the mod.", fix="Needs a fix from its author", score=30))
        for name in m.packs:
            rel = f"media/texturepacks/{name.lower()}.pack"
            if rel not in m.files and rel not in k["files"] and \
                    not any(rel in o.files for o in facts.values() if o is not f):
                out.append(A.Issue("pack_missing", "high", [key], f'"{f.name}" needs texture pack "{name}"',
                                   f"Its mod.info loads media/texturepacks/{name}.pack, but no mod here has it.",
                                   fix="Install the mod that ships it (often a separate tile pack)", score=12))
        for name, num in m.tiledefs:
            rel = f"media/{name.lower()}.tiles"
            if rel not in m.files and not any(rel in o.files for o in facts.values() if o is not f):
                out.append(A.Issue("pack_missing", "high", [key], f'"{f.name}" needs tile file "{name}.tiles"',
                                   f"Its mod.info declares tiledef {name} {num}, but no mod here ships "
                                   f"media/{name}.tiles.", fix="Install the tile pack it's made for", score=12))
        if f.java:
            out.append(A.Issue("pz_unavailable", "info", [key], f'"{f.name}" ships Java code',
                               "It needs a Java mod loader (ZombieBuddy or similar) to do anything; without one "
                               "only its Lua parts run.", confidence="likely", remedy="none", score=0))
        # copies of the game's own files
        vrel = sorted(r for r in m.files if r in k["files"] and r.endswith((".lua", ".txt", ".xml", ".json"))
                      and not merged_file(r))
        if vrel:
            outdated = []
            for rel in vrel[:60]:
                d = _vanilla_diff(f, rel, van)
                if d and d[1] >= 25 and d[1] >= d[0] * 0.15:
                    outdated.append((rel, d))
            out.append(A.Issue("vanilla_file", "low" if len(vrel) < 5 else "medium", [key],
                               f'"{f.name}" replaces {len(vrel)} of the game\'s own file{"s" if len(vrel) != 1 else ""}',
                               "Its copies load instead of the game's. That's how some mods work, but no other mod "
                               "can change those files, and after a game update its copies can be outdated.",
                               items=vrel[:40], fix="", score=len(vrel)))
            if outdated:
                out.append(A.Issue("outdated_copy", "medium" if len(outdated) < 3 else "high", [key],
                                   f'"{f.name}" may carry old copies of {len(outdated)} game file'
                                   f'{"s" if len(outdated) != 1 else ""}',
                                   "The current game's version of these files has code its copy lacks; the copy "
                                   "replaces it, so the game's newer code doesn't run.",
                                   items=[f"{rel}: {d[1]} lines of the current game's file missing" for rel, d in outdated],
                                   fix="Look for an update of the mod", score=10 * len(outdated)))

    # ---- pairs
    active = [facts[x] for x in keys if not facts[x].mod.shadowed_by]
    # declared incompatibilities (both directions)
    seen = set()
    for f in active:
        for oid in f.mod.incompatible:
            o = by_id.get(oid)
            if o is None or o is f:
                continue
            p = _pair(f.key, o.key)
            if p in seen:
                continue
            seen.add(p)
            out.append(A.Issue("incompatible", "critical", p, f'"{f.name}" doesn\'t work with "{o.name}"',
                               f'Its mod.info says it\'s incompatible with "{oid}". The game won\'t let you turn both '
                               "on in its own mod manager.", fix="Keep only one", score=40))
    # two variants of one Workshop item
    items = {}
    for f in active:
        if f.mod.remote_id:
            items.setdefault(f.mod.remote_id, []).append(f)
    for wid, group in items.items():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                share = len(a.files & b.files) / max(1, min(len(a.files), len(b.files)))
                if a.mod.mod_id in b.mod.require or b.mod.mod_id in a.mod.require:
                    continue              # an add-on of the other, made to be on with it
                if share >= 0.6 and _pair(a.key, b.key) not in seen:
                    seen.add(_pair(a.key, b.key))
                    out.append(A.Issue("duplicate_mod", "high", _pair(a.key, b.key),
                                       f'"{a.name}" and "{b.name}" are two versions of one mod',
                                       f"Both come from Workshop item {wid} and share {share:.0%} of their files: "
                                       "usually only one of them is meant to be on.", fix="Keep only one", score=20))
    # two copies of one mod from different places (a re-upload, a fork): most of their files are the same paths
    owners = {}
    for f in active:
        for rel in f.files:
            if not merged_file(rel):
                owners.setdefault(rel, []).append(f)
    shared = {}
    for rel, who in owners.items():
        if 1 < len(who) <= 6:
            for i, a in enumerate(who):
                for b in who[i + 1:]:
                    p = _pair(a.key, b.key)
                    shared[p] = shared.get(p, 0) + 1
    for p, n in shared.items():
        if p in seen:
            continue
        a, b = facts[p[0]], facts[p[1]]
        small = min(len([r for r in a.files if not merged_file(r)]), len([r for r in b.files if not merged_file(r)]))
        if small < 5 or n / max(1, small) < 0.8:
            continue
        if a.mod.mod_id in b.mod.require or b.mod.mod_id in a.mod.require or \
                (a.mod.remote_id and a.mod.remote_id == b.mod.remote_id):
            continue
        seen.add(p)
        out.append(A.Issue("duplicate_mod", "high", p, f'"{a.name}" and "{b.name}" are two copies of one mod',
                           f"{n} of the smaller one's {small} files are also in the other (a re-upload or a fork): "
                           "both on means one silently replaces the other.", fix="Keep only one", score=20))
    # same files
    covered = set(seen)                  # "keep only one" pairs: their other problems would only repeat it
    pair_out = []
    _file_issues(an, active, covered, pair_out)
    # functions replaced by both
    _lua_issues(an, active, k, pair_out)
    # script objects
    _script_issues(an, active, pair_out)
    # translations, GUIDs, sandbox, tiles, maps, loot, events
    _misc_issues(an, active, pair_out)
    out += [i for i in pair_out if len(i.mods) != 2 or tuple(sorted(i.mods)) not in covered]
    an.issues = out
    an.patches = _find_patches(an)


def where(m):
    return {"Workshop": "your Workshop upload folder", "Steam": "Steam's Workshop downloads",
            "Mods": "Zomboid\\mods"}.get(m.source, m.source)


def _vanilla_diff(f, rel, van):
    """(lines the mod adds, lines of the game's current file its copy lacks) or None."""
    p = van.path(rel)
    if not p:
        return None
    try:
        game = {l.strip() for l in Z.read_text(p).splitlines() if l.strip()}
        mine = {l.strip() for l in Z.read_text(f.mod.paths[rel]).splitlines() if l.strip()}
    except (OSError, KeyError):
        return None
    return len(mine - game), len(game - mine)


_FILE_SEV = (("media/lua/", "high"), ("media/scripts/", "high"), ("media/maps/", "high"),
             ("media/clothing/", "medium"), ("media/anims", "medium"), ("media/actiongroups", "medium"),
             ("media/sandbox-options", "high"))


def _file_sev(rel):
    if rel.startswith("media/lua/shared/translate/"):
        return "low"
    for p, s in _FILE_SEV:
        if rel.startswith(p):
            return s
    return "low"


def _file_issues(an, active, seen, out):
    facts = an.facts
    owners = {}
    for f in active:
        for rel in f.mod.files:
            if merged_file(rel):
                continue
            owners.setdefault(rel, []).append(f)
    pairs = {}
    for rel, who in owners.items():
        if len(who) < 2:
            continue
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                same = rel in a.mod.same_files and rel in b.mod.same_files
                if not same and rel in a.file_hash and a.file_hash.get(rel) == b.file_hash.get(rel):
                    same = True
                kind = "same" if same else _merge_kind(rel, a, b)
                p = _pair(a.key, b.key)
                if kind in ("a_in_b", "b_in_a") and a.key != p[0]:
                    kind = "b_in_a" if kind == "a_in_b" else "a_in_b"
                pairs.setdefault(p, []).append(A.FileConflict(rel, p[0], p[1], kind))
    an.conflicts = pairs
    an.patchers = {}
    by_id = {f.mod.mod_id: f for f in active}
    clash_count = {}
    for p, cs in pairs.items():
        if any(c.kind == "clash" for c in cs):
            for key in p:
                clash_count[key] = clash_count.get(key, 0) + 1
    rank = {"high": 0, "medium": 1, "low": 2}
    for p, cs in pairs.items():
        if p in seen:
            continue
        real = [c for c in cs if c.kind != "same"]
        if not real:
            continue
        pa, pb = facts[p[0]], facts[p[1]]
        who = _patcher(pa, pb, [c.rel for c in real], by_id, clash_count)
        if who is not None:
            base = pb if who is pa else pa
            an.patchers[p] = who.key
            out.append(A.Issue("patch_override", "info", p,
                               f'"{who.name}" replaces {len(real)} of "{base.name}"\'s file'
                               f'{"s" if len(real) != 1 else ""} on purpose',
                               f'It\'s made to change "{base.name}" (a patch or add-on): its copies have to load '
                               "after it to count (Auto-sort does that).", items=[c.rel for c in real][:40], order=True))
            continue
        worst = min((_file_sev(c.rel) for c in real), key=lambda s: rank[s])
        merged = [c for c in real if c.kind != "clash"]
        a, b = facts[p[0]], facts[p[1]]
        names = [c.rel for c in real]
        if len(merged) == len(real):
            out.append(A.Issue("merged", "info", p, f"{len(real)} shared file{'s' if len(real) != 1 else ''} already "
                                                    f"merged", "One mod's copy contains the other's changes; it has to "
                                                    "load last (Auto-sort does that).", items=names[:40], order=True))
            continue
        lua = sum(1 for c in real if c.rel.endswith(".lua"))
        what = (f"{lua} Lua file{'s' if lua != 1 else ''}" if lua else "") + \
            (", " if lua and len(real) > lua else "") + \
            (f"{len(real) - lua} other file{'s' if len(real) - lua != 1 else ''}" if len(real) > lua else "")
        out.append(A.Issue("file_clash", worst, p, f"Both ship the same {what}",
                           'The game loads each of these files from one mod only: the one loaded later. The other '
                           "mod's version of them does nothing" + (" (its code in them never runs)" if lua else "") + ".",
                           items=names[:40], order=True, score=len(real) * (3 if worst == "high" else 1)))


def _lines(f, rel):
    try:
        return {l.strip() for l in Z.read_text(f.mod.paths[rel]).splitlines() if l.strip()}
    except (OSError, KeyError):
        return set()


def _merge_kind(rel, a, b):
    """a_in_b when b's copy contains all of a's lines (b merged a's changes), b_in_a the other way, clash else."""
    if not _is_text(rel):
        return "clash"
    la, lb = _lines(a, rel), _lines(b, rel)
    if la and la <= lb:
        return "a_in_b"
    if lb and lb <= la:
        return "b_in_a"
    return "clash"


def _lua_issues(an, active, k, out):
    """Two mods replacing the same function without hooking it: the last one loaded wins."""
    defs = {}
    for f in active:
        for n, rels in f.fn_defs.items():
            if "." not in n and n not in k["fns"]:
                continue                  # a new global of its own (checked below)
            defs.setdefault(n, []).append(f)
    by_pair = {}
    for n, who in defs.items():
        if len(who) < 2:
            continue
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                if a.fn_defs[n] == b.fn_defs[n] and all(r in b.mod.files and a.file_hash.get(r) == b.file_hash.get(r)
                                                        for r in a.fn_defs[n]):
                    continue              # the same file in both (a file clash, or identical)
                hook_a, hook_b = n in a.saves, n in b.saves
                if hook_a and hook_b:
                    continue              # both keep the old one and call it: they stack
                by_pair.setdefault(_pair(a.key, b.key), []).append((n, hook_a if a.key < b.key else hook_b,
                                                                     hook_b if a.key < b.key else hook_a))
    facts = an.facts
    for p, fns in by_pair.items():
        a, b = facts[p[0]], facts[p[1]]
        both = [n for n, ha, hb in fns if not ha and not hb]
        one = [(n, ha, hb) for n, ha, hb in fns if ha != hb]
        if both:
            out.append(A.Issue("lua_override", "high" if len(both) >= 2 else "medium", p,
                               f"Both replace {len(both)} function{'s' if len(both) != 1 else ''} "
                               f"({', '.join(both[:2])}{'...' if len(both) > 2 else ''})",
                               "Neither keeps the old function, so only the version of the mod loaded later is "
                               "used; the other mod's change to it is lost.",
                               items=both[:40], score=4 * len(both), remedy="compatch"))
        if one:
            # a hook survives only if the mod that replaces outright loads first
            rep = [(n, (b if ha else a)) for n, ha, hb in one]
            names = [n for n, _ in rep]
            replacer = rep[0][1]
            hooker = a if replacer is b else b
            out.append(A.Issue("lua_override", "low", p,
                               f'"{replacer.name}" replaces {len(names)} function{"s" if len(names) != 1 else ""} '
                               f'"{hooker.name}" hooks',
                               f'"{hooker.name}" keeps the old version and adds to it; that only works if '
                               f'"{replacer.name}" loads first (Auto-sort does that).',
                               items=names[:40], order=True, score=len(names)))
    # the same new global function in two mods
    glob = {}
    for f in active:
        for g in f.globals:
            if g not in k["fns"]:
                glob.setdefault(g, []).append(f)
    gp = {}
    for g, who in glob.items():
        if len(who) < 2 or len(g) < 4:
            continue
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                gp.setdefault(_pair(a.key, b.key), []).append(g)
    for p, names in gp.items():
        out.append(A.Issue("global_clash", "medium" if len(names) >= 3 else "low", p,
                           f"Both define {len(names)} global function{'s' if len(names) != 1 else ''} with the same "
                           f"name ({', '.join(sorted(names)[:2])})",
                           "Lua has one global name space: the mod loaded later replaces the other's function.",
                           items=sorted(names)[:40], score=len(names)))


def _script_issues(an, active, out):
    facts = an.facts
    objs = {}
    for f in active:
        for o, (rel, h) in f.script_objs.items():
            objs.setdefault(o, []).append((f, rel, h))
    by_pair = {}
    for o, who in objs.items():
        if len(who) < 2:
            continue
        for i, (a, ra, ha) in enumerate(who):
            for b, rb, hb in who[i + 1:]:
                if ha == hb or ra == rb:
                    continue              # identical, or the same file (a file clash)
                win = a if _script_order(ra) > _script_order(rb) else b
                by_pair.setdefault(_pair(a.key, b.key), []).append((o, win, ra if win is a else rb))
    for p, lst in by_pair.items():
        lst = [x for x in lst if x[0][0] not in SCRIPT_ADDS_UP_SILENT]
        if not lst:
            continue
        merge = all(o[0].startswith(("vehicle", "template vehicle")) for o, _, _ in lst)
        wins = {}
        for o, w, rel in lst:
            wins.setdefault(w.key, []).append(o)
        txt = "; ".join(f'"{facts[w].name}" wins {len(v)}' for w, v in wins.items())
        out.append(A.Issue("script_override", "low" if merge else ("high" if len(lst) >= 5 else "medium"), p,
                           f"Both define {len(lst)} of the same script object{'s' if len(lst) != 1 else ''} "
                           f"({', '.join(o[1] for o, _, _ in lst[:2])})",
                           ("Vehicle definitions add up, so both mostly survive. " if merge else
                            "The definition in the file whose name sorts last replaces the other one completely, "
                            "whatever the load order: ") + txt + ".",
                           items=[f"{o[0]} {o[1]}  (wins: {facts[w.key].name}, {rel})" for o, w, rel in lst[:40]],
                           score=len(lst) * (0.3 if merge else 2)))


# Script types whose blocks of the same name add up instead of replacing each other (ScriptType flags without
# ResetExisting in the game's code): vehicles (still worth a low note) and xuiskin (made to be added to, the
# game's own files have dozens of "xuiskin default" blocks).
SCRIPT_ADDS_UP_SILENT = {"xuiskin"}


def _script_order(rel):
    name = rel.rsplit("/", 1)[-1]
    return (not name.startswith("template_"), rel)


def _misc_issues(an, active, out):
    facts = an.facts
    # translations: same key, different text
    keys = {}
    for f in active:
        for key, (rel, h) in f.trans.items():
            keys.setdefault(key, []).append((f, h))
    tp = {}
    for key, who in keys.items():
        for i, (a, ha) in enumerate(who):
            for b, hb in who[i + 1:]:
                if ha != hb:
                    tp.setdefault(_pair(a.key, b.key), []).append(key)
    for p, ks in tp.items():
        out.append(A.Issue("loc_duplicate", "low", p, f"{len(ks)} text key{'s' if len(ks) != 1 else ''} in both",
                           "The mod loaded later wins these texts.", items=sorted(ks)[:40], order=True, score=0.1 * len(ks)))
    # clothing GUIDs
    guids = {}
    for f in active:
        for g, path in f.guids.items():
            guids.setdefault(g, []).append((f, path))
    gp = {}
    for g, who in guids.items():
        for i, (a, pa) in enumerate(who):
            for b, pb in who[i + 1:]:
                if pa != pb:
                    gp.setdefault(_pair(a.key, b.key), []).append(f"{g}: {pa} / {pb}")
    for p, lst in gp.items():
        out.append(A.Issue("guid_clash", "high", p, f"{len(lst)} clothing ID{'s' if len(lst) != 1 else ''} used by both "
                                                    "for different files",
                           "fileGuidTable.xml gives every clothing piece an ID; the same ID for two different files "
                           "mixes them up.", items=lst[:40], score=3 * len(lst)))
    # sandbox options
    sb = {}
    for f in active:
        for o in f.sandbox:
            sb.setdefault(o, []).append(f)
    sp = {}
    for o, who in sb.items():
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                sp.setdefault(_pair(a.key, b.key), []).append(o)
    for p, lst in sp.items():
        out.append(A.Issue("sandbox_clash", "high", p, f"Both declare sandbox option{'s' if len(lst) != 1 else ''} "
                                                       f"{', '.join(sorted(lst)[:2])}",
                           "Each sandbox option name can exist once; one mod's definition replaces the other's.",
                           items=sorted(lst)[:40], score=3 * len(lst)))
    # tile definition numbers
    nums = {}
    for f in active:
        for name, n in f.mod.tiledefs:
            nums.setdefault(n, []).append((f, name))
    for n, who in nums.items():
        for i, (a, na) in enumerate(who):
            for b, nb in who[i + 1:]:
                if a is b or na.lower() == nb.lower():
                    continue
                out.append(A.Issue("tiledef_clash", "critical", _pair(a.key, b.key), f"Both use tile number {n}",
                                   f'"{a.name}" ({na}) and "{b.name}" ({nb}) give their tiles the same file number. '
                                   "The game logs \"tiledef fileNumber used by more than one mod\" and the tiles mix up.",
                                   fix="Keep only one (or ask an author to change the number)", score=35))
    # maps on the same cells
    cells = {}
    for f in active:
        for folder, lots in f.lotheaders.items():
            for c in lots:
                cells.setdefault(c, []).append((f, folder))
    mp = {}
    for c, who in cells.items():
        for i, (a, fa) in enumerate(who):
            for b, fb in who[i + 1:]:
                if a is not b and fa != fb:
                    mp.setdefault(_pair(a.key, b.key), set()).add((fa, fb, c))
    for p, lst in mp.items():
        lst = sorted(lst)
        out.append(A.Issue("map_overlap", "high", p, f"Their maps overlap on {len(lst)} cell{'s' if len(lst) != 1 else ''}",
                           "Two maps place cells at the same coordinates. The map listed first in the map order "
                           "wins there; the game's mod manager shows this as a map conflict.",
                           items=[f"{c}: {fa} / {fb}" for fa, fb, c in lst[:40]], fix="Keep only one", score=4 * len(lst)))
    # loot wiped by one, filled by the other
    lp = {}
    for a in active:
        for b in active:
            if a is b:
                continue
            hit = a.dist_wipe & b.dist_add
            if hit:
                lp.setdefault((a.key, b.key), set()).update(hit)
    for (wa, ad), lists in lp.items():
        out.append(A.Issue("loot_wipe", "medium", _pair(wa, ad),
                           f'"{facts[wa].name}" empties loot lists "{facts[ad].name}" adds to',
                           f'If "{facts[wa].name}" runs later, it clears what "{facts[ad].name}" put there. Loading it '
                           "first keeps both (Auto-sort does that).", items=sorted(lists)[:40], order=True, score=5))
    # event handlers removed
    fn_owner = {}
    for f in active:
        for n in f.fn_defs:
            fn_owner.setdefault(n, set()).add(f.key)
    van_fns = getattr(an, "_van_fns", set())
    for a in active:
        for ev, fn in a.ev_remove:
            if fn in a.fn_defs:
                continue                  # it removes its own version of that function
            for o in fn_owner.get(fn, ()):
                if o == a.key:
                    continue
                if fn in van_fns:         # the game's own handler, which the other mod also changes
                    out.append(A.Issue("event_removed", "low", _pair(a.key, o),
                                       f'"{a.name}" removes the game\'s {fn} from Events.{ev}',
                                       f'"{facts[o].name}" changes {fn}; if it relies on the game calling it at {ev}, '
                                       "that stops.", score=1))
                else:
                    out.append(A.Issue("event_removed", "medium", _pair(a.key, o),
                                       f'"{a.name}" removes {fn} from Events.{ev}',
                                       f'{fn} belongs to "{facts[o].name}"; once it\'s removed it no longer runs at '
                                       f"{ev}.", score=4))


def _find_patches(an):
    """Installed patch mods that require both mods of a pair (so they're the fix for it)."""
    out = {}
    facts = an.facts
    by_id = {f.mod.mod_id: f for f in facts.values()}
    for f in facts.values():
        req = [by_id[r].key for r in f.mod.require if r in by_id]
        if len(req) < 2:
            continue
        for i, a in enumerate(req):
            for b in req[i + 1:]:
                out.setdefault(_pair(a, b), []).append((f.key, "likely", "it requires both"))
    return out


# ================================================================== a playset's problems
def playset_issues(an, enabled, game_version="", installed=None):
    keys = [k for k in enabled if k in an.facts]
    on = set(keys)
    by = an.facts
    out = []
    patches = getattr(an, "patches", {}) or {}
    for i in an.issues:
        if not all(k in on for k in i.mods):
            continue
        cands = patches.get(tuple(sorted(i.mods))) if i.kind in A.PATCHABLE and len(i.mods) == 2 else None
        if cands:
            active = next((c for c in cands if c[0] in on), None)
            if active:
                i = i.copy()
                i.patched_by = active
                i.severity, i.remedy = "info", "patched"
                i.fix = f'Solved by "{by[active[0]].name}" ({active[2]}), as long as it loads after both'
        out.append(i)
    installed = list(installed) if installed is not None else [f.mod for f in by.values()]
    ids = {}
    for m in installed:
        if not getattr(m, "shadowed_by", ""):
            ids[getattr(m, "mod_id", m.key)] = m
    gv = game_version or getattr(an, "game_version", "")
    for k in keys:
        f = by[k]
        for rid in f.mod.require:
            t = ids.get(rid)
            if t is None:
                out.append(A.Issue("pz_missing_mod", "critical", [k], f'"{f.name}" needs "{rid}", which isn\'t installed',
                                   "The game skips a mod whose required mods are missing: this one won't load at all.",
                                   fix="Download it (Catch tab)", score=30))
            elif Z.availability(t, gv):
                out.append(A.Issue("pz_missing_mod", "critical", [k], f'"{f.name}" needs "{t.name}", which won\'t load',
                                   f'"{t.name}" isn\'t loaded because {Z.availability(t, gv)}, so neither is this mod.',
                                   fix=f'Update "{t.name}"', score=30))
            elif t.key not in on:
                out.append(A.Issue("missing_dependency", "info", [k], f'"{f.name}" needs "{t.name}" (off here)',
                                   f'The game loads "{t.name}" anyway, before it, because it\'s required. Turning it '
                                   "on in the playset just makes that visible.", fix=f'Turn on "{t.name}"',
                                   remedy="enable", confidence="certain", score=1))
        for o, n in f.builds_on.items():
            if o in on or o not in by or by[o].mod.mod_id in f.mod.require:
                continue
            ex = ", ".join(f.uses_examples.get(o, [])[:3])
            out.append(A.Issue("missing_dependency", "high", [k], f'"{f.name}" uses "{by[o].name}", which is off',
                               f"Its code uses {ex}, which only \"{by[o].name}\" creates, without checking whether "
                               "that mod is on. Without it those parts throw errors.", fix=f'Turn on "{by[o].name}"',
                               confidence="likely", score=10))
    out.sort(key=lambda i: (i.rank, -getattr(i, "score", 0), i.kind))
    return out


# ================================================================== load order
def build_edges(an, on, add, W):
    """Load-order preferences for Zomboid mods (added with add(before_facts, after_facts, weight, why, kind,
    owner)). W: the weights of loadorder."""
    by_id = {f.mod.mod_id: f for f in on}
    keyset = {f.key for f in on}
    for f in on:
        for rid in f.mod.require:
            t = by_id.get(rid)
            if t is not None and t is not f:
                add(t, f, W["hard"], f'"{f.name}" requires "{t.name}" (the game loads it first anyway)', "dependency", f)
        for rid in f.mod.load_after:
            t = by_id.get(rid)
            if t is not None and t is not f:
                add(t, f, W["hard"], f'"{f.name}" says to load after "{t.name}" (loadModAfter)', "dependency", f)
        for rid in f.mod.load_before:
            t = by_id.get(rid)
            if t is not None and t is not f:
                add(f, t, W["hard"], f'"{f.name}" says to load before "{t.name}" (loadModBefore)', "dependency", f)
        for o, n in f.builds_on.items():
            if o in keyset and o != f.key and by_id.get(an.facts[o].mod.mod_id) and \
                    an.facts[o].mod.mod_id not in f.mod.require:
                b = an.facts[o]
                ex = ", ".join(f.uses_examples.get(o, [])[:3])
                add(b, f, min(W["builds"], 10 + n), f'"{f.name}" uses {ex} from "{b.name}": its code has to run '
                                                    "after it", "builds_on", f)
    for (ka, kb), cands in (getattr(an, "patches", {}) or {}).items():
        if ka not in keyset or kb not in keyset:
            continue
        for ck, sure, why in cands:
            if ck in keyset:
                c = an.facts[ck]
                for base in (ka, kb):
                    add(an.facts[base], c, W["compatch"], f'"{c.name}" patches "{an.facts[ka].name}" and '
                                                          f'"{an.facts[kb].name}" ({why})', "compatch", c)
    for issue in an.issues:
        if len(issue.mods) != 2 or not all(k in keyset for k in issue.mods):
            continue
        a, b = (an.facts[k] for k in issue.mods)
        if issue.kind == "loot_wipe":
            wiper = a if a.name in issue.title.split(" empties")[0] else b
            other = b if wiper is a else a
            add(wiper, other, W["hint"], f'"{wiper.name}" empties loot lists "{other.name}" fills: it goes first',
                "clash", other)
        elif issue.kind == "lua_override" and issue.severity == "low":
            rep = a if issue.title.startswith(f'"{a.name}" replaces') else b
            hk = b if rep is a else a
            add(rep, hk, W["hint"], f'"{hk.name}" hooks functions "{rep.name}" replaces: it has to load after it',
                "clash", hk)
    # shared files: a patch goes after what it patches; a copy that already contains the other's changes wins;
    # else the smaller, more specific mod
    patchers = getattr(an, "patchers", {}) or {}
    for (ka, kb), cs in an.conflicts.items():
        if ka not in keyset or kb not in keyset:
            continue
        a, b = an.facts[ka], an.facts[kb]
        pk = patchers.get((ka, kb))
        if pk:
            who, base = (a, b) if pk == ka else (b, a)
            add(base, who, W["merge_cap"], f'"{who.name}" replaces "{base.name}"\'s files on purpose (a patch): '
                                           "it goes after it", "compatch", who)
            continue
        merged_a = sum(1 for c in cs if c.kind == "a_in_b")      # b contains a's changes: b after a
        merged_b = sum(1 for c in cs if c.kind == "b_in_a")
        if merged_a:
            add(a, b, min(W["merge_cap"], W["merge"] * merged_a), f'"{b.name}" already contains "{a.name}"\'s '
                                                                   "changes to shared files", "merge", b)
        if merged_b:
            add(b, a, min(W["merge_cap"], W["merge"] * merged_b), f'"{a.name}" already contains "{b.name}"\'s '
                                                                   "changes to shared files", "merge", a)
        clash = [c for c in cs if c.kind == "clash"]
        if clash and not merged_a and not merged_b:
            small, big = (a, b) if len(a.mod.files) <= len(b.mod.files) else (b, a)
            add(big, small, min(W["clash_cap"], 4 + len(clash)), f'"{small.name}" is the smaller, more specific mod '
                                                                 f"of the two sharing {len(clash)} file"
                                                                 f"{'s' if len(clash) != 1 else ''}: its versions win",
                "clash", small)
    # conventions
    band = {"pz_tiles": 0, "pz_map": 0, "pz_framework": 1, "pz_translation": 3, "pz_compatch": 3, "pz_ui": 2,
            "pz_cosmetic": 2}
    for a in on:
        ra = a.role.role.id if a.role else ""
        for b in on:
            if a is b:
                continue
            rb = b.role.role.id if b.role else ""
            if band.get(ra, 1.5) < band.get(rb, 1.5):
                add(a, b, W["tier"], f"conventional order: {PZ_BY_ID.get(ra, R.UNKNOWN).name.lower()} before "
                                     f"{PZ_BY_ID.get(rb, R.UNKNOWN).name.lower()}", "tier")


# ================================================================== saved checks
def dump(an):
    """Bytes of a whole Zomboid analysis (facts included; the mods themselves by key)."""
    import io

    class P(pickle.Pickler):
        def persistent_id(self, obj):
            if obj.__class__.__name__ == "ModInfo":
                return ("mod", obj.key)
            return None
    buf = io.BytesIO()
    buf.write(b"PZ1\n")
    P(buf, protocol=pickle.HIGHEST_PROTOCOL).dump(an)
    return buf.getvalue()


def load(data, mods_by_key):
    import io
    from app import legacy

    class U(legacy.Unpickler):
        def persistent_load(self, pid):
            kind, key = pid
            m = mods_by_key.get(key)
            if m is None:
                raise KeyError(key)
            return m
    buf = io.BytesIO(data[4:])
    try:
        return U(buf).load()
    except KeyError:                       # a mod of that check isn't installed any more
        return None
