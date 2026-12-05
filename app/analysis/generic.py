"""
The conflict check for games the app knows nothing special about (games you added: app/games/generic.py).

Every folder in the game's mod folder is one mod. Two mods conflict where they ship the same file (the same
path inside their folders) with different contents: which copy the game uses depends on the game (its own
load order, or the folder names' order), so the other copy's change is lost. Byte-identical copies are fine
(shared libraries, the same texture in two packs).

Severity by what the file is: code and data the game reads (scripts, .dll, .lua, .xml, .json, .ini, .txt...)
matter most; pictures, sounds and models only change looks.
"""
import hashlib
import os
import pickle
import time

from app.analysis import analysis as A
from app.analysis import roles as R

ENGINE = "generic"

CODE = (".dll", ".lua", ".cs", ".py", ".js", ".xml", ".json", ".ini", ".cfg", ".txt", ".yml", ".yaml", ".lst",
        ".pack", ".pak", ".esp", ".esm", ".sii", ".scs", ".dat", ".csv", ".sql", ".nut", ".tbl", ".loc")
LOOKS = (".png", ".jpg", ".jpeg", ".dds", ".tga", ".bmp", ".psd", ".ogg", ".wav", ".mp3", ".fbx", ".obj",
         ".x", ".mesh", ".anim", ".webp", ".gif", ".ttf", ".otf")
DOCS = ("readme", "license", "licence", "changelog", "credits", "preview", "thumbnail", "workshop", "about/")

GENERIC_ROLES = [
    R.Role("g_code", "Code mod", "#1971c2", "⚙", 0, "ships code or data files the game reads"),
    R.Role("g_assets", "Looks", "#0b7285", "◐", 1, "pictures, sounds and models only"),
    R.Role("g_mixed", "Mod", "#495057", "⊞", 2, "a bit of everything"),
]
for _r in GENERIC_ROLES:
    R.BY_ID[_r.id] = _r
G_BY_ID = {r.id: r for r in GENERIC_ROLES}

A.DIAG.update({
    "g_file_clash": ("Only one mod's copy of these files is used: the other mod's change to them is lost (or "
                     "half of it, when the files belong together).", "likely", "order"),
})
A.ISSUE_KINDS.update({"g_file_clash": "Same files, different contents"})


def _doc(rel):
    return any(d in rel for d in DOCS) and not rel.endswith(CODE[:3])


def file_severity(rel):
    if rel.endswith(CODE):
        return "high" if rel.endswith((".dll", ".lua", ".cs", ".py", ".js", ".esp", ".esm", ".pak", ".pack")) \
            else "medium"
    return "low"


class NoGameFiles:
    """Stands in for "the game's own files" (the app doesn't read an added game's files)."""
    stamp = "generic:1"
    roots = []
    media = ""

    def all_names(self):
        return set()

    def path(self, rel):
        return ""


NO_GAME = NoGameFiles()


class GFacts(A.ModFacts):
    """ModFacts plus each file's content hash (to tell identical copies from real clashes)."""

    def __init__(self, mod, wid=""):
        super().__init__(mod, wid)
        self.hash = {}
        self.counts = {}
        self.role = None


def _file_hash(path, size):
    from app.core import modscan
    return modscan.file_hash(path) or f"size:{size}"


def read_facts(m, wid="", shared=None):
    f = GFacts(m, wid)
    for rel in m.files:
        kind = "code" if rel.endswith(CODE) else ("looks" if rel.endswith(LOOKS) else "other")
        f.counts[kind] = f.counts.get(kind, 0) + 1
        if shared is None or rel in shared:
            f.hash[rel] = _file_hash(m.paths.get(rel, ""), m.sizes.get(rel, 0))
    f.total = max(1, len(m.files))
    return f


