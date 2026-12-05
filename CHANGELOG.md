# Changelog

## 3.0 (2026-12-01)

Project Zomboid, pop-up notifications, one download at a time.

### Project Zomboid
* A second kind of game (`app/games/`): Paradox games work as before; Project Zomboid has its own rules, taken
  from the game's code (Build 42.22).
* Mods from `Zomboid\mods`, Steam's Workshop downloads (`workshop\content\108600\<id>\mods`) and your own
  `Zomboid\Workshop` upload folder, in the game's search order (Workshop, Steam, mods). The same mod ID twice:
  the first copy wins, the other is listed and flagged.
* Build 42 layout: `common\` plus version folders; the version folder used is the highest one not newer than the
  game (and not older than 42.0); its files win over common's. Build 41 mods are listed but marked as not loading.
* `mod.info` read exactly like the game (including its quirks): require, incompatible, loadModAfter/Before,
  versionMin/Max, pack, tiledef (100-8189), category. Each mod is keyed by its mod ID.
* Library, Playsets, Conflicts, Crashes, Browse, Catch and updates work; the DLC tab is hidden.
* Playsets import the main menu's list (default.txt), the game's presets, every save's mods.txt and servers'
  `Mods=`; Library can show any of them.
* Play writes `mods\default.txt` (mods in order, map mods before `Muldraugh, KY`), empties `mods\loaded.txt`,
  and on request the last save's `mods.txt` (asks before removing mods from a running save); backups first.
  Debug mode passes `-debug`. The game's folder is also found from its log (`java.home`).
* Catch installs every mod folder of a download (`mods\<X>`, `Contents\mods\<X>`, bare) into `Zomboid\mods`, with
  a `.pmc-source` note for its Workshop ID. Browse understands the Build 41 / Build 42 tags.
* Conflicts: same file in two mods (whole-file, later wins; merged files like translations, sandbox options,
  fileGuidTable.xml and registries.lua excluded), the same game function replaced by two mods without a hook
  (and hooks that need the replacer first), the same script object in two mods (winner by file name), copies of
  game files (and ones older than the current game's), tile numbers, overlapping map cells, missing texture
  packs / tile files, clothing GUIDs, sandbox options, loot lists one mod empties and another fills, removed
  event handlers, global name clashes, declared incompatibilities, two variants of one Workshop item, missing
  or unloadable requirements, Build 41 / version range, broken mod.info, Java mods. Optional mods
  (`getActivatedMods():contains`) aren't flagged. Patches that require both mods of a pair solve its problems.
* Roles for Zomboid mods (tiles, map, framework, gameplay, vehicles, items, clothing, building, traits, loot,
  audio, animations, cosmetic, interface, patch, modpack, translation, Build 41 only).
* Auto-sort: require and loadModAfter/Before first, code that uses another mod's globals after it, patches after
  both, replacers before hooks, loot wipers before fillers, merged copies last, tiles / maps / frameworks early.
* Compatch reports for Zomboid: both copies of shared files (and the game's), both versions of each function
  and script object, a patch mod plan (mod.info with require / loadModAfter) and an AI prompt.
* Crashes: every session log in `Zomboid\Logs`; one without the game's normal end is a crash. Errors are blamed
  on the mod their stack trace names (`| MOD: name`); sessions that ended well clear their mods.

### Everywhere
* Notifications pop up in the bottom-left corner over the window (stacked, sliding in) instead of a strip that
  pushed the page down. Short ones hide after a few seconds (paused while hovered, with a countdown line);
  errors, crashes, waiting downloads, site checks, Play problems and the storage offer stay until handled.
* One download at a time is the default; existing settings were set to 1 once.
* Crash results come back through the app's own event queue.

### Update (2026-12-05): Neon palette, new icon, handier tabs
* **Neon palette** (Settings > Appearance; `common.py` `NEON`): near-black violet, cyan / magenta / per-tab neon
  colours, Bahnschrift on Windows, the app name in capitals, primary buttons as glowing outlines, magenta fills
  for selections and counters (`ACCENT_FILL`), a lit tube under the top bar (`Ribbon.neon`), and sharp corners
  everywhere (`_neon_corners` trims customtkinter's corner radii before any widget exists; pills and dots stay
  round). Always dark: the light/dark switch is hidden and the saved theme is kept for the other palettes.
* **New icon** (`assets/icon.ico`, `assets/icon.png`, drawn by `tools/make_icon.py`): a shaded app tile with a
  stack of mod layers and a play button; a simpler drawing for 16-32 px. Used for the .exe, every window, the
  splash, the header, What's new and the Linux desktop entry; the About glyph matches it.
* **Top bar**: Rescan, Updates and a new yellow **Check** (runs the playset check, then opens Conflicts) are
  labelled buttons as tall as Play (`TOOL_BTN`); on a narrow window they fold to icons last.
* **Conflicts**: the mods in a conflict's details (and the right-click menu) get **Remove**, which takes the mod
  out of the playset, with Undo in the notice.
* **Playsets**: a search box after the buttons (Ctrl+F; drag is paused while it filters). "Not in this
  playset" has Role, Made for, Added, From and Shares files columns, and clicking one shows its details (what it
  needs, which mods that are on it shares files with) with Add / Add turned off.
* **Library**: a **Panels** view of picture cards (game version, On / Off / Update / Conflict / Missing, role,
  size, version and file count), 80 at a time with "Show more"; click / Ctrl / Shift select, double-click opens
  the folder, right-click has the list's menu.
* **Browse**: a collection's side panel ends with the collection's own mod list (from Steam's
  GetCollectionDetails), each with Catch and Add to list, and Catch all / Add all to the catch list.
* **Add a game**: the game picker is a searchable list with a scrollbar (the drop-down ran off the screen).
* **Loading screen**: the banner (`assets/splash.jpg`, drawn by `tools/make_banner.py`) with a cyan-to-magenta
  progress bar, what's happening and the percentage. A plain Tk window on one canvas, sized and placed in real
  screen pixels before it appears (`work_area(whole=True)`: the whole monitor the mouse is on, at its current
  resolution) and put back in the middle if anything moves it; customtkinter's window scaling no longer touches
  it. Checked centred to the pixel at 1366x768, 1920x1080, 2560x1440 (150 %) and 3440x1440 (125 %), and in the
  built program.
* **GitHub page**: README rebuilt around a banner (`docs/banner.png`), badges, a screenshot gallery, the three
  palettes side by side and a games table, with the 2.x notes folded away; new screenshots throughout;
  `docs/social-preview.png` for the repository's social preview; `docs/RELEASE_NOTES_3.0.md` for the release;
  `tools/make_banner.py` draws the banner and preview from a screenshot. The welcome window names Project
  Zomboid and Workshop games.

### Update (2026-12-03): any game, steadier downloads, Zomboid analysis checked on a real collection
* **Any game** (`app/games/generic.py`, `app/analysis/generic.py`): game menu > "Add a game..." (or remove in
  Settings > Games). Pick from 67 Workshop games (app IDs checked against Steam's store) or type any app ID
  (Look up asks Steam for the name); choose the mod folder. Registered at start into `launcher.GAMES`
  (`kind: "generic"`), saved in settings.json `custom_games`. Scan: each folder = one mod (`.pmc-source` gives
  its Workshop id/title). Install: the download (unwrapped from a single top folder) goes to
  `<mod folder>\<mod name>` (or `<name> [id]` on a name clash), replacing an older copy of the same item. Check:
  same relative path, different content hash = `g_file_clash` (code/data high or medium, assets low; docs and
  identical copies ignored); report with diffs; Auto-sort puts the smaller mod later. Play: Steam
  (`steam://run/<app>`) when owned, else the biggest program in the install folder, else asks once. No
  Crashes/DLC tabs for them.
