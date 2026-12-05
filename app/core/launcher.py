"""
Starting a Paradox game directly, with a chosen list of mods in a chosen order.

How the official launcher does it (checked on a real CK3 1.20 install):
  * <install>/launcher/launcher-settings.json names the game exe (exePath, relative to the launcher
    folder), its arguments (exeArgs, e.g. -gdpr-compliant), the version and the Documents data folder.
  * When you press Play, the launcher writes the active playset's enabled mods, in order, into
    Documents/Paradox Interactive/<game>/dlc_load.json:
        {"enabled_mods": ["mod/2871648329.mod", ...], "disabled_dlcs": []}
    (newer launcher versions use content_load.json for Victoria 3 and EU5) and then starts the exe.
    The game has no command-line option for mods; it reads that file.
  * Playsets themselves live in launcher-v2.sqlite next to it.
So "Play" here = write that file (after a backup) + start the exe with its arguments. The launcher's
database is only read (import) unless you explicitly export a playset into it.
"""
import datetime
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid

IS_WIN = sys.platform.startswith("win")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class LauncherError(Exception):
    pass


# Documents folder name -> what we know about the game
GAMES = {
    "Crusader Kings III": {"appid": "1158310", "id": "ck3", "load": "dlc_load.json",
                           "names": ["Crusader Kings III", "Crusader Kings 3"], "exe": ["binaries/ck3.exe", "binaries/ck3"]},
    "Stellaris": {"appid": "281990", "id": "stellaris", "load": "dlc_load.json",
                  "names": ["Stellaris"], "exe": ["stellaris.exe", "stellaris"]},
    "Hearts of Iron IV": {"appid": "394360", "id": "hoi4", "load": "dlc_load.json",
                          "names": ["Hearts of Iron IV", "Hearts of Iron 4"], "exe": ["hoi4.exe", "hoi4"]},
    "Europa Universalis IV": {"appid": "236850", "id": "eu4", "load": "dlc_load.json",
                              "names": ["Europa Universalis IV", "Europa Universalis 4"], "exe": ["eu4.exe", "eu4"]},
    "Imperator": {"appid": "859580", "id": "imperator", "load": "dlc_load.json",
                  "names": ["Imperator: Rome", "Imperator Rome", "Imperator"], "exe": ["binaries/imperator.exe", "binaries/imperator"]},
    "Victoria 3": {"appid": "529340", "id": "victoria3", "load": "content_load.json",
                   "names": ["Victoria 3", "Victoria III"], "exe": ["binaries/victoria3.exe", "binaries/victoria3"]},
    "Europa Universalis V": {"appid": "3450310", "id": "eu5", "load": "content_load.json",
                             "names": ["Europa Universalis V", "Europa Universalis 5"], "exe": ["binaries/eu5.exe", "binaries/eu5"]},
    "Crusader Kings II": {"appid": "203770", "id": "ck2", "load": None,
                          "names": ["Crusader Kings II", "Crusader Kings 2"], "exe": ["CK2game.exe", "ck2"]},
    # not a Paradox game: its own kind (app/games/zomboid.py); the key is the game's name, not a folder
    "Project Zomboid": {"appid": "108600", "id": "pz", "load": "default.txt", "kind": "zomboid",
                        "names": ["ProjectZomboid", "Project Zomboid"],
                        "exe": ["ProjectZomboid64.exe", "ProjectZomboid64", "ProjectZomboid64.sh", "projectzomboid.sh"]},
}


def _zomboid(game):
    return GAMES.get(game, {}).get("kind") == "zomboid"


def game_info(game):
    return GAMES.get(game, {})


def data_dir_of(mod_dir):
    """Documents/Paradox Interactive/<game> for its mod folder."""
    return os.path.dirname(os.path.normpath(mod_dir))


# ================================================================== finding the installed game
def _reg_values(root, path, view=0):
    import winreg
    out = {}
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | view) as k:
            i = 0
            while True:
                try:
                    n, v, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[n] = v
                i += 1
    except OSError:
        pass
    return out