def classify(f):
    c = f.counts
    code, looks = c.get("code", 0), c.get("looks", 0)
    if code and code >= looks * 0.2:
        rid, why = "g_code", f"{code} code / data files"
    elif looks and not code:
        rid, why = "g_assets", f"{looks} pictures, sounds or models"
    else:
        rid, why = "g_mixed", "a bit of everything"
    return R.RoleResult(G_BY_ID[rid], why, [], "", {}, [(rid, 1, why)])


class Store:
    """Facts kept per mod folder (only their hashes are slow to work out; modscan caches those anyway)."""

    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def _file(self, m):
        h = hashlib.sha1(os.path.normcase(os.path.abspath(m.folder)).encode("utf-8", "replace"))
        return os.path.join(self.folder, h.hexdigest()[:20] + ".pkl")

    def has(self, m, van=None):
        try:
            with open(self._file(m), "rb") as fh:
                return pickle.load(fh)[0] == m.sig
        except Exception:
            return False

    def prune(self, mods):
        keep = {os.path.basename(self._file(m)) for m in mods}
        try:
            for fn in os.listdir(self.folder):
                if fn.endswith(".pkl") and fn not in keep:
                    os.remove(os.path.join(self.folder, fn))
        except OSError:
            pass

    def load(self, m, wid=""):
        try:
            with open(self._file(m), "rb") as fh:
                sig, state = pickle.load(fh)
        except Exception:
            return None
        if sig != m.sig:
            return None
        f = GFacts.__new__(GFacts)
        f.__dict__.update(state)
        f.mod, f.key, f.name, f.wid = m, m.key, m.name, wid
        f.files = set(m.files)
        return f

    def save(self, f):
        try:
            p = self._file(f.mod)
            state = {k: v for k, v in f.__dict__.items() if k not in ("mod", "role")}
            with open(p + ".tmp", "wb") as fh:
                pickle.dump((f.mod.sig, state), fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(p + ".tmp", p)
        except Exception:
            pass


def analyze(mods, game_dir="", workshop=None, workshop_ids=None, stop=None, progress=None, cache_dir="",
            game_version="", store=None, workers=None):
    t0 = time.time()
    prog = progress or (lambda txt, p: None)
    an = A.Analysis()
    an.engine = ENGINE
    an.game_version = game_version
    wids = workshop_ids or {}
    owners = {}
    for m in mods:
        for rel in m.files:
            if not _doc(rel):
                owners.setdefault(rel, []).append(m)
    shared = {rel for rel, who in owners.items() if len(who) > 1}
    facts = {}
    for i, m in enumerate(mods):
        if stop is not None and stop.is_set():
            return an
        f = store.load(m, wids.get(m.key, "")) if store is not None else None
        if f is None or any(rel not in f.hash for rel in shared & m.files):
            f = read_facts(m, wids.get(m.key, ""), shared & m.files)
            if store is not None:
                store.save(f)
        facts[m.key] = f
        prog(f"Reading mods ({i + 1}/{len(mods)}): {m.name}", 0.05 + 0.8 * (i + 1) / max(1, len(mods)))
    an.facts = facts
    for f in facts.values():
        f.role = classify(f)
    prog("Comparing the mods", 0.9)
    pairs = {}
    for rel in shared:
        who = [facts[m.key] for m in owners[rel] if m.key in facts]
        for i, a in enumerate(who):
            for b in who[i + 1:]:
                p = tuple(sorted((a.key, b.key)))
                same = a.hash.get(rel) and a.hash.get(rel) == b.hash.get(rel)
                pairs.setdefault(p, []).append(A.FileConflict(rel, p[0], p[1], "same" if same else "clash"))
    an.conflicts = pairs
    rank = {"high": 0, "medium": 1, "low": 2}
    for p, cs in pairs.items():
        real = [c for c in cs if c.kind != "same"]
        if not real:
            continue
        worst = min((file_severity(c.rel) for c in real), key=lambda s: rank[s])
        a, b = facts[p[0]], facts[p[1]]
        n = len(real)
        an.issues.append(A.Issue(
            "g_file_clash", worst, p, f"Both have {n} of the same file{'s' if n != 1 else ''} (different contents)",
            f'"{a.name}" and "{b.name}" ship {n} file{"s" if n != 1 else ""} with the same path inside their '
            "folders. The game uses one copy only; which one depends on the game (often the mod loaded later, or "
            "the folder name that sorts later).", items=[c.rel for c in real][:40], order=True,
            score=n * (3 if worst == "high" else 1)))
    an.seconds = time.time() - t0
    prog("Done", 1.0)
    return an


def playset_issues(an, enabled, game_version="", installed=None):
    on = {k for k in enabled if k in an.facts}
    return [i for i in an.issues if all(k in on for k in i.mods)]


def build_edges(an, on, add, W):
    """Auto-sort for a game the app doesn't know: the smaller, more specific mod of two sharing files goes
    later (its copies are the deliberate ones, usually a patch for the bigger mod)."""
    keyset = {f.key for f in on}
    for (ka, kb), cs in an.conflicts.items():
        if ka not in keyset or kb not in keyset:
            continue
        clash = [c for c in cs if c.kind == "clash"]
        if not clash:
            continue
        a, b = an.facts[ka], an.facts[kb]
        small, big = (a, b) if len(a.mod.files) <= len(b.mod.files) else (b, a)
        add(big, small, min(W["clash_cap"], 4 + len(clash)), f'"{small.name}" is the smaller, more specific mod '
                                                             f"of the two sharing {len(clash)} file"
                                                             f"{'s' if len(clash) != 1 else ''}: its versions win",
            "clash", small)


# ------------------------------------------------------------------ report for two mods
def _read(path, limit=200000):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return ""


def build_report(an, issues, ka, kb, order=(), game="", game_version="", van=None, app_name=""):
    """A Markdown report for two mods sharing files, ending with a prompt for an AI chat or a modder."""
    import difflib
    fa, fb = an.facts[ka], an.facts[kb]
    pos = {k: i + 1 for i, k in enumerate(order)}
    L = [f"# Compatch report: {fa.name} + {fb.name}", "",
         f"Made by {app_name or 'the launcher'} on {time.strftime('%Y-%m-%d %H:%M')} for {game or 'the game'}.", "",
         "## The two mods", ""]
    for f in (fa, fb):
        m = f.mod
        L += [f"### {f.name}", "", f"- Folder: `{m.folder}`; Workshop ID: {m.remote_id or '-'}; "
              f"place in the playset: {pos.get(f.key, '-')}", f"- {len(m.files)} files", ""]
    L += ["## What goes wrong", ""]
    for i in issues:
        L += [f"### {i.title} ({i.severity})", "", i.detail, ""] + [f"- `{x}`" for x in i.items[:60]] + [""]
    L += ["## The files that differ", ""]
    budget = 6000
    for c in an.conflicts.get(tuple(sorted((ka, kb))), []):
        if c.kind == "same" or budget <= 0:
            continue
        rel = c.rel
        if not rel.endswith(CODE) or rel.endswith((".dll", ".pak", ".pack", ".esp", ".esm", ".scs", ".dat")):
            L += [f"- `{rel}` (binary: compare it in the game's own tools)", ""]
            continue
        ta, tb = _read(fa.mod.paths.get(rel, "")), _read(fb.mod.paths.get(rel, ""))
        diff = list(difflib.unified_diff(ta.splitlines(), tb.splitlines(), f"{fa.name}/{rel}", f"{fb.name}/{rel}",
                                         lineterm="", n=2))[:400]
        budget -= len(diff)
        L += [f"### `{rel}`", "", "```diff"] + diff + ["```", ""]
    L += ["## Prompt", "", f"I use the mods \"{fa.name}\" and \"{fb.name}\" together in {game or 'my game'}. They "
          "ship the same files with different contents (listed above, with the differences). Write a small patch "
          "mod that combines both versions of each file, so that both mods work, and tell me how the game decides "
          "which copy of a file it uses so I can make sure the patch wins.", ""]
    return "\n".join(L)