* **SteamCMD** (`SteamSource.fetch_batch` / `_watch`): the staging `steamapps/workshop` folder is emptied before
  and after each run. SteamCMD remembered every item it had downloaded there (appworkshop_<app>.acf); the app
  moves the files out, so the next run tried to update from missing files ("Missing game files" -> Failure)
  and then started "full workshop file validation" of 60+ items and sat there, until the 15-minute idle limit
  for logged-in runs. Results are now read from SteamCMD's console_log.txt too (the only way with its own
  console window); it is closed `LINGER` (40 s) after every item has its result, or after 180 s without
  activity once logged in (900 s before, for Steam Guard); timeouts count as results.
* **SkyMods**: its search pages (catalogue.smods.ru) now show a Cloudflare check too; when one search address
  is blocked the other is tried before giving up (with the cooldowns from the 12-02 update).
* **Crashes (Zomboid)**: a session without "GameThread exited." is a crash only with evidence: an
  hs_err_pid*.log dated with the session (game folder from the log's java.home, the user folder) or an
  exception / fatal error in the last 25 lines. Otherwise "closed" (Alt+F4 / Task Manager while loading);
  history entries 3.0 recorded as crashes are re-checked.
* **Zomboid analysis**, tested on a saved check of a 330-mod collection (720 issues before):
  - `read_text` turns CRLF into LF. With "\r" left in, every `$`-anchored rule failed on Windows-made files,
    so `local old = ISFoo.bar` wasn't seen as a hook: hooking mods showed as replacing functions outright.
  - Hooks written `ISFoo["bar"]` or passed to hook helpers count; event removals of a file's own locals are
    ignored, removals of the game's own handlers are low.
  - `xuiskin` blocks add up (ScriptType flags without ResetExisting, from the game's code): no conflict.
  - Patches: a mod replacing files of a mod it requires / loads after, files named after the other mod, or a
    pack replacing files of many mods (`_patcher`) -> `patch_override` (info) and an Auto-sort edge putting it
    after its base (Specific Loot vs 96 KI5 cars: the old rule put the bigger mod first and undid the patch).
  - `duplicate_mod` skips add-ons of each other and also finds copies from different Workshop items (>= 80 %
    of files).
  - Roles: vehicle scripts weigh more (one script = one car), vehicle Lua, add-ons take their base's role,
    loot by size of loot tables, models/shaders = Models & textures, name hints (weapons, clothing, music,
    traits, NPCs...), small patches requiring two mods stay Patch.
  - FACTS_VERSION 3, KNOWLEDGE_VERSION 2: every mod and the game are read again once.
* `logs\launcher_<date>.log`: the Catch log on disk (14 days kept).

### Update (2026-12-02): feedback on 3.0
* **Download all no longer hangs on "Checking..."**: the required-mods lookup read each mod's Workshop page one
  after another (two requests per mod, 40 s timeouts, Steam slowing repeated requests down), so 90 mods could
  take many minutes. It now reads 8 pages at a time (`workshop.required_of`: one request, 15 s, one retry),
  shows "Checking n/N", and stops after 75 s (`DEP_BUDGET`) to download with what it knows. Every check ends
  with a result even when it fails, and a second press (Download all again, or a row's ↓) no longer throws the
  first press's result away, which left its mods on "Checking..." for good. Pasted links being named show
  "Looking up...".
* **Human checks don't stop long runs**: a check that isn't ticked in time no longer blocks the site for the
  rest of the run (which failed every remaining mod at once). The site rests 45 s, 90 s, 3, 5, 10, 10 min after
  1-6 misses in a row (`net.CHECK_COOLDOWNS`; a pass resets it), and only then is left for the run. Mods that
  missed their check get one more try on that site at the end (`Engine._second_chance`, `Item.check_failed`,
  kept in the resume queue).
* **Check window**: blocks ~80 ad, pop-under and tracker networks (`browser_helper.AD_HOSTS`, as WebView2
  `--host-resolver-rules`; Cloudflare, the mod sites and the file storage are never blocked), turns off
  `window.open` and removes ad frames and overlays after each page load; when a download's widget hangs it
  reloads the page once before showing the window; closing it hides it; it is renewed every 25 operations
  and restarts by itself if it dies. Settings > General: "Block ads, pop-ups and trackers in the check
  window" (on).
* **Collections on the catch list**: a pasted collection becomes one entry (`catch_groups`, saved in
  `catch_list.json` "collections") showing "Name · N mods" and a combined status. Click to open it and remove
  single mods; ↓ downloads its remaining mods; ✕ removes it with its mods (after asking).
* **Browse, "Hide mods I have"**: pages are filled across the whole search (Steam's pages are read in order,
  up to 12 per click, mods you have skipped) instead of filtering each of Steam's pages, which gave pages of
  different lengths. Category chips measure their text as well as their requested size and lay out again once
  drawn, so they can't squeeze together.
* **Switching games restarts the app** into the chosen game after a confirmation (not while downloads or a
  check run), so every tab starts fresh.
* **Launch options** per game (Settings > Games), added by Play. Project Zomboid: Java options (`-Xmx`, `-D`,
  `-agentlib:`, `-javaagent:`...) go before `--` and game options after it, as ProjectZomboid64.exe expects; a
  `--` you type yourself is kept (`launcher.launch_args`).

## 2.2 (2026-11-20)

Ready for Crusader Kings III 1.21 "Florin" and Silk and Silver, and a DLC tab.

### Source in folders
* The code moved into folders: `app/core` (mods, games, DLC, playsets), `app/online` (Steam and the
  Workshop), `app/analysis` (conflicts, checks, crashes) and `app/gui` (the windows); the icon into `assets/`.
  `paradoxical_launcher.py` stays at the top and is still what you run and build; `gui_` file names lost
  their prefix inside `app/gui`.
* Settings, `.work`, downloads and history stay where they were (next to `paradoxical_launcher.py` or the
  program). Saved playset checks, mods' facts and remembered roles from before the move still load.
* Placeholder pictures in the DLC tab (for DLC without a thumbnail) follow the dark theme.

### DLC tab
* Every DLC installed with the game (`<game>/dlc/<folder>/<code>.dlc`, found through launcher-settings.json
  "dlcPath") as a card: its thumbnail, name and kind (Expansion, Core expansion, Flavour pack, Event pack,
  Cosmetic pack, Music pack; from the folder code and `dlc_metadata`), biggest and newest first.
* A switch per card, Turn all on / Turn all off, filters (All, Expansions, Packs, Off) and search; the tab's
  counter shows how many are off. Double-click a card (or Store) for the store page.
* Off DLC go into `dlc_load.json` "disabled_dlcs" (`dlc/dlc031_ep5/dlc031.dlc`), the switch the official
  launcher uses, at once and again on every Play (in case another launcher changed it). The first time, the
  choice already in dlc_load.json carries over. Saved per game.
* Crusader Kings III, Stellaris, Europa Universalis IV, Hearts of Iron IV and Imperator. Victoria 3 and Europa
  Universalis V (content_load.json) are listed but can't be turned off from here yet.

### Crusader Kings III 1.21
* The game's knowledge is learned again for 1.21 (new script words such as trade goods, roads and districts;
  the knowledge and every mod's facts are re-read once, as the reading rules changed).
* Buildings in 1.21's subfolders (`holding_buildings`, `regular_district_buildings`, `resource_district_buildings`,
  `trade_post_buildings`...) count as one set of buildings, as the game loads them: two mods changing the same
  building are found whichever subfolder or file they use.
* New check, "Game files moved since the mod was made": a mod file at a path the game no longer uses while the
  game has a file of that name elsewhere in the same folder (`common/buildings/00_castle_buildings.txt`, now
  `common/buildings/holding_buildings/00_castle_buildings.txt`). The mod's copy no longer replaces the game's,
  both load and things are defined twice. Remedy: "Needs an update".
* New folders named in conflicts: trade goods, trade good categories, toll levels, county trade goods, trade
  tasks, roads, road modifiers, districts, tax slots, legitimacy, lease contracts, title types, house relations
  and aspirations, confederations, puppets, diarchies, holy orders and more. Any other folder is named after
  itself ("message filter type") instead of "game object".

## 2.1 (2026-11-02)

The conflict check, rebuilt, many times faster, and only when you want it.

### Speed
* Each mod is read once: what it defines and uses is kept on disk (`.work/facts`, per mod version and game
  version), so a check only reads mods that are new or updated. Before, every check read every installed
  mod again, and any update of any mod started a full check.
* Mods are read on several processor cores at once (separate processes; big mods in pieces of about 6 MB
  so one total conversion doesn't hold the others up). Where that can't start, reading falls back to one
  process.
* Only what a check needs is read: texts in one language (English when the mod has it; a text key only
  clashes within one language), no pictures, models, sounds or interface sprites (their size stands in).
* Files that several mods replace are compared once per copy, with what each copy changed from the game
  kept from reading, instead of once per pair of mods.
* Finding compatches, declared dependencies and name matches no longer compares every mod with every
  other for every conflict (the slowest part of big playsets).
* Listing mods: one call per folder (`os.scandir`) instead of one per file, several mod folders at once,
  and two copies of a shared file are only read when their sizes match (fingerprints kept between starts).
* Measured on a 450-mod library: from 7 minutes to 2 minutes for a first check on two cores, about
  25 seconds when every mod was read before, and moments for a playset checked before.

### Checks per playset, saved, when you want them
* A check covers the active playset's mods (plus installed compatches and needed mods that are off, so it
  can say "turn it on").
* It runs when you press Check now (Conflicts, Playsets), before Auto-sort, and when you press Play after
  the playset changed since its last check: the app asks (Check, then play / Play without checking).
  Settings > Checks & sorting (and the first-start window) can make it check at every start instead.
* Every check is saved with its playset (`.work/checks`; the last 100 by default, adjustable). A
  combination checked before (a test mod turned off again, another playset) loads at once. The load order
  isn't part of it: which mod wins each file, Auto-sort and the playset's problems come from the check
  instantly.
* A check covers the app with a progress screen (bar, what it's reading, elapsed time, Cancel).
* When the playset changed since the check shown, Conflicts and Playsets say so, with Check now.

### Loading screen
* Centred on the monitor it opens on (from its real size on screen and the monitor's usable area), so it
  sits in the middle on ultrawide and scaled displays too. The first-start window is centred the same way.
* A real progress bar with a percentage that moves smoothly.

### Conflicts, rebuilt
* The app reads the game's own files once (cached per game version) and learns which script words refer
  to which kind of thing (`add_trait` → traits, `trigger_event` → events, `title:` → titles...), which
  folders merge object by object and which replace whole files, nested definitions (titles, trait groups,
  laws, faiths) and the game's renames.
* For each mod it knows what it adds, what it changes of the game, what it really uses from other mods and
  what it only checks for. Only uses make a requirement; checks (`has_trait`, compatibility files, "is this
  mod loaded" guards) mean optional extras ("Grand Remembrance has extras for Daughters of Lust").
* Workshop pages: "incompatible" needs a real statement naming the other mod; "report conflicts with
  another mod" or "compatibility break with the previous version" no longer count, and short names like
  "MOD" no longer match ordinary words.
* Recognised relations: packs that already contain another mod (one entry instead of dozens), submods and
  compatches overriding their base mod on purpose, placeholders for another mod's things, one author's
  shared code, blocks the game merges (genes, coat of arms), unchanged copies of game objects that undo
  another mod's change.
* Grading by how much is lost (folder weight, size of each object, number of objects); cosmetic-only
  overlaps capped; interface windows graded by how much the smaller side changed.
* New checks: a mod using things that exist nowhere (not in this game version or any installed mod, with
  the game's renames such as `scholar` → `erudite`), and effect blocks a mod puts into the game's own
  on-actions.
* Compatch reports: how the two mods relate, the game's notes on each kind of file, every object with the
  game's version, each mod's and what each changed (diffs), a patch plan with file names that sort after
  every rival, and a stricter AI prompt. Code is complete (shared files include the game's own copy);
  only a report too long for an AI chat shortens its biggest pieces, marked with where the full text is,
  and the prompt tells the AI to ask for those instead of guessing.
* The same mods always give the same result (files are read in a fixed order; texts are compared in
  English when a mod has English).

### Other
* The game's install folder is also found from the game's own logs (`Mounted Data: …/game`), for copies
  no Steam library, GOG key or installed-programs entry knows.
* Conflicts: things that exist nowhere say "Needs an update", the game's own on-actions "Up to its author".

## 2.0.1 (2026-10-24)

Linux support and a fix.

### Linux
* Runs on Linux: finds the native games' folders (`~/.local/share/Paradox Interactive`), Documents and
  Proton prefixes; Steam in its usual, Flatpak and Snap places with all its libraries; starts native
  copies directly and Proton copies through Steam; reads Windows mod paths from Proton prefixes;
  extracts .tar archives itself and .rar / .7z with bsdtar, 7z or unrar.
* `build_linux.sh` builds `dist/ParadoxicalLauncher`, `run_linux.sh` runs it from source, and
  `install_desktop_entry.sh` adds it to the applications menu.

### Fixes
* Playsets and Library: the details panel no longer logs "image pyimage… doesn't exist" errors
  (role badge pictures are made once and kept).

## 2.0 (2026-10-19)

The biggest update so far: conflicts you can act on, a smarter Auto-sort, playset rules, a new Crashes
tab, redesigned Settings and a Colorful palette. The app shows a "What's new" window once after updating.

### Conflicts
* Each conflict says what you'll notice in game, what solves it (load order, a compatch, turning one
  off...) and how sure the app is (certain, likely, possible).
* New checks: two mods setting the same game value (defines), the same interface template or type
  (the first file wins there), and a mod's copy of a game file leaving out things another mod uses.
  Conflicts over shared files list the exact objects each side loses.
* Compatches you have are recognised: their conflicts become harmless, Auto-sort loads them after
  both mods, and an installed compatch that's turned off is offered to you.
* Look for a compatch: searches the Workshop for a patch for the two mods, saying how sure it is and
  whether it may be outdated.
* Save compatch report: a Markdown file with everything needed to make a compatch, the objects both
  mods change side by side with the game's own, and a ready prompt for an AI chat.
* Conflicts you accept can be hidden (and shown again, also all at once from Settings > Sorting).

### Auto-sort 2 and Playsets
* Auto-sort loads recognised compatches after both mods they patch, keeps fix packs and total
  conversions near the top and puts interface mods near the bottom.
* The preview says how sure each move is (certain, likely, possible, or just convention) and counts
  them at the top.
* New option "Mods for older game versions load first" (in the preview and Settings > Sorting), so
  newer mods win the files they share. Off by default.
* Your rules at the top of a mod's details: Placement (First, Early, Late, Last in the whole list)
  plus "loads after / before" another mod. Auto-sort keeps First, Last and before / after, and
  follows Early / Late.
* The details panel has Turn off, Remove, Open folder and Delete.
* Clear rules: the broom next to Auto-sort clears the selected mods' rules (also in the right-click
  menu); Clear all rules, with the playset buttons, removes every rule of the playset after asking.
* The enabled list's column headings (Role, Shared files, Issues) resize the way you drag them.

### Library
* A playset menu on the search row shows one playset's mods (yours, with the one Play starts marked,
  or the official Paradox launcher's), and Sort > Enabled first lists the mods turned on first.
* Role recognition rewritten: clues are weighed together (what the files change, what they prove, the
  title, the Workshop description and the author's categories, which count less the more of them a
  mod ticks). "Total conversion" needs proof in the files, so mods like Congenital Beauty, which tick
  it themselves, are no longer called one (or reported as two clashing total conversions). Each mod's
  details say why it got its role, and you can set a role yourself (Automatic goes back).

### Browse and Catch
* Searches show the best matches first (title, then author, then description), and a refresh button.
* Every screenshot of a mod (only the first one showed before), and a picture viewer inside the app
  (click the big picture or a screenshot; arrow keys step through them).
* Mods that need other Workshop mods: you're asked whether to catch those too (missing ones, and ones
  you have in an older version). Settings > General turns the question off.
* The catch list is kept between sessions and shown in full in the Catch tab: download or remove each
  mod, Download all, Clear all. A mod leaves it only when it's installed or you remove it.
* Downloads that didn't work can be retried one by one or all at once.
* Pasted Workshop links (mods or collections) go on the catch list instead of downloading at once; a
  collection is opened up into its mods there, with their names. Start downloads the catch list.
* Library's "Update all" is now **Catch All**: every mod with an update goes on the catch list.
* A caught mod that's installed but has a newer version is updated (the old copy replaced once the
  new one is in) instead of being skipped as already there.

### Crashes (new tab)
* After a crash, the tab says what the game was doing (loading, setting up a new game, playing...) and
  what failed, in plain words, and names the mods most likely to blame: Likely, Possible or Unlikely,
  each with its evidence.
* The evidence comes from the session's error log: every error is traced to the mod whose file it
  points at (the copy the game loaded) and weighed by kind. Files that don't load and broken events
  count most; things a mod uses that this game version doesn't have come next, with renames explained
  from the game's own tables ("scholar" is "erudite" in 1.20). When a mod's copy of a game file leaves
  out something others use, the blame goes to it. The last errors before the crash count more; the
  playset's conflicts, missing required mods and mods for older versions add to it.
* Find the culprit: a copy of your playset ("Crash test") with about half of the suspects off (the
  likeliest first, with the mods that need them); you play and answer, and a few rounds later one mod
  is left. Your playset is never changed unless you turn the culprit off.
* Save crash report: Markdown with everything found and a prompt for an AI chat.
* Last session's errors: the same reading for a game that didn't crash.
* A bar at start and a counter on the tab when there's a crash you haven't looked at; suspects are
  marked in Library, Playsets and Conflicts with a link to the crash; a suspect's conflicts lead to
  Look for a compatch and Save compatch report.
* Open or delete a crash's folder (logs, memory dump and a copy of the save from that moment).
* Crash history: every crash and every game that ended well is remembered with its mods (read from
  the game's log). Mods that were in a game that worked and haven't changed since are cleared; mods
  that never were, that changed after the last good game or just before the crash, or that were in
  every crash at the same stage stand out. Mods you've uninstalled since stay suspects by name.
  Culprit hunt answers are remembered too. Kept in `crash_history.json` next to the app.
* Stronger evidence from the logs: the game's own failed checks ("assertion failed", traced to the
  interface file just before), broken definitions (traits, modifiers, buildings) and interface files
  that don't work; the stage of the crash (start-up, setting up the world, the interface, playing)
  points at the folders the game was using then.

### Everywhere
* Rescan and Check updates moved to the top bar, so they work from every tab.
* Right-click menus in every list: Browse, Catch, Library, Playsets, Conflicts.
* Column dividers move the edge you drag (they used to move the other edge), and the widths you set
  are remembered.
* Cached pictures, screenshots and Workshop pages: above a limit you choose (Settings > Storage,
  100 MB to 10 GB, 250 MB by default) the app offers to clear them at start.
* Settings redesigned: General, Games, Sorting, Download sites, Accounts, Storage, Appearance, About.
* Every search box has an x at its end to clear it at once.
* Help: the topic list scrolls when the window is small.
* New Colorful palette (Settings > Appearance): warm parchment and royal tones, every tab in its own
  colour, and a heraldic ribbon under the top bar. Works in light and dark; applies after a restart,
  which the app offers.
* Help rewritten for 2.0, with new topics (What's new, Crashes) and a "What's new" window.
* A new app icon: Adromedary's crest, on the .exe, the taskbar, every window and inside the app.
* The loading screen sits exactly in the middle of the screen (at any display scale) on a rounded,
  paper-like sheet.

### Fixes
* The conflict check's results are re-done once after updating (the saved check from 1.x can't be
  reused).
* Version strings like `1.20*` (no dot before the star) are read correctly.
* Restarting the app from itself (after changing the palette) no longer crashes the new copy of the
  .exe with "The .json theme file for CustomTkinter could not be found".

## 1.0.1

* Fixed: in Browse's panel view the last row of cards couldn't be scrolled to.
* Fixed: the end of long Help topics could be cut off the same way.

## 1.0

First public release, as **Adromedary's Paradoxical Launcher** (formerly Paradox Mod Catcher).

* **Browse**: the game's Steam Workshop inside the app, with list and panel views, categories,
  game-version fit, required mods, screenshots, live download status per mod and a catch list.
* **Catch**: a chain of seven download sites, parallel downloads, pause / resume across restarts,
  mods caught during a run start right after it, finished links leave the links box.
* **Library**: role badges, pictures, shared files, version notes, Workshop updates, bulk actions.
* **Playsets**: load order editing with undo / redo, rules, Auto-sort with a reasoned preview,
  import / export to the Paradox launcher.
* **Conflicts**: every problem in the active playset by severity, explained, with a compatch search.
* **Play**: starts the game with the playset directly.
* First start asks which game you play and whether you own it on Steam (Steam is skipped otherwise).
* Resizable panels everywhere (remembered), lists that hide minor columns on narrow windows, a header
  that folds to fit, drawn icons, light / dark / system themes.
* Fixed: on a first run, a mod could be saved to the downloads folder instead of being installed
  when Steam's store didn't answer the game-name lookup; mods are now matched by Steam app ID.
* Fixed: freshly installed mods weren't always shown as installed in Browse.
* Unexpected errors are logged to `.work\errors.log` and no longer stop the app's event loop.
* A loading screen prepares everything once at start; the mod analysis is cached on disk, so later
  starts take a couple of seconds.
* Faster everywhere: detail panels update in place instead of being rebuilt, panel-view cards are
  single pictures drawn in the background, hidden tabs draw only when opened.
* Correct at Windows display scales above 100 % (tested at 125 and 150 %): category chips, detail pictures and text no
  longer overflow, and a customtkinter scrollbar redraw loop at fractional scales is guarded against.
* Panels keep the normal mouse cursor (the dividers' resize cursor no longer sticks).
* Tab counters drawn inside the tabs; tinted pills, banners and summary tiles; striped lists; hover
  tips on icon buttons; square picture cards in Browse.