def _reg_subkeys(root, path, view=0):
    import winreg
    out = []
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | view) as k:
            i = 0
            while True:
                try:
                    out.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
    except OSError:
        pass
    return out


def steam_roots():
    """Where Steam itself is installed (registry on Windows; the usual places on Linux and macOS,
    including the Flatpak and Snap versions)."""
    roots = []
    if IS_WIN:
        import winreg
        for hive, path, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
            v = _reg_values(hive, path).get(name)
            if v and os.path.isdir(v):
                roots.append(os.path.normpath(v))
    else:
        h = os.path.expanduser("~")
        for p in (os.path.join(h, ".steam", "steam"), os.path.join(h, ".steam", "root"),
                  os.path.join(h, ".local", "share", "Steam"),
                  os.path.join(h, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
                  os.path.join(h, "snap", "steam", "common", ".local", "share", "Steam"),
                  os.path.join(h, "Library", "Application Support", "Steam")):
            if os.path.isdir(os.path.join(p, "steamapps")):
                roots.append(os.path.realpath(p))
    return list(dict.fromkeys(roots))


def steam_libraries():
    """Steam library folders (Steam's own folder and the ones in libraryfolders.vdf)."""
    roots = steam_roots()
    libs = []
    for r in roots:
        libs.append(r)
        vdf = os.path.join(r, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, encoding="utf-8", errors="replace") as f:
                for p in re.findall(r'"path"\s+"([^"]+)"', f.read()):
                    libs.append(os.path.normpath(p.replace("\\\\", "\\") if IS_WIN else p))
        except OSError:
            pass
    libs = [l if IS_WIN else os.path.realpath(l) for l in libs]
    return list(dict.fromkeys(l for l in libs if os.path.isdir(l)))


def _steam_install(appid):
    for lib in steam_libraries():
        acf = os.path.join(lib, "steamapps", f"appmanifest_{appid}.acf")
        try:
            with open(acf, encoding="utf-8", errors="replace") as f:
                m = re.search(r'"installdir"\s+"([^"]+)"', f.read())
        except OSError:
            continue
        if m:
            d = os.path.join(lib, "steamapps", "common", m.group(1))
            if os.path.isdir(d):
                return d
    return ""


def _registry_installs(names):
    """Install folders from GOG's registry keys and Windows' list of installed programs."""
    if not IS_WIN:
        return []
    import winreg
    want = [n.lower() for n in names]
    out = []
    for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        base = r"SOFTWARE\GOG.com\Games"
        for sub in _reg_subkeys(winreg.HKEY_LOCAL_MACHINE, base, view):
            v = _reg_values(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, view)
            if str(v.get("gameName", "")).lower() in want and v.get("path"):
                out.append(v["path"])
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
            for sub in _reg_subkeys(hive, base, view):
                v = _reg_values(hive, base + "\\" + sub, view)
                name = str(v.get("DisplayName", "")).lower()
                loc = v.get("InstallLocation") or ""
                if loc and any(name == w or name.startswith(w + " ") or name.startswith(w + ":") for w in want):
                    out.append(loc)
    return [os.path.normpath(p) for p in dict.fromkeys(out) if os.path.isdir(p)]


_MOUNTED = re.compile(r"Mounted Data: (.+)/game(?:/dlc/[^/]+)?/?\s*$")


def installs_from_logs(game, user_dir):
    """Install folders the game itself names in its last logs ("Mounted Data: <install>/game/..."), for
    copies no Steam library, GOG key or programs list knows (other installers, moved folders)."""
    if _zomboid(game):
        from app.games import zomboid as Z
        return Z.installs_from_logs(user_dir)
    out = []
    for log in (os.path.join(user_dir, "logs", "debug.log"), os.path.join(user_dir, "logs", "game.log")):
        try:
            with open(log, encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f):
                    if n > 400:
                        break
                    m = _MOUNTED.search(line)
                    if m:
                        out.append(os.path.normpath(m.group(1).strip()))
        except OSError:
            continue
    return [d for d in dict.fromkeys(out) if looks_like_install(game, d)]


def looks_like_install(game, folder):
    if not folder or not os.path.isdir(folder):
        return False
    if _zomboid(game):
        from app.games import zomboid as Z
        return Z.looks_like_install(folder)
    if game_info(game).get("kind") == "generic":
        return True
    s = read_launcher_settings(folder)
    if s and s.get("gameId") and game_info(game).get("id") and s["gameId"] != game_info(game)["id"]:
        return False
    if s:
        return True
    return any(os.path.isfile(os.path.join(folder, e)) for e in game_info(game).get("exe", []))


def on_steam(game):
    """Is this game installed through Steam on this PC? (a good hint that it's owned there)"""
    info = game_info(game)
    try:
        return bool(info and _steam_install(info["appid"]))
    except Exception:
        return False


def find_installs(game):
    """Install folders of this game found on this PC (Steam, GOG, installed-programs list)."""
    info = game_info(game)
    if not info:
        return []
    found = []
    d = _steam_install(info["appid"])
    if d:
        found.append(d)
    found += _registry_installs(info["names"])
    return [f for f in dict.fromkeys(found) if looks_like_install(game, f)]


# ================================================================== launcher-settings.json
def read_launcher_settings(install):
    p = os.path.join(install, "launcher", "launcher-settings.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return {}


def game_exe(game, install):
    """(exe path, [arguments], version text, platform) for starting the game the way the launcher does."""
    if _zomboid(game):
        from app.games import zomboid as Z
        exe = Z.exe_of(install)
        if not exe:
            raise LauncherError(f"couldn't find ProjectZomboid64 in {install}")
        return exe, [], "", "steam" if "steamapps" in install.lower() else ""
    s = read_launcher_settings(install)
    exe, args = "", []
    if s.get("exePath"):
        exe = os.path.normpath(os.path.join(install, "launcher", s["exePath"]))
        args = [a for a in s.get("exeArgs", []) if isinstance(a, str)]
    if not IS_WIN and exe.lower().endswith(".exe"):
        exe = ""                                       # a Windows path in a native copy's settings: look again
    if not exe or not os.path.isfile(exe):
        cands = game_info(game).get("exe", [])
        if not IS_WIN:                                 # the native game first; a Windows copy runs through Proton
            cands = sorted(cands, key=lambda c: c.lower().endswith(".exe"))
        for cand in cands:
            p = os.path.join(install, cand)
            if os.path.isfile(p):
                exe = p
                break
    if not exe or not os.path.isfile(exe):
        raise LauncherError(f"couldn't find the game's program in {install}")
    return exe, args, s.get("version", ""), s.get("distPlatform", "")


def installed_version(install):
    """'1.20.0.2' from launcher-settings.json ('1.20.0.2 (Crozier)'), or ''."""
    m = re.search(r"\d+(\.\d+)+", read_launcher_settings(install).get("version", "") or "")
    return m.group(0) if m else ""


# ================================================================== the load file
def read_load_file(game, data_dir):
    """Mod list the game will load next: [.mod file names] in order (from dlc_load/content_load), or
    [mod IDs] from mods/default.txt for Project Zomboid. Games you added have none: []."""
    if game_info(game).get("kind") == "generic":
        return []
    if _zomboid(game):
        from app.games import zomboid as Z
        return Z.read_active(Z.default_txt(data_dir))[0]
    name = game_info(game).get("load") or "dlc_load.json"
    p = os.path.join(data_dir, name)
    try:
        with open(p, encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        return []
    entries = d.get("enabled_mods") or d.get("enabledMods") or []
    out = []
    for e in entries:
        v = e.get("path", "") if isinstance(e, dict) else str(e)
        out.append(os.path.basename(v.replace("\\", "/").rstrip("/")))
    return [k if k.lower().endswith(".mod") else k + ".mod" for k in out if k]


def _backup(path, backup_dir, keep=15):
    if not os.path.isfile(path):
        return ""
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = os.path.basename(path)
    dst = os.path.join(backup_dir, f"{stamp}_{base}")
    shutil.copy2(path, dst)
    olds = sorted(f for f in os.listdir(backup_dir) if f.endswith("_" + base))
    for f in olds[:-keep]:
        try:
            os.remove(os.path.join(backup_dir, f))
        except OSError:
            pass
    return dst


def write_load_file(game, data_dir, mod_keys, backup_dir):
    """Make the game load exactly these .mod files, in this order. DLC settings are left untouched.
    Returns the path written."""
    info = game_info(game)
    if _zomboid(game):                      # mods/default.txt; the map order is kept (Play sets it itself)
        from app.games import zomboid as Z
        path = Z.default_txt(data_dir)
        old_maps = Z.read_active(path)[1]
        Z.clear_loaded_txt(data_dir, backup_dir)
        return Z.write_active(path, list(mod_keys), old_maps, backup_dir)
    name = info.get("load")
    if not name:
        raise LauncherError(f"starting {game} with a mod list isn't supported")
    path = os.path.join(data_dir, name)
    existing = {}
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                existing = json.load(f)
        except Exception:
            existing = {}
    if name == "dlc_load.json":
        data = dict(existing) if isinstance(existing, dict) else {}
        data["enabled_mods"] = ["mod/" + k for k in mod_keys]
        data.setdefault("disabled_dlcs", [])
    else:
        # content_load.json: copy the shape the official launcher used last time
        sample = (existing.get("enabledMods") or [None])[0] if isinstance(existing, dict) else None
        if sample is None:
            raise LauncherError(f"{name} has no example entry yet. Start the game once from the official "
                                "launcher with at least one mod enabled, then Play works from here.")
        mod_dir = os.path.join(data_dir, "mod")

        def entry(k):
            folder_style = isinstance(sample, dict) and not str(sample.get("path", "")).lower().endswith(".mod")
            target = os.path.join(mod_dir, os.path.splitext(k)[0]) if folder_style else os.path.join(mod_dir, k)
            if isinstance(sample, dict):
                e = dict(sample)
                e["path"] = target
                return e
            return target
        data = dict(existing)
        data["enabledMods"] = [entry(k) for k in mod_keys]
    _backup(path, backup_dir)
    tmp = path + ".pmc-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)
    return path


# ================================================================== processes
def running(image):
    """Is a program with this name running? ('steam.exe' also finds 'steam' on Linux and macOS.)"""
    if not IS_WIN:
        want = os.path.splitext(image)[0].lower() if image.lower().endswith(".exe") else image.lower()
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        first = f.read().split(b"\0", 1)[0].decode("utf-8", "replace")
                except OSError:
                    continue
                name = os.path.basename(first.replace("\\", "/")).lower()
                if name in (want, want + ".exe", want + ".sh"):
                    return True
        except OSError:
            pass
        if sys.platform == "darwin":
            try:
                return subprocess.run(["pgrep", "-x", want], capture_output=True, timeout=10).returncode == 0
            except Exception:
                return False
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"], capture_output=True,
                             text=True, creationflags=NO_WINDOW, timeout=15).stdout
    except Exception:
        return False
    return image.lower() in out.lower()


def launcher_running():
    return running("dowser.exe") or running("Paradox Launcher.exe")


def proton_copy(exe):
    """A Windows copy of the game on Linux / macOS: it has to start through Steam (Proton)."""
    return not IS_WIN and exe.lower().endswith(".exe")


JVM_PREFIXES = ("-X", "-D", "-agentlib:", "-agentpath:", "-javaagent:", "--add-opens", "--add-exports",
                "--add-modules", "--enable-native-access", "--enable-preview", "-ea", "-da", "-server", "-verbose")


def split_options(text):
    """The Settings' launch options text -> list of arguments (quotes keep spaces together)."""
    import shlex
    text = (text or "").strip()
    if not text:
        return []
    try:
        parts = shlex.split(text, posix=not IS_WIN)
    except ValueError:
        parts = text.split()
    return [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in parts]


def launch_args(game, extra, options):
    """Arguments added after the game's own: the app's switches (extra) plus your launch options.
    Project Zomboid's ProjectZomboid64.exe passes what comes before "--" to Java and the rest to the game, so
    Java options (-Xmx..., -agentlib:..., -javaagent:..., -D...) go first, then "--", then game options.
    If you typed a "--" yourself, your split is kept as it is."""
    opts = split_options(options)
    if not _zomboid(game):
        return list(extra) + opts
    if "--" in opts:
        i = opts.index("--")
        jvm, game_opts = opts[:i], opts[i + 1:]
    else:
        jvm = [o for o in opts if o.startswith(JVM_PREFIXES)]
        game_opts = [o for o in opts if not o.startswith(JVM_PREFIXES)]
    if jvm:
        return jvm + ["--"] + list(extra) + game_opts
    return list(extra) + game_opts


def start_game(exe, args, extra=(), appid=""):
    if proton_copy(exe):
        steam = shutil.which("steam") or shutil.which("flatpak") and "flatpak"
        if not steam or not appid:
            raise LauncherError("This is the Windows copy of the game (Steam Play / Proton). Start it from Steam: "
                                "the mod list is already written for it.")
        cmd = (["flatpak", "run", "com.valvesoftware.Steam"] if steam == "flatpak" else [steam]) + \
            ["-applaunch", appid] + list(args) + list(extra)
        try:
            return subprocess.Popen(cmd, close_fds=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            raise LauncherError(f"couldn't ask Steam to start the game ({e})")
    if not IS_WIN and not os.access(exe, os.X_OK):
        try:
            os.chmod(exe, os.stat(exe).st_mode | 0o111)
        except OSError:
            pass
    try:
        return subprocess.Popen([exe] + list(args) + list(extra), cwd=os.path.dirname(exe),
                                close_fds=True)
    except OSError as e:
        raise LauncherError(f"couldn't start {os.path.basename(exe)} ({e})")


def biggest_exe(folder):
    """The largest program at the top of a game folder (usually the game itself), or ''."""
    best, size = "", 0
    try:
        for n in os.listdir(folder):
            p = os.path.join(folder, n)
            low = n.lower()
            if not os.path.isfile(p) or any(w in low for w in ("unins", "setup", "crash", "redist", "launcher_",
                                                                "vc_", "dxsetup", "report")):
                continue
            if (IS_WIN and low.endswith(".exe")) or (not IS_WIN and os.access(p, os.X_OK) and "." not in n):
                s = os.path.getsize(p)
                if s > size:
                    best, size = p, s
    except OSError:
        return ""
    return best


def open_steam_run(appid, options=()):
    """Ask Steam to start a game (steam://run/<app id>//<options>)."""
    import urllib.parse
    url = f"steam://run/{appid}//" + urllib.parse.quote(" ".join(options)) if options else f"steam://run/{appid}"
    try:
        if IS_WIN:
            os.startfile(url)
        else:
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise LauncherError(f"couldn't ask Steam to start the game ({e})")


def start_steam():
    try:
        if IS_WIN:
            os.startfile("steam://open/main")  # noqa
        else:
            subprocess.Popen(["xdg-open", "steam://open/main"])
    except Exception:
        pass


# ================================================================== the official launcher's playsets
def _open_ro(db):
    uri = "file:" + db.replace("\\", "/") + "?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True)


def read_playsets(db):
    """[{"name", "active", "mods": [(.mod file name, enabled)]}] from launcher-v2.sqlite (read-only)."""
    if not os.path.isfile(db):
        return []
    out = []
    con = _open_ro(db)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(playsets)")}
        where = "WHERE isRemoved = 0" if "isRemoved" in cols else ""
        for pid, name, active in con.execute(f"SELECT id, name, isActive FROM playsets {where} ORDER BY name"):
            rows = con.execute("SELECT m.gameRegistryId, pm.enabled, pm.position FROM playsets_mods pm "
                               "JOIN mods m ON m.id = pm.modId WHERE pm.playsetId = ? "
                               "ORDER BY pm.position", (pid,)).fetchall()
            mods = []
            for reg, enabled, _ in rows:
                if reg:
                    mods.append((os.path.basename(str(reg).replace("\\", "/")), bool(enabled)))
            out.append({"name": name, "active": bool(active), "mods": mods})
    finally:
        con.close()
    return out


NEEDED = {"playsets": {"id", "name", "isActive", "loadOrder", "createdOn"},
          "playsets_mods": {"playsetId", "modId", "enabled", "position"},
          "mods": {"id", "gameRegistryId", "displayName", "status", "source"}}


def export_playset(db, name, entries, mods_by_key, backup_dir, make_active=False):
    """Write a playset into the official launcher (only while it's closed, after a backup).
    entries: [(.mod file name, enabled)]; mods_by_key: {.mod file name: modscan.ModInfo}.
    Replaces a playset with the same name. Returns (playset name, number of mods)."""
    if not os.path.isfile(db):
        raise LauncherError("the official launcher hasn't created its database yet (start it once)")
    if launcher_running():
        raise LauncherError("close the Paradox launcher first; it overwrites its database while open")
    _backup(db, backup_dir, keep=10)
    con = sqlite3.connect(db, timeout=10)
    try:
        for table, cols in NEEDED.items():
            have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
            if not cols <= have:
                raise LauncherError("this launcher version stores playsets differently; export is not "
                                    "safe, so nothing was changed")
        now_ms = int(time.time() * 1000)
        pcols = {r[1] for r in con.execute("PRAGMA table_info(playsets)")}
        row = con.execute("SELECT id FROM playsets WHERE name = ?" +
                          (" AND isRemoved = 0" if "isRemoved" in pcols else ""), (name,)).fetchone()
        if row:
            pid = row[0]
            con.execute("DELETE FROM playsets_mods WHERE playsetId = ?", (pid,))
            con.execute("UPDATE playsets SET updatedOn = ? WHERE id = ?", (now_ms, pid))
        else:
            pid = str(uuid.uuid4())
            fields = {"id": pid, "name": name, "isActive": 0, "loadOrder": "custom", "createdOn": now_ms,
                      "updatedOn": now_ms}
            fields = {k: v for k, v in fields.items() if k in pcols}
            con.execute(f"INSERT INTO playsets ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})",
                        list(fields.values()))
        mcols = {r[1] for r in con.execute("PRAGMA table_info(mods)")}
        n = 0
        for pos, (key, enabled) in enumerate(entries):
            reg = "mod/" + key
            r = con.execute("SELECT id FROM mods WHERE gameRegistryId = ?", (reg,)).fetchone()
            if r:
                mid = r[0]
            else:
                m = mods_by_key.get(key)
                mid = str(uuid.uuid4())
                fields = {"id": mid, "gameRegistryId": reg, "displayName": m.name if m else key,
                          "status": "ready_to_play", "source": "local",
                          "version": (m.version if m else "") or None,
                          "requiredVersion": (m.supported if m else "") or None,
                          "dirPath": (m.folder if m else "") or None,
                          "tags": json.dumps(m.tags if m else []),
                          "createdDate": int(time.time())}
                fields = {k: v for k, v in fields.items() if k in mcols}
                con.execute(f"INSERT INTO mods ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})",
                            list(fields.values()))
            con.execute("INSERT INTO playsets_mods (playsetId, modId, enabled, position) VALUES (?, ?, ?, ?)",
                        (pid, mid, 1 if enabled else 0, pos))
            n += 1
        if make_active:
            con.execute("UPDATE playsets SET isActive = 0")
            con.execute("UPDATE playsets SET isActive = 1 WHERE id = ?", (pid,))
        con.commit()
    except LauncherError:
        con.rollback()
        raise
    except sqlite3.Error as e:
        con.rollback()
        raise LauncherError(f"couldn't write the launcher's database ({e}); nothing was changed")
    finally:
        con.close()
    return name, n
