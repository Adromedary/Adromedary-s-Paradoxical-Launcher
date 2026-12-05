"""
A compatch report for two Project Zomboid mods: what clashes, the code involved (both mods' versions and
the game's), and a plan for a patch mod, ending with a prompt for an AI chat or a modder.
"""
import re
import time

from app.games import zomboid as Z

BUDGET = 14000                          # lines of code in the report at most


def _slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "", s)[:24] or "Mod"


def _read(path):
    try:
        return Z.read_text(path)
    except OSError:
        return ""


def lua_function(text, name):
    """The definition of a function (by its dotted name) from Lua source: its lines up to the matching end
    at the same indentation, or ''."""
    parts = name.split(".")
    dotted = r"\s*[.:]\s*".join(re.escape(p) for p in parts)
    rx = re.compile(rf"(?m)^([ \t]*)(?:function[ \t]+{dotted}[ \t]*\(|{dotted}[ \t]*=[ \t]*function\b)")
    m = rx.search(text)
    if not m:
        return ""
    indent = m.group(1)
    lines = text[m.start():].splitlines()
    out = []
    for i, ln in enumerate(lines):
        out.append(ln)
        if i and re.match(rf"^{re.escape(indent)}end\b", ln):
            break
        if len(out) > 400:
            out.append("-- ... (shortened)")
            break
    return "\n".join(out)


def script_object(text, typ, full):
    module, _, name = full.partition(".")
    m = re.search(rf"(?m)^\s*{re.escape(typ)}\s+{re.escape(name)}\s*\{{", text)
    if not m:
        return ""
    i, depth = m.end(), 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return f"module {module} {{\n    " + text[m.start():i].strip() + "\n}"


