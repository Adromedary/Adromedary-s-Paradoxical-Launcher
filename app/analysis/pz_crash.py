"""
Project Zomboid crashes and errors, read from the game's own logs.

The game writes Zomboid\\console.txt (the running / last session) and keeps every session's log as
Zomboid\\Logs\\<date>_DebugLog.txt (older ones in Logs\\logs_<date>\\). Lines look like

    LOG  : Mod          f:0> loading errorMagnifier
    ERROR: Lua          f:812 at Lua(Vanilla).ISFoo.bar   > ...
    SEVERE: Missing tile definition: ...

and Lua stack traces name the mod of every frame: "function: onFill -- file: X.lua line # 12 | MOD: Name"
(or "| Vanilla"). So, unlike a Paradox crash, a Zomboid error usually says which mod it came from.

A session that ends with "GameThread exited." ended well. One that stops without it is only called a crash
when something shows the game actually broke: Java's crash report (hs_err_pid*.log, written next to the
game when the Java machine itself dies) dated with the session, or an exception / fatal error in the log's
last lines. Otherwise it was closed in a way that skipped the normal exit (Alt+F4 or the window's X while
loading, Task Manager) and is recorded as "closed", not as a crash. Each session gives: the mods it loaded (in order), their errors, missing
requirements and files mods replaced (the game logs `mod "X" overrides <path>`).

The objects match crash.py (Crash, Result, Suspect), so the Crashes tab shows them the same way.
"""
import glob
import os
import re
import time

from app.analysis import crash as C

LINE = re.compile(r"^(?:\[[\d\-: .]+\]\s*)?(LOG|WARN|ERROR|SEVERE|DEBUG|TRACE)\s*:\s*(\w+)\s+f:(\d+)(?:,\s*t:\d+)?(?:\s+at\s+([^>]*?))?\s*>\s?(.*)$")
MOD_FRAME = re.compile(r"\|\s*MOD:\s*(.+?)\s*$")
LUA_AT = re.compile(r"\bLua\(([^)]+)\)")
LUA_FILE = re.compile(r"file:\s*([\w./\\ -]+?\.lua)\b")
RX_LOADING = re.compile(r"^loading (\S.*?)\s*$")
RX_REQ = re.compile(r'required mod "([^"]+)" not found')
RX_OVERRIDE = re.compile(r'mod "([^"]+)" overrides (.+)$')
RX_VERSION = re.compile(r"(?:^|[\s>])version=(\d+(?:\.\d+)+)")
CLEAN_END = ("GameThread exited.", "Exiting...", "Shutting down")
RX_JAVA_HOME = re.compile(r"java\.home=(.+?)\s*$")
# in the last lines of a log that stopped without the normal exit: signs the game really broke
RX_FATAL = re.compile(r"A fatal error has been detected|EXCEPTION_ACCESS_VIOLATION|OutOfMemoryError|"
                      r"StackOverflowError|Exception in thread|java\.lang\.\w*Error\b|\bFATAL\b|Unhandled exception")
FATAL_TAIL = 25

C.KINDS.update({
    "pz_lua": (3.0, "Lua error", "a Lua error in this mod's code: something it does fails (a menu, an action, "
                                 "a timed event); repeated ones can stop the game"),
    "pz_java": (4.0, "Game code exception", "the game's own code threw an exception while running this mod's "
                                            "script: often a broken item, recipe or a call the game doesn't have"),
    "pz_modload": (5.0, "Mod not loaded", "a mod that couldn't be loaded (a required mod missing, a broken "
                                          "mod.info): everything that needs it fails"),
    "pz_tiles": (1.0, "Tiles and sprites", "missing tile or sprite definitions: invisible or wrong objects on "
                                           "the map"),
    "pz_script": (2.0, "Item / recipe script", "an item, recipe or other script the game couldn't read properly"),
})
for _k in ("pz_modload", "pz_java", "pz_lua", "pz_script", "pz_tiles"):
    if _k not in C.KIND_ORDER:
        C.KIND_ORDER.insert(0 if _k == "pz_modload" else C.KIND_ORDER.index("missing"), _k)


def _undot(ln):
    """Zomboid\\Logs copies of the log put a time in front and a full stop after every line."""
    return ln[:-1] if ln.startswith("[") and ln.endswith(".") else ln


class Entry(C.Entry):
    __slots__ = ("mods", "lua_ids")


