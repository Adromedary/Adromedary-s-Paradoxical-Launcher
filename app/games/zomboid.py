"""
Project Zomboid: where its mods are, how the game reads them, and the files that say which mods it loads.

Everything here follows the game's own code (Build 42.22, zombie.ZomboidFileSystem / ChooseGameInfo /
ActiveModsFile), so the app sees the same mods, the same mod.info values and the same winners:

* The user folder is ~/Zomboid (C:\\Users\\<you>\\Zomboid): mods\\ (local mods), Workshop\\ (an author's
  upload staging), Saves\\<mode>\\<save>\\, Server\\, Lua\\, Logs\\, console.txt, version.txt.
* Mod folders are searched in the order workshop, steam, mods: Zomboid\\Workshop\\<item>\\Contents\\mods\\<X>,
  then Steam's steamapps\\workshop\\content\\108600\\<id>\\mods\\<X>, then Zomboid\\mods\\<X>. The same mod ID in
  two places: the first one wins. A folder called examplemod is always skipped.
* Build 42 layout: <X>\\common\\ and version folders (<X>\\42\\, <X>\\42.12\\...). The version folder used is
  the one with the highest version that isn't newer than the game (and not older than 42.0); its files win
  over common's. mod.info comes from the version folder, else from common. A mod with neither is not
  listed at all: Build 41 mods (media\\ and mod.info at the top) don't exist for Build 42.
* default.txt (main menu, new games) and each save's mods.txt (that save) list the active mods and the map
  order. Backslashes in mod IDs are ignored. A mod whose required mods are missing isn't loaded.
"""
import datetime
import glob
import os
import re
import shutil
import zlib
from concurrent.futures import ThreadPoolExecutor

GAME = "Project Zomboid"
APPID = "108600"
VANILLA_MAP = "Muldraugh, KY"
MIN_B42 = 42000
EXES = ["ProjectZomboid64.exe", "ProjectZomboid64", "ProjectZomboid64.sh", "projectzomboid.sh",
        "ProjectZomboid32.exe"]
IS_WIN = os.name == "nt"
NL = "\r\n" if IS_WIN else "\n"


# ================================================================== folders
def home():
    return os.environ.get("USERPROFILE") if IS_WIN and os.environ.get("USERPROFILE") else os.path.expanduser("~")


def is_user_dir(d):
    """Does this look like the game's user folder (Zomboid)?"""
    if not d or not os.path.isdir(d):
        return False
    hits = sum(os.path.exists(os.path.join(d, n)) for n in ("console.txt", "version.txt", "Saves", "options.ini",
                                                             "Lua", "Server", "Logs"))
    return hits >= 2 or (os.path.basename(os.path.normpath(d)).lower() == "zomboid" and
                         os.path.isdir(os.path.join(d, "mods")))


def user_dirs():
    out = []
    for d in (os.path.join(home(), "Zomboid"),):
        if is_user_dir(d):
            out.append(os.path.normpath(d))
    return out


def is_mods_dir(md):
    md = os.path.normpath(md or "")
    return os.path.basename(md).lower() == "mods" and is_user_dir(os.path.dirname(md))


def user_dir_of(mod_dir):
    return os.path.dirname(os.path.normpath(mod_dir))


# ================================================================== versions
_VER = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")


def version_int(v):
    """'42.12' -> 42012, '42' -> 42000 (the game's GameVersion.getInt / version folder names)."""
    if v is None:
        return 0
    parts = str(v).strip().split(".")
    try:
        major = int(parts[0])
    except (ValueError, IndexError):
        return 0
    minor = 0
    if len(parts) >= 2:
        try:
            minor = int(parts[1])
        except ValueError:
            minor = 0
    return major * 1000 + min(minor, 999)


def folder_version(name):
    """A version folder's number the way the game reads it (0 for common or any other name)."""
    parts = name.split(".")

    def num(s):
        try:
            return int(s)
        except ValueError:
            return 0
    if len(parts) == 1:
        return num(parts[0]) * 1000
    return num(parts[0]) * 1000 + min(num(parts[1]), 999)