def build(an, issues, ka, kb, order=(), game="", game_version="", van=None, app_name=""):
    fa, fb = an.facts[ka], an.facts[kb]
    used = [0]
    pos = {k: i + 1 for i, k in enumerate(order)}
    L = []
    w = L.append

    def code(lang, text, label):
        lines = text.splitlines()
        if used[0] + len(lines) > BUDGET:
            w(f"*{label}: SHORTENED (the report is long already). The full file: see the path above.*")
            lines = lines[:max(20, BUDGET - used[0])]
        used[0] += len(lines)
        w(f"```{lang}")
        w("\n".join(lines))
        w("```")
    w(f"# Compatch report: {fa.name} + {fb.name}")
    w("")
    w(f"Made by {app_name or 'the launcher'} on {time.strftime('%Y-%m-%d %H:%M')} for {game or 'Project Zomboid'} "
      f"{game_version}.".rstrip())
    w("")
    w("## The two mods")
    w("")
    for f in (fa, fb):
        m = f.mod
        w(f"### {f.name}")
        w("")
        w(f"- Mod ID: `{m.mod_id}`; Workshop ID: {m.remote_id or '-'}; place in the load order: {pos.get(f.key, '-')}")
        w(f"- Folder: `{m.folder}` (version folder used: `{m.version_dir_name or 'top level'}`; made for {m.supported})")
        if m.require:
            w(f"- Requires: {', '.join(m.require)}")
        if m.load_after or m.load_before:
            w(f"- loadModAfter: {', '.join(m.load_after) or '-'}; loadModBefore: {', '.join(m.load_before) or '-'}")
        w(f"- Role: {f.role.role.name if f.role else '?'}; {len(m.files)} files")
        w("")
    w("## How Project Zomboid combines mods (the rules behind these problems)")
    w("")
    w("- Files: one copy per path. The game's files first, then each mod in load order (its `common` folder, "
      "then its version folder). A later mod's file with the same path replaces the earlier one completely.")
    w("- Lua: `media/lua/shared`, then `client` (and `server` on servers): the game's files, then each mod's in load "
      "order. Functions are globals: redefining `ISFoo.bar` replaces it for everyone unless the new version keeps "
      "the old one and calls it (a hook). The last definition loaded wins.")
    w("- Scripts (`media/scripts`): the game's files, then every mod's script files sorted by path (`template_` "
      "files first). An item, recipe or fixing defined again replaces the earlier definition whole (vehicles merge). "
      "So the winner depends on file names, not on load order.")
    w("- Translations, sandbox-options.txt, fileGuidTable.xml, registries.lua: read from every mod and merged.")
    w("- `require=` mods load before the mod (even when they're off); `loadModAfter` / `loadModBefore` only guide "
      "the in-game sorter.")
    w("")
    w("## What goes wrong")
    w("")
    for i in issues:
        w(f"### {i.title} ({i.severity})")
        w("")
        w(i.detail)
        if i.items:
            w("")
            for it in i.items[:40]:
                w(f"- `{it}`")
        if i.fix:
            w("")
            w(f"Fix: {i.fix}")
        w("")
    w("## The code involved")
    w("")
    kinds = {i.kind for i in issues}
    if "file_clash" in kinds or "merged" in kinds:
        shared = sorted(fa.mod.files & fb.mod.files)
        for rel in shared[:30]:
            if not rel.endswith((".lua", ".txt", ".xml", ".json")):
                continue
            ta, tb = _read(fa.mod.paths.get(rel, "")), _read(fb.mod.paths.get(rel, ""))
            if ta == tb:
                continue
            lang = "lua" if rel.endswith(".lua") else ""
            w(f"### `{rel}`")
            w("")
            gp = van.path(rel) if van is not None and getattr(van, "media", "") else ""
            if gp:
                w("The game's own copy:")
                code(lang, _read(gp), rel)
            w(f"{fa.name}'s copy (`{fa.mod.paths.get(rel)}`):")
            code(lang, ta, rel)
            w(f"{fb.name}'s copy (`{fb.mod.paths.get(rel)}`):")
            code(lang, tb, rel)
            w("")
    fns = sorted(set(fa.fn_defs) & set(fb.fn_defs))
    if "lua_override" in kinds and fns:
        for n in fns[:25]:
            w(f"### Function `{n}`")
            w("")
            for f in (fa, fb):
                for rel in f.fn_defs[n][:2]:
                    body = lua_function(_read(f.mod.paths.get(rel, "")), n)
                    if body:
                        w(f"{f.name} (`{rel}`)" + (" keeps the old function (hook)" if n in f.saves else
                                                  " replaces it outright") + ":")
                        code("lua", body, n)
            w("")
    objs = sorted(set(fa.script_objs) & set(fb.script_objs))
    if "script_override" in kinds and objs:
        for typ, full in objs[:30]:
            w(f"### Script object `{typ} {full}`")
            w("")
            for f in (fa, fb):
                rel = f.script_objs[(typ, full)][0]
                body = script_object(_read(f.mod.paths.get(rel, "")), typ, full)
                if body:
                    w(f"{f.name} (`{rel}`):")
                    code("", body, full)
            w("")
    slug = f"{_slug(fa.mod.mod_id)}_{_slug(fb.mod.mod_id)}_patch"
    w("## Patch plan")
    w("")
    w(f"Make a small mod that loads after both, e.g. `Zomboid/mods/{slug}/42/mod.info`:")
    w("")
    w("```")
    w(f"name={fa.name} + {fb.name} patch")
    w(f"id={slug}")
    w(f"require=\\{fa.mod.mod_id},\\{fb.mod.mod_id}")
    w(f"loadModAfter={fa.mod.mod_id},{fb.mod.mod_id}")
    w(f"versionMin={Z.short_version(game_version) or '42.0'}")
    w("```")
    w("")
    if "lua_override" in kinds:
        w("- Functions both replace: in the patch's own Lua file, define the function once, combining both mods' "
          "changes. Keep the old version and call it where possible (a hook), so later mods keep working:")
        w("")
        w("```lua")
        w("local original = ISFoo.bar")
        w("function ISFoo.bar(...)")
        w("    local result = original(...)")
        w("    -- both mods' additions here")
        w("    return result")
        w("end")
        w("```")
    if "file_clash" in kinds:
        w("- Files both ship: one merged copy at the same path in the patch (it loads last, so it wins).")
    if "script_override" in kinds:
        w("- Items or recipes both define: one merged definition in a script file whose name sorts after both mods' "
          "files (e.g. `media/scripts/zz_patch_items.txt`), since script winners go by file name.")
    w("- Test with both mods and the patch on; watch `Zomboid/console.txt` for `ERROR` lines naming `| MOD:`.")
    w("")
    w("## Prompt")
    w("")
    w("You are an experienced Project Zomboid Build 42 modder. Using this report:")
    w("1. Explain in plain words what breaks when both mods are on, and which mod's version wins today.")
    w("2. Write the complete patch mod described in the patch plan: mod.info and every file, ready to copy.")
    w("3. Merge both mods' changes; never drop a feature of either mod without saying so.")
    w("4. For Lua, keep the original functions and call them (hooks) instead of replacing them where possible.")
    w("5. For scripts, name the file so it sorts after both mods' files.")
    w("6. Use only functions and fields that appear in the code above or in the game; say when you're unsure.")
    w("7. If a piece of code is marked SHORTENED, ask for the full file before changing it.")
    w("8. End with a short test plan for the game.")
    return "\n".join(L) + "\n"
