"""
Any other game, added by you (Settings > Games > Add a game, or the game menu at the top).

You pick the game (a list of Workshop games, or any Steam app ID) and the folder its mods go in. The app
then knows nothing special about the game: every folder in that mod folder is one mod. Downloads (Steam
Workshop, SkyMods and the other sites) are matched to the game by its Steam app ID and installed as
<mod folder>\\<mod name>, with a small .pmc-source note saying which Workshop item it came from (like
Project Zomboid). The conflict check compares the mods' files: two mods with the same file (path inside
their folders) where the contents differ.

What each game does with its mod folder is up to the game: most read every mod in it (Cities: Skylines,
RimWorld's Mods folder, Kenshi...), some need mods turned on in their own menu as well.
"""
import json
import os
import re
import zlib

KIND = "generic"

# Workshop games to pick from (app IDs checked against Steam's store, 2026-12). SkyMods mirrors many of them;
# any other game can be added by its Steam app ID.
WORKSHOP_GAMES = [
    ("Age of Wonders III", "226840"), ("Age of Wonders: Planetfall", "718850"),
    ("American Truck Simulator", "270880"), ("ARK: Survival Evolved", "346110"), ("Arma 3", "107410"),
    ("Avorion", "445220"), ("Barotrauma", "602960"), ("BATTLETECH", "637090"),
    ("Call to Arms", "302670"), ("Call to Arms - Gates of Hell: Ostfront", "400750"),
    ("Cities: Skylines", "255710"), ("Civilization V", "8930"), ("Civilization VI", "289070"),
    ("Civilization: Beyond Earth", "65980"), ("Conan Exiles", "440900"), ("Darkest Dungeon", "262060"),
    ("Dawn of Man", "858810"), ("DayZ", "221100"), ("Divinity: Original Sin 2", "435150"),
    ("Don't Starve Together", "322330"), ("Endless Space 2", "392110"), ("Euro Truck Simulator 2", "227300"),
    ("From the Depths", "268650"), ("Garry's Mod", "4000"), ("Kenshi", "233860"), ("Left 4 Dead 2", "550"),
    ("Men of War: Assault Squad 2", "244450"), ("Mount & Blade II: Bannerlord", "261550"),
    ("Mount & Blade: Warband", "48700"), ("Necesse", "1169040"), ("Oxygen Not Included", "457140"),
    ("People Playground", "1118200"), ("Plague Inc: Evolved", "246620"), ("Planet Coaster", "493340"),
    ("Planet Zoo", "703080"), ("Prison Architect", "233450"), ("Ravenfield", "636480"), ("RimWorld", "294100"),
    ("Sins of a Solar Empire: Rebellion", "204880"), ("Space Engineers", "244850"), ("Starbound", "211820"),
    ("Stormworks: Build and Rescue", "573090"), ("Surviving Mars", "464920"),
    ("Surviving the Aftermath", "684450"), ("Tabletop Simulator", "286160"), ("Teardown", "1167630"),
    ("tModLoader (Terraria)", "1281930"), ("Total War: ATTILA", "325610"), ("Total War: EMPIRE", "10500"),
    ("Total War: MEDIEVAL II", "4700"), ("Total War: NAPOLEON", "34030"), ("Total War: PHARAOH", "1937780"),
    ("Total War: ROME II", "214950"), ("Total War: ROME REMASTERED", "885970"), ("Total War: SHOGUN 2", "34330"),
    ("Total War: THREE KINGDOMS", "779340"), ("Total War: WARHAMMER", "364360"),
    ("Total War: WARHAMMER II", "594570"), ("Total War: WARHAMMER III", "1142710"),
    ("Transport Fever", "446800"), ("Transport Fever 2", "1066780"), ("Unturned", "304930"),
    ("Victoria II", "42960"), ("Workers & Resources: Soviet Republic", "784150"), ("XCOM 2", "268500"),
]

_DIRS = {}            # normcase(mod folder) -> game name, for the games you added


def _norm(p):
    return os.path.normcase(os.path.normpath(p or ""))


def register(custom):
    """Make the games you added known everywhere (launcher.GAMES, game_of_mod_dir...).
    custom: {name: {"appid": "...", "mod_dir": "...", "exe": "..."}} from settings.json."""
    from app.core import launcher as LA
    for name in [n for n, g in LA.GAMES.items() if g.get("kind") == KIND and n not in (custom or {})]:
        del LA.GAMES[name]
    _DIRS.clear()
    for name, g in (custom or {}).items():
        if not name or not g.get("mod_dir"):
            continue
        LA.GAMES[name] = {"appid": str(g.get("appid", "")), "id": "g" + str(g.get("appid") or _slug(name)),
                          "load": None, "kind": KIND, "names": [name], "exe": [g["exe"]] if g.get("exe") else []}
        _DIRS[_norm(g["mod_dir"])] = name


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "", name.lower())[:20] or "game"


def is_mods_dir(mod_dir):
    return _norm(mod_dir) in _DIRS


def game_of(mod_dir):
    return _DIRS.get(_norm(mod_dir), "")


def mod_dirs():
    """[(game, mod folder)] of the games you added."""
    from app.core import launcher as LA
    out = []
    for d, name in _DIRS.items():
        g = LA.GAMES.get(name, {})
        if g.get("kind") == KIND:
            out.append((name, d))
    return out