def game_version(user_dir):
    """'42.22.2' from version.txt (or console.txt), '' when unknown."""
    for name in ("version.txt",):
        try:
            with open(os.path.join(user_dir, name), encoding="utf-8", errors="replace") as f:
                m = _VER.search(f.readline())
            if m:
                return m.group(0)
        except OSError:
            pass
    try:
        with open(os.path.join(user_dir, "console.txt"), encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f):
                if n > 300:
                    break
                m = re.search(r"(?:^|[\s>])version=(\d+(?:\.\d+)+)", line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return ""


def short_version(v):
    m = _VER.search(v or "")
    return f"{m.group(1)}.{m.group(2) or 0}" if m else ""


# ================================================================== the game's install
def looks_like_install(d):
    if not d or not os.path.isdir(d):
        return False
    return any(os.path.isfile(os.path.join(d, e)) for e in EXES + ["projectzomboid.jar"]) or \
        os.path.isdir(os.path.join(d, "media", "lua"))


def installs_from_logs(user_dir):
    """The game folder named in the game's own log ("java.home=<install>\\jre64")."""
    logs = [os.path.join(user_dir, "console.txt")]
    logs += sorted(glob.glob(os.path.join(user_dir, "Logs", "*DebugLog*.txt")), key=_mtime, reverse=True)[:3]
    out = []
    for log in logs:
        try:
            with open(log, encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f):
                    if n > 200:
                        break
                    m = re.search(r"java\.home=(.+?)[\\/]jre(?:64)?\s*$", line.rstrip())
                    if m:
                        out.append(os.path.normpath(m.group(1).strip()))
        except OSError:
            continue
    return [d for d in dict.fromkeys(out) if looks_like_install(d)]


def exe_of(install):
    cands = EXES if IS_WIN else sorted(EXES, key=lambda c: c.lower().endswith(".exe"))
    for c in cands:
        p = os.path.join(install, c)
        if os.path.isfile(p):
            return p
    return ""


def media_dir(install):
    d = os.path.join(install or "", "media")
    return d if os.path.isdir(d) else ""


def _mtime(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


# ================================================================== mod.info (exactly like the game)
def parse_mod_info(text):
    """mod.info as the game reads it (ChooseGameInfo.readModInfoAux): line by line, the first matching
    key wins in this order, and most keys are found anywhere in the line (a description line that
    contains "name=" sets the name, as in the game)."""
    d = {"name": "", "id": "", "posters": [], "description": "", "require": [], "incompatible": [],
         "load_after": [], "load_before": [], "author": "", "modversion": "", "icon": "", "category": "",
         "url": "", "packs": [], "tiledefs": [], "version_min": "", "version_max": "", "errors": []}

    def ids(s):
        return [x.strip() for x in s.replace("\\", "").split(",") if x.strip()]
    for line in text.lstrip("\ufeff").splitlines():
        if "name=" in line:
            v = line.replace("name=", "")
            if v.strip():
                d["name"] = v
        elif "poster=" in line:
            v = line.replace("poster=", "")
            if v.strip():
                d["posters"].append(v)
        elif "description=" in line:
            d["description"] += line.replace("description=", "")
        elif "require=" in line:
            d["require"] = ids(line.replace("require=", ""))
        elif "incompatible=" in line:
            d["incompatible"] = ids(line.replace("incompatible=", ""))
        elif "loadModAfter=" in line:
            d["load_after"] = ids(line.replace("loadModAfter=", ""))
        elif "loadModBefore=" in line:
            d["load_before"] = ids(line.replace("loadModBefore=", ""))
        elif line.startswith("id="):
            v = line.replace("id=", "").strip()
            if v:
                d["id"] = v
        elif "author=" in line:
            d["author"] = line.replace("author=", "")
        elif "modversion=" in line:
            d["modversion"] = line.replace("modversion=", "")
        elif "icon=" in line:
            v = line.replace("icon=", "")
            if v.strip():
                d["icon"] = v
        elif "category=" in line:
            d["category"] = line.replace("category=", "")
        elif "url=" in line:
            d["url"] = line.replace("url=", "")
        elif "pack=" in line:
            v = line.replace("pack=", "").strip()
            if not v:
                d["errors"].append("pack= line without a file name")
            else:
                d["packs"].append(v.split(" type=")[0].strip())
        elif "tiledef=" in line:
            ss = line.replace("tiledef=", "").strip().split()
            if len(ss) != 2 or not ss[1].isdigit():
                d["errors"].append("tiledef= needs a file name and a number")
            else:
                n = int(ss[1])
                if n < 100 or n > 8189:
                    d["errors"].append(f"tiledef {ss[0]} {n}: the number must be from 100 to 8189")
                else:
                    d["tiledefs"].append((ss[0], n))
        elif line.startswith("versionMax="):
            d["version_max"] = line.replace("versionMax=", "").strip()
        elif line.startswith("versionMin="):
            d["version_min"] = line.replace("versionMin=", "").strip()
    return d


def read_text(path):
    """A text file as str with "\\n" line ends (files made on Windows end lines with "\\r\\n": left in, the
    "\\r" breaks every rule that reads to the end of a line)."""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", "replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ================================================================== one mod folder
def version_dir_name(folder, game_int):
    """The version folder the game uses for this mod (getModVersionDirName)."""
    name, best = "42.0", MIN_B42
    try:
        entries = sorted(os.listdir(folder), key=str.lower)
    except OSError:
        return name
    for e in entries:
        v = folder_version(e)
        if v < best or v > game_int:
            continue
        name, best = e, v
    return name


def layout_of(folder, game_int):
    """(layout, common dir, version dir): 'b42' (common / version folders), 'b41' (mod.info at the top;
    what Build 41 reads, invisible to Build 42) or '' (not a mod)."""
    if game_int and game_int < MIN_B42:                        # a Build 41 game: the folder itself
        if os.path.isfile(os.path.join(folder, "mod.info")):
            return "b41", "", folder
        return "", "", ""
    common = os.path.join(folder, "common")
    vdir = os.path.join(folder, version_dir_name(folder, game_int or 10 ** 9))
    if os.path.isfile(os.path.join(common, "mod.info")) or os.path.isfile(os.path.join(vdir, "mod.info")):
        return "b42", common, vdir
    if os.path.isfile(os.path.join(folder, "mod.info")):
        return "b41", "", folder
    return "", "", ""


def _walk(folder):
    out = []
    stack = [("", folder)]
    while stack:
        prefix, d = stack.pop()
        try:
            it = os.scandir(d)
        except OSError:
            continue
        with it:
            for e in it:
                try:
                    if e.is_dir():
                        if not e.name.startswith(".") and not e.is_symlink():
                            stack.append((prefix + e.name + "/", e.path))
                        continue
                    st = e.stat()
                except OSError:
                    continue
                out.append((prefix + e.name, e.path, st.st_size, st.st_mtime, st.st_ctime))
    return out


def version_folders(folder):
    """Every version folder a mod ships (['42', '42.12']) for showing what it was made for."""
    try:
        return sorted((e for e in os.listdir(folder) if folder_version(e) and
                       os.path.isdir(os.path.join(folder, e))), key=folder_version)
    except OSError:
        return []


def source_note(folder):
    """The .pmc-source note the app leaves in mods it installed: {"id", "title", "source"} or {}."""
    import json
    try:
        with open(os.path.join(folder, ".pmc-source"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def installed_items(mod_dir):
    """{Workshop id: [mod folders]} of mods the app installed into Zomboid\\mods."""
    out = {}
    try:
        names = os.listdir(mod_dir)
    except OSError:
        return out
    for n in names:
        d = source_note(os.path.join(mod_dir, n)).get("id")
        if d:
            out.setdefault(str(d), []).append(n)
    return out


def read_mod(folder, source, workshop_id, game_int):
    """A modscan.ModInfo for one mod folder, or None when the game wouldn't see a mod there."""
    from app.core.modscan import ModInfo
    layout, common, vdir = layout_of(folder, game_int)
    if not layout:
        return None
    info_path = ""
    for d in (vdir, common):
        if d and os.path.isfile(os.path.join(d, "mod.info")):
            info_path = os.path.join(d, "mod.info")
            break
    try:
        info = parse_mod_info(read_text(info_path))
    except OSError:
        return None
    mid = info["id"] or os.path.basename(folder)
    name = info["name"].strip() or mid
    if not workshop_id:
        workshop_id = str(source_note(folder).get("id") or "")
        workshop_id = workshop_id if workshop_id.isdigit() else ""
    m = ModInfo(info_path, name, folder, info["modversion"].strip(), "", workshop_id)
    m.kind = "zomboid"
    m.mod_id = mid
    m._key = mid
    m.source = source
    m.layout = layout
    m.common_dir, m.version_dir = common, vdir
    m.version_dir_name = os.path.basename(vdir) if layout == "b42" else ""
    m.version_folders = version_folders(folder) if layout == "b42" else []
    m.require = info["require"]
    m.incompatible = info["incompatible"]
    m.load_after, m.load_before = info["load_after"], info["load_before"]
    m.category = info["category"].strip().lower()
    m.author = info["author"].strip()
    m.url = info["url"].strip()
    m.description = info["description"]
    m.packs, m.tiledefs = info["packs"], info["tiledefs"]
    m.version_min, m.version_max = info["version_min"], info["version_max"]
    m.info_errors = info["errors"]
    m.dependencies = list(m.require)
    m.tags = [m.category] if m.category else []
    m.supported = supported_text(m, game_int)
    m.shadowed_by = ""
    # the poster: version folder first, then common
    for p in info["posters"][:1]:
        for d in (vdir, common):
            if d and os.path.isfile(os.path.join(d, p.strip())):
                m.picture = os.path.normpath(os.path.join(d, p.strip()))
                break
    _fill(m)
    return m


def _fill(m):
    """Files the game maps for this mod: common first, then the version folder (its copy wins)."""
    newest = landed = 0.0
    total = 0
    count = 0
    names = []
    win = IS_WIN
    roots = [m.common_dir, m.version_dir] if m.layout == "b42" else [m.version_dir]
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for rel, full, size, mtime, ctime in _walk(root):
            count += 1
            total += size
            newest = max(newest, mtime)
            landed = max(landed, max(mtime, ctime) if win else mtime)
            rl = rel.lower()
            if not rl.startswith("media/"):
                continue
            m.files.add(rl)
            m.paths[rl] = full                      # the version folder's copy replaces common's
            m.sizes[rl] = size
            names.append(rl)
    maps = set()
    for rl in m.files:
        mm = re.match(r"media/maps/([^/]+)/map\.info$", rl)
        if mm:
            maps.add(_real_name(m.paths[rl]))
    m.maps = sorted(maps)
    m.size, m.mtime, m.installed_at = total, newest, landed
    m.sig = f"{count}:{total}:{int(newest)}:{zlib.crc32(chr(10).join(sorted(names)).encode('utf-8', 'replace')):08x}"


def _real_name(map_info_path):
    """A map's folder name as written on disk (map names keep their case: 'Muldraugh, KY')."""
    return os.path.basename(os.path.dirname(map_info_path))


def supported_text(m, game_int):
    """What the mod says it runs on, readably: '42+', '42.0–42.12', 'Build 41 only'."""
    if m.layout == "b41":
        return "Build 41 only"
    lo = m.version_min or (m.version_folders[0] if m.version_folders else "42")
    if m.version_max:
        return f"{lo}–{m.version_max}"
    return f"{lo}+"


def availability(m, game_v):
    """Why the game won't load this mod by itself ('' when it would): wrong game version or layout."""
    gi = version_int(game_v) if game_v else 0
    if m.layout == "b41" and (not gi or gi >= MIN_B42):
        return "it's a Build 41 mod (no common or 42 folder), so Build 42 doesn't list it"
    if not gi:
        return ""
    if m.version_min and version_int(m.version_min) > gi:
        return f"it needs game version {m.version_min} or newer"
    if m.version_max and version_int(m.version_max) < gi:
        return f"it only runs up to game version {m.version_max}"
    return ""


# ================================================================== every mod the game can see
def steam_content_dirs():
    from app.core import launcher as LA
    out = []
    try:
        libs = LA.steam_libraries()
    except Exception:
        libs = []
    for lib in libs:
        d = os.path.join(lib, "steamapps", "workshop", "content", APPID)
        if os.path.isdir(d):
            out.append(d)
    return out


def mod_bases(user_dir, steam_dirs=None):
    """[(source, folder holding mod folders, workshop id or '')] in the game's search order."""
    out = []
    for item in sorted(glob.glob(os.path.join(user_dir, "Workshop", "*", "Contents", "mods"))):
        out.append(("Workshop", item, ""))
    for content in (steam_content_dirs() if steam_dirs is None else steam_dirs):
        try:
            items = sorted(os.listdir(content))
        except OSError:
            continue
        for wid in items:
            d = os.path.join(content, wid, "mods")
            if os.path.isdir(d):
                out.append(("Steam", d, wid if wid.isdigit() else ""))
    out.append(("Mods", os.path.join(user_dir, "mods"), ""))
    return out


def scan(mod_dir, stop=None, ignored=(), workers=8, steam_dirs=None, game_v=None):
    """Like modscan.scan for Project Zomboid: (mods sorted by name, number with file conflicts).
    The key of each mod is its mod ID; a second copy of an ID (the game uses the first one found)
    gets key '<id>@<where>' and shadowed_by = the key that wins."""
    from app.core import modscan
    user_dir = user_dir_of(mod_dir)
    gv = game_version(user_dir) if game_v is None else game_v
    gi = version_int(gv) if gv else 0
    todo = []
    for source, base, wid in mod_bases(user_dir, steam_dirs):
        try:
            names = sorted(os.listdir(base), key=str.lower)
        except OSError:
            continue
        for n in names:
            p = os.path.join(base, n)
            if n.lower() == "examplemod" or not os.path.isdir(p):
                continue
            todo.append((source, p, wid))
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(todo) or 1))) as ex:
        found = list(ex.map(lambda t: read_mod(t[1], t[0], t[2], gi), todo))
    if stop is not None and stop.is_set():
        return [], 0
    mods, first = [], {}
    for m in found:
        if m is None:
            continue
        if m.mod_id in first:                  # the game keeps the first copy it finds
            win = first[m.mod_id]
            m._key = f"{m.mod_id}@{m.source.lower()}:{os.path.basename(m.folder)}"
            m.shadowed_by = win.key
            m.duplicate_of = win
        else:
            first[m.mod_id] = m
        m.game_version = gv
        mods.append(m)
    modscan.compute_conflicts([m for m in mods if not m.shadowed_by], ignored)
    mods.sort(key=lambda m: (m.name.lower(), m.key))
    return mods, sum(1 for m in mods if m.conflicts)


def workshop_items(mods):
    """{workshop id: [mod keys]}: mods that came in one Workshop item."""
    out = {}
    for m in mods:
        if m.remote_id:
            out.setdefault(m.remote_id, []).append(m.key)
    return out


# ================================================================== default.txt / mods.txt
def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_active(text):
    """(mod IDs, map folder names) from default.txt / a save's mods.txt. ([], []) when the file isn't
    VERSION = 1 (the game ignores it then)."""
    text = _strip_comments(text.lstrip("\ufeff"))
    v = re.search(r"\bVERSION\s*=\s*(\d+)", text)
    if not v or v.group(1) != "1":
        return [], []

    def block(name):
        b = re.search(r"(?is)\b" + name + r"\s*\{(.*?)\}", text)
        return b.group(1) if b else ""
    mods = [x.strip().replace("\\", "") for x in re.findall(r"(?im)\bmod\s*=\s*([^,\r\n}]*)", block("mods"))]
    maps = [x.strip() for x in re.findall(r"(?im)\bmap\s*=\s*([^\r\n}]*?)\s*,?\s*$", block("maps"))]
    return [m for m in mods if m], [m for m in maps if m]


def format_active(mods, maps):
    """The file the way the game writes it (ActiveModsFile.toString)."""
    lines = ["VERSION = 1,", "", "mods", "{"]
    lines += [f"    mod = {m}," for m in mods]
    lines += ["}", "", "maps", "{"]
    lines += [f"    map = {m}," for m in maps]
    lines += ["}", ""]
    return NL.join(lines)


def read_active(path):
    try:
        return parse_active(read_text(path))
    except OSError:
        return [], []


def default_txt(user_dir):
    return os.path.join(user_dir, "mods", "default.txt")


def backup(path, backup_dir, keep=15):
    if not os.path.isfile(path):
        return ""
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    parent = os.path.basename(os.path.dirname(path))
    base = f"pz_{parent}_{os.path.basename(path)}"
    dst = os.path.join(backup_dir, f"{stamp}_{base}")
    shutil.copy2(path, dst)
    olds = sorted(f for f in os.listdir(backup_dir) if f.endswith("_" + base))
    for f in olds[:-keep]:
        try:
            os.remove(os.path.join(backup_dir, f))
        except OSError:
            pass
    return dst


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".pmc-tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def map_order(mod_maps, old_maps=()):
    """The maps block for these mods: maps already in the old order keep their places, new ones follow in
    load order, the game's own map last. mod_maps: map folder names in load order."""
    want = list(dict.fromkeys(mod_maps))
    if not want:
        return []
    out = [m for m in old_maps if m in want]
    out += [m for m in want if m not in out]
    return [m for m in out if m != VANILLA_MAP] + [VANILLA_MAP]


def write_active(path, mod_ids, maps, backup_dir=None):
    if backup_dir:
        backup(path, backup_dir)
    _write(path, format_active(mod_ids, maps))
    return path


def clear_loaded_txt(user_dir, backup_dir=None):
    """mods\\loaded.txt: IDs in it are added to default.txt at the game's next start; emptied so the
    playset is exactly what loads."""
    p = os.path.join(user_dir, "mods", "loaded.txt")
    try:
        if os.path.getsize(p) == 0:
            return False
    except OSError:
        return False
    if backup_dir:
        backup(p, backup_dir)
    _write(p, "")
    return True


# ================================================================== saves
def saves(user_dir):
    """[{"mode", "name", "path", "when", "mods", "maps"}] newest first."""
    out = []
    for path in glob.glob(os.path.join(user_dir, "Saves", "*", "*")):
        if not os.path.isdir(path):
            continue
        mt = os.path.join(path, "mods.txt")
        if not (os.path.isfile(mt) or os.path.isfile(os.path.join(path, "map_ver.bin")) or
                os.path.isfile(os.path.join(path, "players.db"))):
            continue
        mods, maps = read_active(mt) if os.path.isfile(mt) else ([], [])
        out.append({"mode": os.path.basename(os.path.dirname(path)), "name": os.path.basename(path),
                    "path": path, "when": _mtime(path), "mods": mods, "maps": maps})
    out.sort(key=lambda s: s["when"], reverse=True)
    return out


def latest_save(user_dir):
    """The save the game continues (latestSave.ini: name, then mode), as a saves() entry, or None."""
    try:
        with open(os.path.join(user_dir, "latestSave.ini"), encoding="utf-8", errors="replace") as f:
            lines = [l.strip() for l in f.read().splitlines() if l.strip()]
    except OSError:
        return None
    if len(lines) < 2:
        return None
    name, mode = lines[0], lines[1]
    for s in saves(user_dir):
        if s["name"] == name and s["mode"] == mode:
            return s
    return None


# ================================================================== presets and servers
def presets_file(user_dir):
    return os.path.join(user_dir, "Lua", "pz_modlist_settings.cfg")


def _id(v):
    return v.replace("\\", " ").split()[-1] if v.strip() else ""


def read_presets(user_dir):
    """The game's mod presets: [{"name", "mods": [ids]}] (the game keeps them unordered)."""
    out = []
    try:
        lines = read_text(presets_file(user_dir)).splitlines()
    except OSError:
        return out
    for i, line in enumerate(lines):
        if not line.strip() or (i == 0 and line.startswith("!fav!")) or ":" not in line:
            continue
        name, rest = line.split(":", 1)
        if not name:
            continue
        ids = [_id(v) for v in rest.split(";")]
        out.append({"name": name, "mods": [x for x in dict.fromkeys(ids) if x]})
    return out


def write_preset(user_dir, name, ids, backup_dir=None):
    """Adds (or replaces) a preset in the game's mod manager."""
    path = presets_file(user_dir)
    try:
        lines = read_text(path).splitlines()
    except OSError:
        lines = ["!fav!:"]
    if not lines or not lines[0].startswith("!fav!"):
        lines.insert(0, "!fav!:")
    clean = name.replace(":", " ").replace("\n", " ").strip() or "Playset"
    lines = [l for l in lines if not (l.split(":", 1)[0] == clean and not l.startswith("!fav!"))]
    lines.append(clean + ":" + "".join(f"{i};" for i in ids))
    if backup_dir:
        backup(path, backup_dir)
    _write(path, "\n".join(lines) + "\n")
    return clean


def servers(user_dir):
    """[{"name", "path", "mods": [ids], "maps": [...], "workshop": [ids]}] from Server/*.ini."""
    out = []
    for path in sorted(glob.glob(os.path.join(user_dir, "Server", "*.ini"))):
        try:
            text = read_text(path)
        except OSError:
            continue
        if not re.search(r"(?m)^\s*Mods\s*=", text):
            continue

        def val(key):
            m = re.search(r"(?m)^\s*" + key + r"\s*=(.*)$", text)
            return m.group(1).strip() if m else ""
        out.append({"name": os.path.splitext(os.path.basename(path))[0], "path": path,
                    "mods": [x.strip().replace("\\", "") for x in val("Mods").split(";") if x.strip()],
                    "maps": [x.strip() for x in val("Map").split(";") if x.strip()],
                    "workshop": [x.strip() for x in val("WorkshopItems").split(";") if x.strip()]})
    return out


def write_server(path, mod_ids, maps, workshop_ids, backup_dir=None):
    """Puts a playset into a server's .ini: Mods= (load order), Map=, WorkshopItems=. Other lines stay."""
    text = read_text(path)
    if backup_dir:
        backup(path, backup_dir)

    def put(t, key, value):
        line = f"{key}={value}"
        if re.search(r"(?m)^\s*" + key + r"\s*=", t):
            return re.sub(r"(?m)^\s*" + key + r"\s*=.*$", lambda _: line, t, count=1)
        return t.rstrip("\r\n") + NL + line + NL
    text = put(text, "Mods", ";".join(mod_ids))
    text = put(text, "WorkshopItems", ";".join(dict.fromkeys(workshop_ids)))
    if maps:
        text = put(text, "Map", ";".join(maps))
    _write(path, text)
    return path


# ================================================================== installing a download
def find_mod_folders(staging):
    """Mod folders inside a downloaded Workshop item / archive: (folder, mod folder name), in the shapes
    the Workshop and mirrors use: <item>/mods/<X>, <item>/Contents/mods/<X>, or a bare <X> with common,
    42 or mod.info inside."""
    out = []
    for root, dirs, files in os.walk(staging):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        names = {d.lower() for d in dirs}
        is_mod = ("common" in names and os.path.isfile(os.path.join(root, "common", "mod.info"))) or \
            any(folder_version(d) and os.path.isfile(os.path.join(root, d, "mod.info")) for d in dirs) or \
            ("mod.info" in {f.lower() for f in files} and os.path.basename(root).lower() not in ("common",) and
             not folder_version(os.path.basename(root)))
        if is_mod:
            if not any(os.path.commonpath([root, r]) == r for r, _ in out):
                out.append((root, os.path.basename(root)))
            dirs[:] = []
    return sorted(out, key=lambda t: t[0].count(os.sep))