class PZCrash(C.Crash):
    """One session's log (a crash when it didn't end well)."""

    deletable = False

    def __init__(self, path):
        super().__init__(path)
        self.name = os.path.basename(path)
        self.logs = {"error.log": path, "debug.log": path}
        self.loaded = []                 # mod IDs in load order
        self.required_missing = []
        self.overrides = []              # (mod id, path)
        self.ended = False
        self.frames = 0
        self.stage = ""
        self.exception_name = ""
        self.java_home = ""
        self.evidence = ""               # why a session that didn't end well counts as a crash ("" = just closed)
        try:
            self.when = os.path.getmtime(path)
            self.size = os.path.getsize(path)
        except OSError:
            self.when, self.size = 0, 0
        self._scan()

    def _scan(self):
        mode = False
        try:
            with open(self.folder, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            lines = []
        tail = lines[-60:]
        self.ended = any(any(c in ln for c in CLEAN_END) for ln in tail)
        for ln in lines:
            m = LINE.match(_undot(ln))
            if not m:
                continue
            level, sub, fr, at, msg = m.groups()
            fr = int(fr)
            self.frames = max(self.frames, fr)
            if sub == "Mod":
                lm = RX_LOADING.match(msg)
                if lm and lm.group(1) not in self.loaded:
                    self.loaded.append(lm.group(1))
                rq = RX_REQ.search(msg)
                if rq:
                    self.required_missing.append(rq.group(1))
                ov = RX_OVERRIDE.search(msg)
                if ov:
                    self.overrides.append((ov.group(1), ov.group(2).strip()))
            if not self.game_version:
                vm = RX_VERSION.search(msg)
                if vm:
                    self.game_version = vm.group(1)
            if not self.java_home and "java.home=" in msg:
                jm = RX_JAVA_HOME.search(msg)
                if jm:
                    self.java_home = jm.group(1).strip()
            if "Game Mode:" in msg:
                mode = True
        self.mod_names = list(self.loaded)
        self.stage = "play" if self.frames > 200 else ("load" if mode else "menu")
        if not self.ended:
            last = [_undot(ln) for ln in lines[-FATAL_TAIL:]]
            for ln in reversed(last):
                em = re.search(r"\b((?:java|zombie|se\.krka)\.[\w.$]*(?:Exception|Error))\b", ln)
                if em:
                    self.exception_name = em.group(1).rsplit(".", 1)[-1]
                    break
            fatal = next((ln for ln in reversed(last) if RX_FATAL.search(ln)), "")
            if fatal or self.exception_name:
                self.evidence = "the log ends with " + (self.exception_name or "a fatal error")
            else:
                hs = self.java_report()
                if hs:
                    self.evidence = f"Java's crash report {os.path.basename(hs)}"
                    self.logs["hs_err.log"] = hs

    @property
    def crashed(self):
        return not self.ended and bool(self.evidence)

    def java_report(self):
        """hs_err_pid*.log written while this session ran (in the game folder, the user folder or the folder
        the game started in)."""
        dirs = []
        if self.java_home:
            dirs.append(os.path.dirname(self.java_home.rstrip("\\/")))
        dirs.append(os.path.dirname(os.path.dirname(self.folder)))         # Zomboid\ (from Logs\x or Logs\logs_x\x)
        dirs.append(os.path.dirname(self.folder))
        start = self.when - max(60, min(6 * 3600, self.frames / 20 + 600))
        for d in dict.fromkeys(dirs):
            for p in glob.glob(os.path.join(d, "hs_err_pid*.log")):
                try:
                    t = os.path.getmtime(p)
                except OSError:
                    continue
                if start <= t <= self.when + 180:
                    return p
        return ""


class Session(PZCrash):
    """console.txt: the running (or last) session."""

    def __init__(self, user_dir):
        super().__init__(os.path.join(user_dir, "console.txt"))
        self.name = "Last session"

    @property
    def is_session(self):
        return True


def session_logs(user_dir):
    """Every session log the game kept, newest first."""
    out = glob.glob(os.path.join(user_dir, "Logs", "*DebugLog*.txt"))
    out += glob.glob(os.path.join(user_dir, "Logs", "logs_*", "*DebugLog*.txt"))
    out = [p for p in out if "-server" not in os.path.basename(p).lower()]
    return sorted(set(out), key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0, reverse=True)


def game_running(log):
    """A log written in the last 90 seconds belongs to a game that's probably still running."""
    try:
        return time.time() - os.path.getmtime(log) < 90
    except OSError:
        return False


def find_crashes(user_dir):
    """Sessions that crashed (stopped without the normal exit, with signs of a crash), newest first. Sessions
    closed with Alt+F4 / Task Manager while loading also lack the normal exit, but leave no such signs."""
    out = []
    for p in session_logs(user_dir)[:60]:
        c = PZCrash(p)
        if not c.crashed or game_running(p) or (not c.loaded and c.frames == 0):
            continue
        c.exception = "crash"
        c.exception_plain = (f"The game stopped without closing normally ({c.evidence}).")
        out.append(c)
    return out


def crash_stage(crash):
    return getattr(crash, "stage", ""), ""


def refresh_history(history, user_dir, crashes=None):
    """crash.History for Zomboid: every session log, crashed or ended well, with the mods it loaded."""
    known = history.ids()
    added = 0
    logs = {os.path.basename(p): p for p in session_logs(user_dir)[:200]}
    for s in history.sessions:                 # sessions 3.0 called crashes without any sign of one
        if s.get("id", "").startswith("pz_") and s.get("outcome") == "crash" and s["id"][3:] in logs:
            if not PZCrash(logs[s["id"][3:]]).crashed:
                s["outcome"] = "closed"
                added += 1
    for p in session_logs(user_dir)[:120]:
        sid = "pz_" + os.path.basename(p)
        if sid in known or game_running(p):
            continue
        c = PZCrash(p)
        if not c.loaded and c.frames == 0:
            continue
        outcome = "ok" if c.ended else ("crash" if c.crashed else "closed")
        if outcome in ("ok", "closed") and c.stage == "menu":
            continue                    # only a menu visit (or closed while loading): says little
        history.sessions.append({"id": sid, "time": c.when, "outcome": outcome, "stage": c.stage,
                                 "mods": list(c.loaded), "names": list(c.loaded)})
        added += 1
    if added:
        history.sessions.sort(key=lambda s: s.get("time", 0))
        history.save()
    return added


# ------------------------------------------------------------------ reading the errors
def read_log(path, max_entries=100000):
    """Entries (crash.Entry) of every WARN / ERROR / SEVERE line, with the stack trace that follows it."""
    out = []
    cur = None
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return out
    with f:
        for ln in f:
            ln = _undot(ln.rstrip("\n"))
            m = LINE.match(ln)
            if m:
                level, sub, fr, at, msg = m.groups()
                if level in ("ERROR", "SEVERE", "WARN") or "STACK TRACE" in msg or "Exception" in msg:
                    cur = Entry(fr, level[0], f"{sub}{(' ' + at.strip()) if at else ''}", msg.strip())
                    cur.files = []
                    out.append(cur)
                    if len(out) >= max_entries:
                        break
                else:
                    cur = None
                continue
            sev = re.match(r"^(?:\[[\d\-: .]+\]\s*)?SEVERE:\s*(.*)$", ln)
            if sev:
                cur = Entry("", "E", "General", sev.group(1).strip())
                out.append(cur)
                continue
            if cur is not None and ln.strip():
                if len(cur.text) < 6000:
                    cur.text += "\n" + ln.strip()
    for e in out:
        _classify(e)
    return out


def _classify(e):
    t = e.text
    low = t.lower()
    e.mods = [x.strip() for x in re.findall(r"\|\s*MOD:\s*([^|\n]+)", t) if x.strip()]
    e.lua_ids = [x for x in LUA_AT.findall(e.src + " " + t) if x != "Vanilla"]
    e.files = [Z_lower(p) for p in LUA_FILE.findall(t)]
    if "required mod" in low or "can't find mod.info" in low or "refusing to load" in low or \
            "tiledef" in low and "more than one mod" in low:
        e.kind = "pz_modload"
    elif "missing tile definition" in low or "sprite" in low and "not found" in low:
        e.kind = "pz_tiles"
    elif e.src.startswith("Lua") or "stack trace" in low or e.mods or "lua(" in low:
        e.kind = "pz_lua"
    elif "exception" in low:
        e.kind = "pz_java"
    elif e.src.startswith("General") and any(w in e.src for w in ("Script", "Recipe", "Item", "Fluid", "Craft")):
        e.kind = "pz_script"
    elif "texture" in low or "font" in low or "icon" in low:
        e.kind = "graphics"
    elif "translation" in low or "translate" in low:
        e.kind = "loc"
    else:
        e.kind = "other"


def Z_lower(p):
    return p.replace("\\", "/").strip().lower()


# ------------------------------------------------------------------ suspects
def analyse(crash, an, van=None, playset_keys=None, game_version="", hidden=None, history=None):
    R = C.Result(crash)
    if an is None:
        R.error = "The mod check hasn't finished yet."
        return R
    facts = an.facts
    by_id = {getattr(f.mod, "mod_id", k): k for k, f in facts.items()}
    by_name = {}
    for k, f in facts.items():
        by_name.setdefault(f.name.strip().lower(), k)
        by_name.setdefault(getattr(f.mod, "mod_id", k).strip().lower(), k)
    loaded = getattr(crash, "loaded", [])
    if loaded:
        R.keys = [by_id[i] for i in loaded if i in by_id]
        R.unknown_mods = [i for i in loaded if i not in by_id]
    else:
        R.keys = [k for k in (playset_keys or []) if k in facts]
    keys = R.keys
    S = {k: C.Suspect(k, facts[k].name) for k in keys}
    for i, k in enumerate(keys):
        S[k].position = i + 1
    owner = {}
    for k in keys:
        for rel in facts[k].files:
            if rel.endswith(".lua"):
                owner[rel.rsplit("/", 1)[-1]] = k
    entries = read_log(crash.logs["error.log"]) if "error.log" in crash.logs else []
    R.entries = entries
    R.stage = getattr(crash, "stage", "")
    R.phase = {"menu": "in the main menu (while loading the game's and the mods' files)",
               "load": "while loading or creating the world", "play": "while playing"}.get(R.stage, "")
    total = len(entries)
    last_from = max(0, total - 30)
    for i, e in enumerate(entries):
        R.by_kind[e.kind] = R.by_kind.get(e.kind, 0) + 1
        who = []
        for n in e.mods + e.lua_ids:
            k = by_name.get(n.strip().lower()) or by_id.get(n.strip())
            if k and k in S and k not in who:
                who.append(k)
        if not who:
            for p in e.files:
                k = owner.get(p.rsplit("/", 1)[-1])
                if k and k not in who:
                    who.append(k)
        if not who:
            if e.kind in ("pz_lua", "pz_java"):
                R.vanilla_errors += 1
            continue
        w = C.KINDS.get(e.kind, (0.3,))[0]
        late = i >= last_from
        for k in who[:2]:
            s = S[k]
            s.counts[e.kind] = s.counts.get(e.kind, 0) + 1
            s.samples.setdefault(e.kind, [])
            if len(s.samples[e.kind]) < 4:
                s.samples[e.kind].append(e)
            s.score += w * (3.0 if late else 1.0) / (1 + 0.15 * (s.counts[e.kind] - 1))
            if late:
                s.last_words += 1
    R.last = [e for e in entries[last_from:] if e.kind in ("pz_lua", "pz_java", "pz_modload")][-8:]
    for k, s in S.items():
        n = s.errors
        if n:
            kinds = ", ".join(f"{C.KINDS[x][1]}: {s.counts[x]}" for x in C.KIND_ORDER if s.counts.get(x))
            s.reasons.append((s.score, f"{n} error{'s' if n != 1 else ''} in the log name it ({kinds})"))
        if s.last_words and not crash.is_session:
            s.add(4.0, f"{s.last_words} of them came in the last moments before the game stopped")
    # missing requirements and mods that didn't load
    for rid in getattr(crash, "required_missing", []):
        for k in keys:
            if rid in getattr(facts[k].mod, "require", []):
                S[k].add(6.0, f'it needs "{rid}", which the game couldn\'t find, so it wasn\'t loaded')
                S[k].missing_deps.append(rid)
    # problems the check found in this mod set
    try:
        from app.analysis import analysis as A
        issues = A.playset_issues(an, keys, game_version)
    except Exception:
        issues = []
    R.issues = issues
    for i in issues:
        if i.severity not in ("critical", "high") or (hidden and hidden(i)):
            continue
        for k in i.mods:
            if k in S:
                S[k].issues.append(i)
                S[k].add(2.5 if i.severity == "critical" else 1.0, f"{i.title} (Conflicts tab)")
    # the history: mods that were in a session that ended well are less likely
    if history is not None:
        good = [h for h in history.good() if h.get("time", 0) < crash.when - 1]
        crashes = history.crashes()
        R.good_sessions = good[-5:]
        R.history_used = bool(good or crashes)
        for k, s in S.items():
            mid = getattr(facts[k].mod, "mod_id", k)
            in_good = [h for h in good if mid in (h.get("mods") or ())]
            if in_good:
                last = max(h["time"] for h in in_good)
                changed = getattr(facts[k].mod, "installed_at", 0) > last
                s.cleared = time.strftime("%d %b %H:%M", time.localtime(last))
                s.clear_factor = 0.6 if changed else 0.25
                s.score *= s.clear_factor
                s.reasons.append((0, f"it was in a game that ended well on {s.cleared}" +
                                     (" (updated since)" if changed else "")))
            elif good:
                s.add(3.0, "it was never in a game that ended well")
            hits = [h for h in crashes if mid in (h.get("mods") or ())]
            if len(hits) >= 2:
                s.add(1.5 * min(4, len(hits)), f"it was in {len(hits)} of the {len(crashes)} sessions that crashed")
    out = sorted(S.values(), key=lambda s: -s.score)
    top = out[0].score if out else 0
    for s in out:
        s.reasons.sort(key=lambda r: -r[0])
        if s.score >= 8 and s.errors and s.score >= top * 0.4:
            s.sure = "likely"
        elif s.score >= 3:
            s.sure = "possible"
        else:
            s.sure = "unlikely"
    R.suspects = out
    return R