# ------------------------------------------------------------------ which mods came from where
def source_note(folder):
    try:
        with open(os.path.join(folder, ".pmc-source"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def installed_items(mod_dir):
    """{Workshop id: [folders]} of mods the app installed into this mod folder."""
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


def safe_folder(title, item_id):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title or "").strip().rstrip(". ")
    name = re.sub(r"\s+", " ", name)[:80]
    return name or str(item_id or "mod")


def _content_root(staging):
    """The folder of a download that holds the mod: a single folder inside it (zips often wrap everything in
    one), else the download itself."""
    try:
        entries = [e for e in os.listdir(staging) if not e.startswith(".")]
    except OSError:
        return staging
    if len(entries) == 1 and os.path.isdir(os.path.join(staging, entries[0])):
        return os.path.join(staging, entries[0])
    return staging


def install(item, staging, mod_dir, source_name, registry_path):
    """The download becomes <mod folder>\\<mod name> (replacing an older copy of the same Workshop item)."""
    import shutil
    from app.core import installer
    root = _content_root(staging)
    if not os.path.isdir(root) or not os.listdir(root):
        raise RuntimeError("the download was empty")
    os.makedirs(mod_dir, exist_ok=True)
    old = installed_items(mod_dir).get(str(item.id), [])
    folder = old[0] if old else safe_folder(item.title, item.id)
    target = os.path.join(mod_dir, folder)
    if os.path.isdir(target) and folder not in old:       # another mod already has that name
        folder = f"{folder} [{item.id}]"
        target = os.path.join(mod_dir, folder)
    if os.path.isdir(target):
        shutil.rmtree(target)
    if root == staging:
        os.makedirs(target)
        for e in os.listdir(staging):
            shutil.move(os.path.join(staging, e), os.path.join(target, e))
    else:
        shutil.move(root, target)
    with open(os.path.join(target, ".pmc-source"), "w", encoding="utf-8") as f:
        json.dump({"id": item.id, "title": item.title, "source": source_name}, f)
    installer.record(registry_path, item, [folder], source_name)
    return f"installed as {folder}"


# ------------------------------------------------------------------ reading the mod folder
_SKIP_FILES = {".pmc-source", "thumbs.db", "desktop.ini", ".ds_store"}
_PICTURES = ("preview.png", "preview.jpg", "thumbnail.png", "thumbnail.jpg", "poster.png", "icon.png",
             "about/preview.png", "previewfile.png")


def read_mod(folder):
    """A modscan.ModInfo for one mod folder (every folder in the mod folder is one mod)."""
    from app.core.modscan import ModInfo
    note = source_note(folder)
    base = os.path.basename(folder)
    m = ModInfo("", note.get("title") or base, folder, remote_id=str(note.get("id") or ""))
    m.kind = KIND
    m._key = base
    m.mod_id = base
    m.folder_name = base
    total, newest, files = 0, 0.0, []
    for root, dirs, fns in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in fns:
            if fn.lower() in _SKIP_FILES:
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, folder).replace(os.sep, "/").lower()
            try:
                st = os.stat(p)
            except OSError:
                continue
            m.files.add(rel)
            m.paths[rel] = p
            m.sizes[rel] = st.st_size
            total += st.st_size
            newest = max(newest, st.st_mtime)
            files.append(rel)
    m.size, m.mtime, m.installed_at = total, newest, newest
    names = "\n".join(sorted(files))
    m.sig = f"{len(files)}:{total}:{int(newest)}:{zlib.crc32(names.encode('utf-8', 'replace')):08x}"
    for pic in _PICTURES:
        if pic in m.paths:
            m.picture = m.paths[pic]
            break
    m.require, m.load_after, m.load_before, m.incompatible = [], [], [], []
    m.supported = ""
    return m


def scan(mod_dir, stop=None, ignored=(), workers=8):
    """(mods sorted by name, number of mods sharing files with another)."""
    from concurrent.futures import ThreadPoolExecutor
    try:
        names = sorted(n for n in os.listdir(mod_dir)
                       if os.path.isdir(os.path.join(mod_dir, n)) and not n.startswith((".", "_")))
    except OSError:
        return [], 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        mods = [m for m in ex.map(lambda n: read_mod(os.path.join(mod_dir, n)), names) if m is not None]
        if stop is not None and stop.is_set():
            return [], 0
    for m in mods:
        if m.key in ignored or m.folder_name in ignored:
            m.ignored = True
    owners = {}
    for m in mods:
        for rel in m.files:
            owners.setdefault(rel, []).append(m)
    clashing = set()
    for rel, who in owners.items():
        if len(who) > 1:
            for a in who:
                clashing.add(a.key)
                for b in who:
                    if b is not a:
                        a.conflicts.setdefault(b, []).append(rel)
    for m in mods:
        for o in m.conflicts:
            m.conflicts[o] = sorted(m.conflicts[o])
    mods.sort(key=lambda m: m.name.lower())
    return mods, len(clashing)


def steam_name(net, appid):
    """The game's name on Steam for an app ID ('' when Steam doesn't know it)."""
    try:
        d = net.get_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=basic", gap=0.2)
        e = d.get(str(appid)) or {}
        return (e.get("data") or {}).get("name", "") if e.get("success") else ""
    except Exception:
        return ""
