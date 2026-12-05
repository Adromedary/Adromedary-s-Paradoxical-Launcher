"""The Help window's text, written for someone opening the app for the first time.

Each topic is (title, [blocks]); a block is ("p", text), ("h", heading), ("steps", [..]),
("bullets", [..]), ("tip", text) or ("roles", None).
"""
from app.analysis import roles as R

TOPICS = [
    ("Start here", [
        ("p", "Adromedary's Paradoxical Launcher finds mods for Paradox games (Crusader Kings III, Europa "
              "Universalis IV and V, Stellaris, Hearts of Iron IV, Victoria 3, Imperator) and for Project Zomboid "
              "(see Project Zomboid), downloads them, puts "
              "them where the game expects them, checks which ones clash, sorts them into a good load order and "
              "starts the game with them. You don't need the Paradox launcher, and you don't need to own the game "
              "on Steam to download mods: other sites are used when Steam can't help."),
        ("h", "Your first time, step by step"),
        ("steps", [
            "The first time the app opens it asks two things: which game you play, and whether you own it on "
            "Steam. Steam only gives Workshop mods to owners; if you don't own the game there, Steam is skipped "
            "and the other sites are used.",
            "Open Browse and look for mods: search, sort by what's popular, filter by category, switch between a "
            "list and big picture panels. Or paste Steam Workshop links into Catch if you already have them: they go "
            "on the catch list, and Start downloads it.",
            "Press Catch now on a mod (or double-click it). It downloads and installs by itself while you keep "
            "browsing; its row shows the progress and then ✓ Installed.",
            "Open Playsets. Your mods are listed in the order the game loads them. Tick the ones you want, then "
            "press Auto-sort to put them in a good order.",
            "Look at Conflicts. It tells you, in plain words, if some of your mods don't get along, what "
            "you'll notice in game and what solves it.",
            "Press Play at the top. The game starts with exactly those mods.",
        ]),
        ("tip", "Mods are installed into Documents\\Paradox Interactive\\<game>\\mod, the same place the "
                "official launcher uses. The game's own files are never changed."),
        ("tip", "On Linux the game's folder is ~/.local/share/Paradox Interactive/<game> for the native games, or "
                "the Documents folder inside the game's Proton prefix for a Windows copy run through Steam Play. "
                "The app looks in all of them; paths in this help use the Windows spelling."),
        ("tip", "Every list has a detail panel on its right. Drag the gap between them to make either one wider; "
                "the app remembers it. In Playsets, the gap above \"Not in this playset\" can be dragged too."),
        ("tip", "When the app starts, a short loading screen lists your mods, loads your playset's saved check (if "
                "it has one) and draws every list, so everything is ready when the window opens."),
        ("tip", "Rest the pointer on a button without text (arrows, undo, the moon, ?) to see what it does, "
                "and right-click almost anything in a list for what you can do with it."),
    ]),
    ("What's new in 3.0", [
        ("p", "Also in 3.0: any game with a Steam Workshop can be added (game menu > Add a game; see Other games), "
              "with Browse, Catch, Library and a basic conflict check. Downloads on long lists keep going when a "
              "site's human check isn't ticked, SteamCMD no longer hangs after a failed download, and the "
              "Zomboid analysis was checked against a real collection of 330 mods (patches, hooks, roles)."),
        ("p", "3.0 adds a second kind of game: Project Zomboid (Build 42 first). Browse, Catch, Library, Playsets, "
              "Conflicts and Crashes all work for it, following the game's own rules for reading mods (see Project "
              "Zomboid). Notifications are pop-ups now: they appear in the bottom-left corner over the window, so "
              "the page never moves; short ones fade by themselves (hover to keep them), the ones that need you "
              "stay until you answer. And one download at a time is the default (Catch has the slider)."),
        ("p", "2.2 is made for Crusader Kings III 1.21 (Florin) and Silk and Silver. It adds a DLC tab to turn DLC "
              "on and off like the official launcher (see DLC), and the conflict check knows 1.21: buildings in "
              "their new subfolders count as one set, the new folders (trade goods, roads, districts...) are named "
              "as such, and mods that still ship game files where 1.20 kept them are flagged (\"Game files moved "
              "since the mod was made\")."),
        ("p", "2.1 rebuilt the conflict check: the app learns from the game's own files how mods and the game "
              "fit together, so it tells real problems from harmless overlaps, grades them by how much is lost, "
              "and writes more precise compatch reports. Checks are per playset now, many times faster (each mod "
              "is read once), saved, and run when you want them (see Conflicts). The game's folder is also "
              "found from its own logs."),
        ("p", "2.0.1 added Linux (the native games, Steam Play / Proton copies, Flatpak and Snap Steam; build with "
              "build_linux.sh) and fixed an error in the details panel of Playsets and Library."),
        ("p", "2.0 is the biggest update so far. The short version (Settings > About > What's new shows it with "
              "more detail):"),
        ("bullets", [
            "Conflicts explain what you'll notice in game, what solves it and how sure the app is; compatches "
            "you have are recognised, others can be searched for on the Workshop, and a compatch report (with "
            "a ready prompt for an AI chat) helps you make one.",
            "Auto-sort says how sure it is of each move, places compatches after both mods they patch, and can "
            "load mods for older game versions first.",
            "Playsets have rules (First, Early, Late, Last, before / after a mod) and quick buttons; Library "
            "filters by playset and shows why each mod got its role (which you can change).",
            "Browse ranks searches by best match, shows every screenshot in an in-app viewer and asks about "
            "the mods a mod needs. Catch keeps your catch list and retries failed downloads.",
            "Rescan and Check updates moved to the top bar; right-click menus everywhere; list columns resize "
            "the right way and are remembered.",
            "A Crashes tab: after a crash it names the mods most likely to blame, with the evidence, and finds the "
            "culprit step by step when the logs can't tell. Also a Storage limit for cached files, redesigned "
            "Settings and a new Colorful palette.",
        ]),
    ]),
    ("The top bar", [
        ("bullets", [
            "Game: which game you're working on. Every Paradox game found on this PC is listed; \"Other mod "
            "folder...\" lets you pick any folder.",
            "Version: the version of the game you play. It's read from the game when its install folder is "
            "known. Mods made for another version get a quiet ○ note (they usually still work).",
            "Playset: the list of mods Play starts the game with.",
            "Play: starts the game with that playset. The small arrow next to it: continue your last save, debug "
            "mode, only set the mod list without starting, open the game or mod folder, or the game's error log.",
            "Rescan reads the mod folder again; Updates asks Steam which of your mods changed; Check (yellow) "
            "checks the playset for conflicts, missing requirements and load-order problems, then opens the "
            "Conflicts tab. They work from every tab and grey out while busy; on a narrow window they keep only "
            "their icons.",
            "The moon / sun button switches dark and light (Classic and Colorful; Neon is always dark), ? opens "
            "this help on the page "
            "for the tab you're on, Settings holds the rest.",
            "The tabs: Browse (find mods), Catch (download), Library (what you have), Playsets (what you play "
            "with, in which order), Conflicts (what clashes) and Crashes (why the game crashed). A small number on a tab "
            "counts what needs you: downloads going on, updates waiting, serious conflicts.",
            "Right of the tabs: how far the downloads are. At the bottom of the window: how many mods you have, "
            "your playset's state, and what the app is busy with.",
            "On a narrow window the labels and long names fold away; nothing else changes.",
        ]),
    ]),
    ("Browse: find mods", [
        ("p", "Browse shows your game's Steam Workshop right inside the app, with what you already have "
              "marked. It needs an internet connection but no Steam account."),
        ("h", "Finding things"),
        ("bullets", [
            "Search: type a name, an author or words from the description and press Enter. Best matches come "
            "first: a mod whose title matches beats one that only mentions the words in its description.",
            "The round-arrow button next to Search loads the page again from Steam.",
            "Sort: trending this week / month / year, most popular of all time, top rated, newest, recently "
            "updated.",
            "Mods / Collections: collections are ready-made packs of many mods; catching one catches all of "
            "its mods. Click a collection: its side panel ends with its own list of mods (✓ installed, • on the "
            "catch list), each with Catch and Add to list, plus Catch all and Add all to the catch list.",
            "Game version: show everything, only mods marked for your version, or a specific version.",
            "Categories: click one to show only mods that have it (✓), click again to hide mods that have "
            "it (✗), a third time to turn it off. Clear filters resets everything.",
            "Hide mods I have: leaves out what's already installed.",
            "List / Panels (top right): a compact list, or square picture cards in a grid with the version and "
            "what you have of each mod on the card. Both work the same way.",
            "Previous / Next move through the pages (30 mods per page).",
        ]),
        ("h", "Reading it"),
        ("bullets", [
            "Game: ✓ 1.20 = the author marked it for your version; ○ 1.19 = marked for another one; "
            "empty = no version given.",
            "You: ✓ Installed, ↻ Update (a newer version is out than the one you have), ↓ 45% or "
            "↓ Queued (downloading now), ↓ Up next (starts after the current downloads), + In list (in "
            "your catch list), ✗ Not found (no site had it).",
            "Rating shows stars once enough people voted; \"few votes\" until then.",
        ]),
        ("h", "Getting mods"),
        ("bullets", [
            "Double-click a mod, or press Catch now in its details, to download it right away. You stay in "
            "Browse; the Catch tab shows the details.",
            "Catching while other downloads are running puts the mod \"up next\": it starts on its own when they "
            "finish.",
            "To collect several first: select them (Ctrl/Shift-click, in both views) and Add to list. The catch "
            "list (bottom right here, and in full in the Catch tab) is kept until each mod is installed or you "
            "remove it; Download all fetches them.",
            "When a mod needs other Workshop mods you don't have (or have in an older version), you're asked "
            "whether to catch them too. Settings > General turns the question off.",
            "The details show the mod's pictures, its description and the other mods it needs, each marked "
            "✓ if you have it. Click the big picture or a screenshot to see it full size inside the app "
            "(arrow keys or the round buttons step through them).",
            "Right-click a mod for everything you can do with it.",
            "Steam page opens the mod in your web browser; In Library jumps to your copy of it.",
            "In the details, click one of the mod's categories to show only mods of that category.",
        ]),
    ]),
    ("Catch: download", [
        ("p", "Catch downloads mods and installs them. Mods caught in Browse run here. Paste Steam Workshop links "
              "or IDs (mods or collections) into the box and they go on the catch list, nothing downloads yet; "
              "typed links go there with Add to list. Start (or Download all) downloads the catch list."),
        ("bullets", [
            "A pasted collection becomes one entry on the catch list (\"Name · 34 mods\"). Click it to open it, "
            "then ✕ the mods you don't want from it; ↓ on the collection downloads the mods left in it, ✕ on it "
            "removes the whole collection.",
            "Before downloading, the app looks up the mods each mod needs (several Workshop pages at a time, "
            "\"Checking 12/90\" on the list). It never takes more than about a minute: whatever wasn't looked "
            "up by then downloads anyway.",
            "The chain: each mod is tried on Steam first, then SkyMods, mod.io, Thunderstore, ModDB, GitHub "
            "and steamworkshop.download, until one has it. Steam is left out for games you don't own there. "
            "Settings > Download sites switches sites off or reorders them.",
            "N at a time: how many mods download at once (1 to 5; 1 by default, the gentlest on download sites).",
            "Pause keeps what's downloaded so far; Resume continues each file where it stopped, even after "
            "closing the app. Cancel stops and throws partial downloads away.",
            "The queue shows each mod: Queued, Working (with %), Done, Have it (already installed, also when "
            "Steam installed it for you), Not found (no site had it; not_found.txt says why), Paused, Interrupted "
            "(the connection kept dropping; Resume picks it up).",
            "A mod you catch that's already installed but has a newer version is updated (the old copy goes once "
            "the new one is in), not skipped as \"already there\".",
            "Downloads that didn't work show ↻ Retry: click it, or Retry failed above the queue for all of them.",
            "The catch list (right): the mods you added in Browse, from links, or with Catch All in Library. ↓ "
            "downloads one, ✕ removes it; Download all and Clear all work on the whole list. A mod stays listed "
            "until it's installed, and the list (with its collections) is kept when you close the app.",
            "Show log tells you step by step what happened. Mod folder opens it.",
            "Freshly downloaded mods are added to your active playset automatically (Settings > General).",
        ]),
        ("h", "\"Verify you are human\" (SkyMods)"),
        ("p", "SkyMods' file host shows a Cloudflare check on downloads. With the check window on (Settings > "
              "General), the page opens in a small hidden browser window that loads no ads, pop-ups or trackers. "
              "Most checks pass by themselves and you see nothing; when one hangs, the page is opened once more "
              "first. If it still wants a click, the window appears and a notification tells you. Tick the box "
              "yourself (the app never does it for you) and it carries on."),
        ("bullets", [
            "Not there to tick it? After 5 minutes that mod moves on (the other sites still try it) and SkyMods "
            "rests a little before its next check: 45 seconds, then longer each time it isn't ticked. A passed "
            "check starts the count again. Long lists keep going on their own this way.",
            "Mods whose check wasn't ticked get one more SkyMods try at the end of the run; only after several "
            "misses in a row is SkyMods left for the rest of the run (Retry failed tries them again).",
            "Closing the check window only hides it; the window is renewed every 25 downloads to stay light.",
        ]),
    ]),
    ("Library: your mods", [
        ("p", "Every mod in the mod folder, with its picture and a role badge saying what kind of mod it is."),
        ("bullets", [
            "Notes column: ⚠ shares files with another mod, ○ made for another game version, "
            "↻ a newer version is on the Workshop, ✗ its folder is missing. Playset column: ✓ on "
            "in the playset shown, \"off\" listed but turned off.",
            "List or Panels (the two buttons at the end of the search row): a list with every detail in "
            "columns, or big picture cards like Browse's, each with its game version, On / Off / Update / "
            "Conflict and its role and size. Click, Ctrl- and Shift-click select; double-click opens its folder; "
            "right-click has the same menu as the list.",
            "Search, the All / Conflicts / Updates / Version filters, the role filter and Sort narrow the list. "
            "Click a column heading to sort by it. Sort > Enabled first lists the mods turned on in the playset "
            "first (A to Z), then the ones turned off, then the rest.",
            "The playset menu (end of the search row) shows only one playset's mods: All mods, any of your "
            "playsets (▶ and a green dot: the one Play starts) or the official Paradox launcher's playsets, "
            "read from it as they are.",
            "Click a mod for its details: what it is and why (the strongest clues), whether it's "
            "achievement-friendly, possible conflicts with other installed mods, and the exact files it shares "
            "(selectable, Copy paths). \"Change the role...\" (or right-click > Role) sets its role yourself; "
            "Automatic goes back to the app's own reading.",
            "Its buttons: Update (when there is one), Add to playset or In playset, Steam page, Open folder, "
            "Ignore conflicts (leaves it out of the shared-file warnings) and Delete (asks first).",
            "Updates (the button at the top, next to Play, on every tab) asks Steam which mods "
            "changed. Update downloads a mod's new version right away; Catch All puts every mod with an update "
            "on the catch list, to download from the Catch tab. The old copy is deleted only after the "
            "new one is installed. Rescan (the button next to it) reads the mod folder again.",
            "Right-click a mod for everything you can do with it; drag a column heading's edge to resize it "
            "(remembered).",
            "Ctrl/Shift-click several mods for bulk Update, Delete, Ignore, or adding to / removing from the "
            "active playset.",
        ]),
    ]),
    ("Playsets: what you play with", [
        ("p", "A playset is a list of mods, each turned on or off, in the order the game loads them. You can "
              "keep several (\"Vanilla+\", \"Big overhaul run\"...) and switch with the Playset menu at the top "
              "or the list on the left."),
        ("h", "Load order in one minute"),
        ("p", "The game reads mods from the top of the list to the bottom. When two mods contain the same file, "
              "the one LOWER in the list wins and the other's version of that file is ignored. Mods that "
              "share no files can be in any order. That's all load order is about."),
        ("h", "Using it"),
        ("bullets", [
            "Click the box in the On column to turn a mod on or off (or select it and press Space).",
            "Drag rows to reorder (several at once with Ctrl/Shift), or use the arrow buttons: to the top, up, "
            "down, to the bottom; or Alt+Up/Down. The undo / redo buttons take back any change.",
            "Shared files: how many shared files a mod wins, loses or has merged (its file already includes "
            "the other mod's changes). Issues: its conflicts in this playset.",
            "Click a mod: buttons to turn it off, remove it from the playset, open its folder or delete it; "
            "then your rules for it, its role, its conflicts, why it sits where it does, which files it wins or "
            "loses, and which other mods it uses or is used by.",
            "Your rules (top of the details, or right-click > Placement): Placement puts a mod First, Early, "
            "Late or Last in the whole list; \"+ Loads after...\" / \"+ Loads before...\" ties it to one other "
            "mod. Auto-sort always keeps First, Last and the before / after rules, and follows Early / Late "
            "unless something much stronger says otherwise.",
            "The broom next to Auto-sort clears the rules of the selected mod(s) (right-click > Clear its rules "
            "too); Clear all rules (with the playset buttons on the left) removes every rule of the playset, "
            "after asking. Undo brings rules back.",
            "Right-click a mod, a playset or a mod below the list for everything you can do with it.",
            "Search this playset (the box after the buttons, or Ctrl+F) shows only the mods whose name has what "
            "you type; dragging waits until the search is cleared, the buttons still work.",
            "Not in this playset (below the list): installed mods that aren't in it, with their role, the game "
            "version they're made for, when they were added, where they came from (Steam, SkyMods, Workshop, "
            "local) and how many files they share with mods that are on. Click one for its details (what it "
            "needs, which mods it shares files with) and Add. Double-click one, or select some and press Add to "
            "playset; Filter finds one quickly; Add all takes them all. Drag the gap above it to give it more or "
            "less room.",
            "New / Copy / Rename / Delete manage playsets. The first one is made from what the game currently "
            "loads.",
            "Import brings in a playset from the Paradox launcher (or what the game loads now); Export writes "
            "one back to the launcher (optional; close the launcher first, a backup is made).",
            "Compatibility (left) counts this playset's conflicts; click through to the Conflicts tab.",
        ]),
    ]),
    ("Auto-sort", [
        ("p", "Auto-sort works out the best order for the mods that are on, and shows you a preview before "
              "changing anything. Apply accepts it; undo puts the old order back."),
        ("p", "What it looks at, strongest first:"),
        ("bullets", [
            "your own rules, and mods that declare they need another mod;",
            "compatches, add-ons and translations named after another mod (they go after it), and compatches "
            "the Conflicts tab recognised (they go after both mods they patch);",
            "what the mods' Workshop pages say (\"load after X\", \"at the very bottom\", \"below total "
            "conversions\"), short names like \"Unop\" included;",
            "shared files where one mod's copy already contains the other's changes (it must load after);",
            "mods that use things only another mod defines (an add-on goes after its base);",
            "real clashes on shared files: the mod that would lose more of its work wins. Windows and map "
            "files count more than texts and pictures, and losing definitions a mod uses elsewhere counts a lot;",
            "if you tick it: mods made for an older game version first, so the newer ones win the files they "
            "share;",
            "fix packs (like the Unofficial Patch) and total conversions near the top, interface mods near the "
            "bottom (so other mods' copies of the game's windows don't replace theirs).",
        ]),
        ("p", "Mods that share nothing keep your order, since it makes no difference in game. The preview "
              "lists every mod that moves, how far, why (\"Because of\") and how sure it is:"),
        ("bullets", [
            "Certain: your own rules and dependencies a mod declares.",
            "Likely: evidence in the files (a merged file, a real clash, a recognised compatch) or on the "
            "Workshop page.",
            "Possible: weaker evidence, like a small clash or the older-versions-first setting.",
            "Convention: only the role's usual place; it makes no difference in game.",
        ]),
        ("tip", "\"Mods for older game versions load first\" is a tick in the preview (and in Settings > "
                "Checks & sorting). It's off by default: a mod made for an older version isn't always worse."),
    ]),
    ("Conflicts", [
        ("p", "Everything that can go wrong between the mods that are on in your active playset, from serious "
              "to harmless. The list says what each conflict is and what solves it; click one for what you'll "
              "notice in game, what to do, why, and the mods involved (with Show in playset, Turn off, and Remove, "
              "which takes it out of the playset)."),
        ("h", "When the playset is checked"),
        ("p", "A check reads the mods of your active playset and works out every conflict between them. It runs "
              "when you press Check now (here or in Playsets), before Auto-sort, and when you press Play while "
              "the playset changed since its last check (you're asked: Check, then play, or Play without "
              "checking). In Settings > Checks & sorting you can have it check at every start instead. While a "
              "check runs, a progress screen covers the app; Cancel stops it."),
        ("bullets", [
            "Each mod is read once: what it defines and uses is kept, and later checks only read mods that are "
            "new or updated. The first check of a big playset takes a while; the next ones are much faster.",
            "Every check is saved with its playset (the last 100 by default, Settings > Checks & sorting). Go "
            "back to a combination you've checked before, say after testing a mod, and its check loads at once.",
            "The load order isn't part of it: which mod wins each file, Auto-sort and the playset's problems are "
            "worked out from the check instantly, so sorting never needs a new check.",
            "When the playset changed since the check you see, Conflicts says so and keeps showing the last "
            "check until you check again.",
        ]),
        ("h", "What the severities mean"),
        ("bullets", [
            "⊘ Critical: a mod's page says, in so many words, that it doesn't work with the other one; two "
            "total conversions or map mods; the same mod twice; or a mod missing one it really needs. Fix "
            "these first.",
            "⚠ High: a big part of a mod is lost. Both change the same game files or windows a lot, duplicate "
            "event IDs, on-action effects overwritten, one mod's copy of a game file leaving out things "
            "another uses.",
            "◆ Medium: both change the same objects of the game (traits, interactions, schemes...), the same "
            "game settings (defines) or interface pieces; a pack that already contains another mod you have; "
            "an unchanged copy of a game object undoing another mod's change; a mod using things that exist "
            "nowhere (usually made for an older game version). The file names decide which version is used, "
            "not the load order, so only a compatibility patch (\"compatch\") can keep both.",
            "• Low: small or cosmetic overlaps, different wording of the same texts, one author's shared code "
            "in two versions, older game versions.",
            "✓ Info (\"Harmless ones\"): identical files, compatibility hooks and placeholders, extras a mod "
            "adds only when another mod is there, a compatch doing its job, and a submod adjusting its base "
            "mod on purpose. Nothing to do.",
        ]),
        ("p", "How it decides: the first time, the app reads the game's own files once and learns which "
              "script words refer to which kind of thing (add_trait to traits, trigger_event to events...), "
              "which folders merge object by object and which replace whole files. Then, for each mod, it "
              "knows what it adds, what it changes of the game, what it really uses from other mods and what "
              "it only checks for. Using a mod's things means it needs it; only checking for them (has_trait, "
              "a compatibility file) means optional extras, not a requirement. Packs that already contain "
              "another mod, submods overriding their base mod and one author's shared code are recognised, so "
              "they aren't reported as clashes. A mod's page only counts as \"incompatible\" when it names the "
              "other mod and says so; requests to report problems don't count."),
        ("p", "Each conflict carries three labels: how serious it is, what solves it (Load order decides, "
              "Needs a compatch, Turn one off, Patched...) and how sure the app is (Certain, Likely, Possible)."),
        ("bullets", [
            "Compatches you already have are recognised (they need both mods, build on both, or are named "
            "for both). Their conflicts drop to Info, and Auto-sort loads the compatch after both mods. If "
            "the compatch is installed but off, the conflict offers to turn it on.",
            "Look for a compatch searches the Workshop for a patch made for the two mods and says how sure it "
            "is (it needs both mods: certain) and whether it may be outdated.",
            "Save compatch report writes a Markdown file with everything needed to make one: the two mods and "
            "how they relate, the game's rules for combining that kind of file (with the game's own notes), "
            "each problem, and every object they fight over: the game's version, each mod's, and what each mod "
            "changed (as a diff), all complete so a patch can be written from the report alone (only a report "
            "that would be too long for an AI chat shortens its biggest pieces, saying where the rest is). It then gives a step-by-step patch plan with the exact file names that will "
            "win, and ends with a strict prompt: paste it into an AI chat (Claude, ChatGPT...) together with "
            "the report, or send the report to a modder.",
            "Hide this conflict takes a conflict you've accepted out of the list and the counts. The Hidden "
            "switch shows hidden ones again (greyed), where you can unhide them; Settings > Checks & sorting "
            "shows them all again at once.",
            "Right-click a conflict for the same actions.",
        ]),
        ("tip", "Typical fixes: a compatch (yours, from the Workshop, or one you have made from the report); or "
                "turn one mod off; or let Auto-sort pick the less damaging order when the clash is about shared "
                "files."),
    ]),
    ("Crashes", [
        ("p", "When the game crashes it leaves a report (in Documents\\Paradox Interactive\\<game>\\crashes). "
              "The app finds it, shows a bar when you next open it, counts it on the tab, and works out which mods "
              "are most likely to blame."),
        ("h", "How it decides"),
        ("p", "The game's crash report can't name a mod (its stack trace has no names), so the evidence is the "
              "session's error log. Each error is traced to the mod whose file it points at (the copy the game "
              "really loaded) and weighed by kind:"),
        ("bullets", [
            "Files that don't load (typos, missing braces, an outdated format) and broken events count the most.",
            "Things a mod uses that the game doesn't have: removed or renamed traits, events, buildings, "
            "modifiers. The game's own rename tables explain renames (\"scholar\" became \"erudite\" in 1.20).",
            "When a mod's copy of a game file leaves something out that others use, the blame goes to that mod, "
            "not to the mods that hit the gap.",
            "The game's own checks failing (\"assertion failed\"), broken definitions (traits, modifiers, "
            "buildings) and interface files that don't work count strongly.",
            "Errors in the last moments before the crash count more; missing pictures and texts hardly at all.",
            "The playset's conflicts (from the Conflicts tab), missing required mods and mods made for an older "
            "game version add to it.",
        ]),
        ("h", "Every crash and every game that worked"),
        ("p", "The app remembers every crash and every game that ended well, with the mods each had (the game's "
              "own log lists them). That's often the strongest evidence:"),
        ("bullets", [
            "A mod that was in a game that worked, and hasn't changed since, is cleared (Unlikely).",
            "A mod that has never been in a game that worked stands out, more so when few mods are like that.",
            "So does a mod installed or updated after your last game that worked, or in the days before the crash.",
            "A mod in every crash at the same stage (while setting up the world, drawing the interface, playing) "
            "counts more. For start-up crashes, mods the game got past start-up with (in a crash later on) "
            "count less.",
            "Mods you've since uninstalled are still suspects, by name (\"not installed now\").",
            "Your answers in Find the culprit are remembered as crashes or games that worked.",
        ]),
        ("tip", "Play once without crashing (and quit from the game's menu) after changing mods: that game is what "
                "clears the mods that are fine."),
        ("p", "Each suspect is Likely, Possible or Unlikely, compared with the strongest one. Its details show "
              "why, what to try, the things it uses that don't exist, its conflicts (with Look for a compatch and "
              "Save compatch report), and samples of its errors. Turn it off, show it in the playset or Library, "
              "or copy its errors. \"Every mod\" lists the whole load order of that game."),
        ("h", "Find the culprit"),
        ("p", "When the logs can't tell, Find the culprit narrows it down by halves: it makes a copy of your "
              "playset called \"Crash test\" (yours isn't changed), turns about half of the suspects off there "
              "(the likeliest first, with the mods that need them), and you start the game with Play and answer "
              "\"It crashed\" or \"It didn't crash\". A few rounds later one mod is left; turn it off in your "
              "playset or go back to it as it was. With 80 mods it takes about 7 rounds."),
        ("bullets", [
            "Save crash report writes a Markdown file with everything found, ending with a prompt for an AI chat "
            "(or share it with the mod authors).",
            "Last session's errors (in the menu at the top) reads the last game you played the same way, even "
            "when it didn't crash.",
            "The folder and bin buttons open or delete a crash's folder (logs, a memory dump and a copy of your "
            "save from that moment; your real saves aren't touched).",
            "Mods that are suspects are marked in Library, Playsets and the Conflicts tab, with a link back here.",
        ]),
        ("tip", "If the crash happened inside a graphics driver (the summary says so), update or reinstall the "
                "driver before blaming mods."),
    ]),
    ("Project Zomboid", [
        ("p", "Pick Project Zomboid at the top (the app finds your Zomboid folder: C:\\Users\\<you>\\Zomboid). "
              "Everything follows how the game itself reads mods (Build 42):"),
        ("bullets", [
            "Mods are listed from Zomboid\\mods, from Steam's Workshop downloads and from your own Workshop "
            "upload folder (Zomboid\\Workshop), in the game's order. When the same mod ID is in two places the "
            "game uses the first one found; the other copy is flagged (\"Same mod ID twice\").",
            "A Workshop item can hold several mods (a full and a lite version, add-ons...): each one is its own row, "
            "keyed by its mod ID, and Library groups them by Workshop item. Downloads install each into "
            "Zomboid\\mods.",
            "Build 42 mods keep their files in common\\ and version folders (42, 42.12...). The game uses the "
            "highest version folder that isn't newer than your game; mods without one (Build 41 mods) aren't loaded "
            "at all, and the app says so.",
            "A mod whose required mods are missing isn't loaded either; required mods that are only turned off are "
            "loaded anyway, before the mod.",
            "Play writes your playset into Zomboid\\mods\\default.txt (main menu and new games), with the map order "
            "(map mods before the game's own map). A save keeps its own mod list: tick \"Also put the playset on my "
            "last save\" in Play's menu to write it there too (the app warns before removing mods from a running "
            "save). Every file is backed up first (.work\\backups).",
            "Playsets > Import reads the game's own lists: the main menu's, your mod manager presets, every save's "
            "and your servers' (Server\\*.ini). Library can show any of them.",
            "There's no DLC tab for this game.",
        ]),
        ("h", "What Conflicts checks"),
        ("bullets", [
            "Two mods shipping the same file: the game uses the copy of the mod loaded later, whole.",
            "Two mods replacing the same game function (Lua) without calling the old one: only the last one loaded "
            "works. A mod that keeps the old function and calls it (a hook) is fine, if the one that replaces it "
            "loads first; Auto-sort does that.",
            "The same item or recipe defined by two mods: the definition in the file whose name sorts last wins, "
            "whatever the load order (vehicles merge).",
            "Copies of the game's own files (and ones that look older than the current game's), the same tile "
            "number in two mods, maps on the same cells, missing texture packs, clothing IDs used twice, the same "
            "sandbox option, a mod emptying loot lists another adds to, translations of the same key.",
            "Mods that say they're incompatible, two versions of one Workshop item, mods needing mods you don't "
            "have, mods for another game version.",
        ]),
        ("bullets", [
            "Mods that replace another mod's files on purpose (a patch or add-on: it requires that mod, its files "
            "are named after it, or it patches many mods the same way, like Specific Loot for the KI5 cars) are "
            "shown as patches, not clashes, and Auto-sort puts them after the mod they change.",
            "Two copies of one mod from different Workshop items (a re-upload, a fork) are flagged as such.",
            "Blocks the game adds up instead of replacing (vehicles, xuiskin) aren't conflicts.",
        ]),
        ("h", "Crashes"),
        ("p", "The game keeps a log of every session (Zomboid\\Logs). A session that stops without the game's normal "
              "shutdown line is a crash only when something shows it broke: Java's crash report (hs_err_pid*.log next "
              "to the game) from that session, or an exception or fatal error at the end of the log. Closing the game "
              "with Alt+F4 or Task Manager while it loads also skips the shutdown line, but leaves no such signs: "
              "those sessions count as closed, not crashed. Lua errors name the mod they come from (\"| MOD: "
              "name\"), so the suspects are usually clear; sessions that ended well clear the mods they had."),
    ]),
    ("Other games", [
        ("p", "Any game with a Steam Workshop can be added: open the game menu at the top and choose Add a game. "
              "Pick it from the list (or type its Steam app ID and Look up: the number in its Steam store or Workshop "
              "address) and choose the folder the game reads its mods from."),
        ("bullets", [
            "Browse shows its Workshop; Catch downloads its mods from Steam (if you own it there), SkyMods and the "
            "other sites, matched by the app ID, and installs each into its own folder in the mod folder (named "
            "after the mod).",
            "Library lists every folder in the mod folder as one mod. Playsets work as your own lists (the game "
            "itself reads its mod folder: most load every mod there, some want mods turned on in their menu too).",
            "Conflicts runs a basic check that works for any game: two mods with the same file (the same path in "
            "their folders) whose contents differ. Code and data files rate higher than pictures and sounds; "
            "identical copies don't count. A report for two mods shows the differences.",
            "Play starts the game: through Steam when you own it there, else its program (found in the install "
            "folder, or asked for once). Launch options from Settings > Games are added.",
            "Settings > Games lists the games you added; Remove forgets one (its mods stay where they are).",
            "There's no Crashes or DLC tab for these games.",
        ]),
    ]),
    ("Roles and icons", [
        ("p", "Every mod gets a role from clues, weighed together: what its files change (the most: how much it "
              "changes compared with the game, not just which folders it has), what its files prove (a new map, "
              "replaced history, small edits of the game's own files, the mods it needs or builds on), its title, "
              "its Workshop description and the categories its author ticked on the Workshop. Those ticks count "
              "less the more of them there are, and \"Total conversion\" needs proof in the files: a tick alone "
              "never makes one. A mod's details list the clues; you can always set the role yourself. The badge "
              "next to its picture shows it:"),
        ("roles", None),
        ("p", "Project Zomboid mods have their own roles (from their files: Lua, scripts, maps, clothing, tiles, "
              "sounds, what other mods need them for):"),
        ("roles_pz", None),
        ("p", "\"Achievement-friendly\" in a mod's details means it changes nothing the game checksums, so "
              "Ironman and achievements keep working."),
    ]),
    ("DLC", [
        ("p", "Every DLC installed with your game, as a card with its picture, name and kind (Expansion, Core "
              "expansion, Flavour pack, Event pack, Cosmetic pack, Music pack), biggest and newest first. The "
              "switch on each card turns it on or off; Turn all on / Turn all off do the whole list, and the "
              "filter and search narrow it down. The tab's counter shows how many are off."),
        ("bullets", [
            "Off DLC are skipped by the game. The choice goes into dlc_load.json (\"disabled_dlcs\"), the same "
            "switch the official launcher uses, and is written again each time you press Play, in case another "
            "launcher changed it.",
            "The first time, the tab takes over what dlc_load.json already says, so a choice made in the "
            "official launcher carries over.",
            "It shows what's installed with the game; owning a DLC is between you and your store. Double-click a "
            "card (or Store) for its store page.",
            "Turning DLC off is handy to test whether a crash or a broken mod comes from a DLC, or to play a mod "
            "made without one. Mods that use a DLC's content may misbehave without it.",
            "Crusader Kings III, Stellaris, Europa Universalis IV, Hearts of Iron IV and Imperator. Victoria 3 "
            "and Europa Universalis V keep their DLC choice elsewhere: the tab lists their DLC but can't turn "
            "them off yet.",
        ]),
    ]),
    ("Play", [
        ("p", "Play writes your playset's mods, in order, into the file the game reads at start "
              "(dlc_load.json in the game's Documents folder; your old one is backed up to .work\\backups) "
              "and starts the game the same way the Paradox launcher does, with the DLC you turned off in the "
              "DLC tab left out."),
        ("p", "On Linux, a native copy of the game starts directly. A Windows copy run through Steam Play "
              "(Proton) is started by Steam (steam -applaunch), with the mod list already written for it."),
        ("p", "Project Zomboid: Play writes Zomboid\\mods\\default.txt instead (and, if you ask, your last save's "
              "mods.txt) and starts ProjectZomboid64. Debug mode adds -debug."),
        ("bullets", [
            "Before starting, it warns about missing mods and critical conflicts (you can still go ahead).",
            "The game's install folder is found through Steam and GOG. If it isn't, Play asks you once, or "
            "set it in Settings > Games.",
            "A Steam copy of the game needs Steam running. If the game closes right away, a pop-up offers to start "
            "Steam.",
            "If you open the official launcher later and press Play there, it uses its own playset instead. "
            "Nothing breaks; just use one or the other.",
        ]),
    ]),
    ("Settings", [
        ("p", "Settings has a section for each kind of choice, listed on its left. Nothing changes until you "
              "press Save."),
        ("bullets", [
            "General: where other games' mods go, skipping mods you already have, adding new mods to the active "
            "playset, asking about the mods a mod needs, the check window for \"verify you are human\" and "
            "blocking ads in it.",
            "Games: for each game, its install folder (Find looks for it), \"I own it on Steam\" and launch "
            "options: extra arguments Play adds (Paradox: -debug_mode...; Project Zomboid: Java options like "
            "-Xmx8g or -agentlib:zbNative go before \"--\", game options like -nosteam after it, sorted for you).",
            "Switching games at the top restarts the app straight into the new game (after asking), so every tab "
            "starts fresh.",
            "Sorting: whether Auto-sort reads the mods' Workshop pages, \"mods for older game versions load "
            "first\", and showing all hidden conflicts again.",
            "Download sites: switch sites in the chain on or off and reorder them (at least one stays on). The "
            "Steam switch is for the current game: off when you don't own it on Steam.",
            "Accounts: your Steam account name (for games you own there), a mod.io key, a GitHub token. All "
            "optional.",
            "Storage: how much room cached pictures and Workshop pages may take before the app offers to clear "
            "them (100 MB to 10 GB, 250 MB to start with), and Clear now.",
            "Appearance: the palette (Classic; Colorful: warm parchment and royal tones, every tab in its "
            "own colour, a heraldic ribbon under the top bar; Neon: glowing cyan and magenta on near-black, "
            "sharp corners, outlined buttons and a lit tube under the top bar, always dark), light or dark, and "
            "Reset panel sizes. A new palette applies after a restart, which the app offers to do.",
            "About: the version, What's new, the app's folder and the project page on GitHub.",
        ]),
    ]),
    ("Words you'll see", [
        ("bullets", [
            "Workshop ID: the number at the end of a mod's Steam link (?id=2871648329).",
            "Collection: a Workshop list of many mods; catching it catches all of them.",
            "Mod folder: Documents\\Paradox Interactive\\<game>\\mod, where mods live.",
            ".mod file / descriptor: the small file that tells the game a mod exists, its name and version.",
            "Vanilla: the game without mods.",
            "Override: a mod replacing one of the game's files or definitions with its own.",
            "Load order / playset: see Playsets.",
            "Compatch (compatibility patch): a small mod that makes two other mods work together; it loads "
            "after both.",
            "Compatch report: a Markdown file the Conflicts tab writes with everything needed to make a "
            "compatch, ending with a prompt for an AI chat.",
            "Define: one of the game's numeric settings (common/defines). Two mods setting the same one: the "
            "file whose name sorts later wins.",
            "Submod / add-on: a mod built on top of another mod; it needs that mod.",
            "Total conversion: a mod that replaces the game world (map, history, cultures).",
            "Checksum / Ironman: the game's way to tell if a game is modded; checksummed changes turn off "
            "achievements.",
            "SteamCMD: Valve's command-line downloader the app uses for Steam.",
            "Owned on Steam: the game is in your Steam library. Only then does Steam hand out its Workshop files.",
        ]),
    ]),
    ("When something goes wrong", [
        ("h", "A mod says \"Not found\""),
        ("p", "No enabled site had it. not_found.txt (next to the app) lists each site's reason. Steam refuses "
              "mods of games your account doesn't own; SkyMods may need its human check; some mods simply "
              "aren't mirrored anywhere."),
        ("h", "My internet dropped / I closed the app mid-download"),
        ("p", "Press Resume (or Resume on the yellow bar when the app starts). Downloads continue where they "
              "stopped."),
        ("h", "A mod landed in the downloads folder, not the mod folder"),
        ("p", "It's for another game than the one picked at the top. Mods are matched to the game by Steam's own "
              "game number, so this only happens when the mod really is for another game."),
        ("h", "The game doesn't start"),
        ("p", "Check that Steam is running (for a Steam copy), and that Settings > Games points at the game's "
              "install folder. The arrow next to Play > Open the game's error log shows what the game complained "
              "about."),
        ("h", "The game crashes"),
        ("p", "Open the Crashes tab: it names the mods most likely to blame, with the evidence. If no mod stands "
              "out, Find the culprit narrows it down by turning half of the suspects off at a time."),
        ("h", "My mods don't show up in the game"),
        ("p", "Make sure they're ticked On in the playset you start, and start the game with Play here. "
              "The official launcher uses its own playset."),
        ("h", "\"Game folder unknown\" in the analysis"),
        ("p", "Set the game's install folder in Settings > Games. Without it the app can't compare mods with "
              "the game's own files, so conflicts and roles are less precise."),
        ("h", "Browse shows nothing"),
        ("p", "Browse needs internet access to steamcommunity.com. If Steam changes its Workshop page, browsing "
              "may stop working until the app is updated; Catch still works with links."),
        ("h", "A red bar says something went wrong"),
        ("p", "The app caught an unexpected error and carried on. The details are in .work\\errors.log next to "
              "the app; include that file if you report the problem."),
    ]),
    ("Files next to the app", [
        ("bullets", [
            "settings.json: your choices.  profiles.json: your playsets.",
            "installed.json: what was installed from where.  updates.json: the last update check.",
            "not_found.txt: mods no site had, with each site's reason.  catch_list.json: your catch list.",
            "crash_history.json: every crash and every game that worked, with their mods (the Crashes tab uses it).",
            "steamcmd\\: Valve's downloader.  logs\\: the Catch log of each day (14 days kept).",
            ".work\\: downloads in progress and the resume queue, backups of the game's mod list, cached "
            "Workshop pages and pictures, the game's own definitions (read once per game version), facts\\ (what "
            "each mod defines and uses, read once per mod version), checks\\ (the saved checks of your last "
            "playsets), file_hashes.json (fingerprints of files several mods share) and errors.log.",
            "Cached pictures, screenshots and Workshop pages only take room: when they pass your limit "
            "(Settings > Storage, 250 MB unless you change it) the app offers to clear them at start. They come "
            "back by themselves when needed.",
            "Move the app with these files and nothing is lost. Delete them all for a fresh start.",
        ]),
    ]),
]

WHATS_NEW_INTRO = ("3.0 adds Project Zomboid, with everything the Paradox games have (except DLC), and pop-up "
                   "notifications that leave the window alone. Below: 2.2's DLC tab and 1.21 support, 2.1's "
                   "faster conflict check and what 2.0 brought.")
# (title, icon, lines); titles that name a tab use that tab's colour in the Colorful palette
WHATS_NEW = [
    ("New in 3.0: Project Zomboid", "sparkle", [
        "Pick Project Zomboid at the top: mods from Zomboid\\mods, Steam's Workshop downloads and your Workshop "
        "folder are listed the way the game sees them (Build 42 version folders, mod IDs, several mods in one "
        "Workshop item, a mod ID installed twice).",
        "Browse and Catch work for its Workshop (Build 41 / 42 tags tell what fits your game); downloads go into "
        "Zomboid\\mods.",
        "Playsets import the game's own lists (main menu, presets, saves, servers); Play writes default.txt with "
        "the map order, and your last save's list if you ask. Backups first.",
        "Conflicts read Lua, scripts, maps, tiles and translations: the same file in two mods, the same game "
        "function replaced twice, items defined twice, tile numbers, overlapping maps, missing requirements, "
        "Build 41 mods. Auto-sort follows require / loadModAfter and puts hooks after replacements.",
        "Crashes read the game's session logs, where errors name their mod.",
    ]),
    ("New in 3.0: notifications and downloads", "sparkle", [
        "Messages pop up in the bottom-left corner over the window instead of pushing the page down. Short ones "
        "hide by themselves (hover to keep them); the ones that need an answer stay.",
        "One download at a time is the default now (it was two); Catch's slider still allows up to five.",
        "Download all on a long list starts quickly: the mods each mod needs are looked up several at a time, "
        "for a minute at most, and no mod stays on \"Checking\".",
        "Long lists download unattended: the check window blocks ads and pop-ups, an unticked human check only "
        "pauses SkyMods for a while (and those mods get another try at the end) instead of stopping it.",
        "A pasted collection is one entry on the catch list: open it and remove the mods you don't want.",
    ]),
    ("New in 3.0: a new look and handier tabs", "palette", [
        "A Neon palette (Settings > Appearance): glowing cyan and magenta on near-black, sharp corners, outlined "
        "buttons and a lit tube under the top bar. And a new app icon: mod layers with a play button.",
        "Rescan, Updates and the new yellow Check (checks the playset for conflicts and opens the Conflicts tab) "
        "are full buttons next to Play.",
        "Library has a Panels view with picture cards, like Browse.",
        "Playsets: a search box next to the buttons, and the \"Not in this playset\" list shows each mod's role, "
        "game version, when it was added, where it came from and how many files it shares with the mods that "
        "are on; click one for its details and Add.",
        "Conflicts: Remove takes a mod out of the playset (Turn off only switches it off).",
        "Browse: a collection's side panel ends with its own list of mods, each with Catch and Add to list, and "
        "Catch all / Add all.",
        "Add a game: the game list can be searched and scrolled.",
    ]),
    ("New in 3.0: any game", "sparkle", [
        "Add any game with a Steam Workshop (game menu > Add a game): pick it or type its Steam app ID, and choose "
        "its mod folder. Browse, Catch (Steam, SkyMods...), Library, Playsets and a basic conflict check (mods "
        "shipping the same files) work for it.",
    ]),
    ("New in 3.0: steadier downloads", "download", [
        "SteamCMD starts every run from a clean work folder (it used to try updating mods from files that had "
        "been moved out, failed, then validated everything and sat there), reads its own log to see each result, "
        "and is closed when it lingers after its last download or does nothing for 3 minutes.",
        "SkyMods' search pages now have a human check too: when one address is blocked the other is tried, and an "
        "unticked check only pauses SkyMods for a while.",
        "Everything the Catch log shows is also written to logs\\launcher_<date>.log next to the app.",
    ]),
    ("New in 3.0: smarter Zomboid checks", "conflicts", [
        "Lua files saved with Windows line ends hid their hooks (\"keeps the old function\"): those mods showed "
        "as replacing functions outright. Read right now, as are hooks written ISFoo[\"bar\"].",
        "Patches and add-ons replacing their base mod's files are recognised (and sorted after it); copies of one "
        "mod from two Workshop items are flagged; xuiskin blocks aren't conflicts; a mod removing its own event "
        "handler no longer looks like it removes another mod's.",
        "Better roles: vehicle add-ons and variants, loot packs, weapon packs, model and shader mods.",
        "Closing the game with Alt+F4 while it loads no longer counts as a crash.",
    ]),
    ("New in 3.0: Browse, games, launch options", "sparkle", [
        "\"Hide mods I have\" now fills every page with 30 mods you don't have, reading further into Steam's "
        "results as needed, instead of showing what's left of each page.",
        "Category chips keep their spacing (they could squeeze together on Windows).",
        "Switching games restarts the app into the new game, after asking, so everything starts fresh.",
        "Settings > Games: launch options for each game, added when you press Play (Project Zomboid's Java "
        "options go before \"--\" automatically).",
    ]),
    ("New in 2.2: DLC tab", "dlc", [
        "Every installed DLC as a card with its picture and kind; switch any of them off (or all at once), "
        "like in the official launcher. The choice goes into dlc_load.json and is written again when you press "
        "Play.",
        "A choice made in the official launcher carries over the first time; the tab's counter shows how many "
        "DLC are off.",
    ]),
    ("New in 2.2: ready for 1.21 and Silk and Silver", "conflicts", [
        "The conflict check learns 1.21 by itself the first time (its new script words for trade goods, roads, "
        "districts...).",
        "Buildings now live in subfolders (holding_buildings, regular_district_buildings...): the app counts them as "
        "one set, so two mods changing the same building are found whichever subfolder they use.",
        "Mods that still ship a game file where 1.20 kept it (common/buildings/00_castle_buildings.txt, now in "
        "holding_buildings) are flagged: their copy no longer replaces the game's, both load, and things are "
        "defined twice. \"Needs an update\".",
        "The new folders get names in conflicts (trade goods, roads, districts, tax slots, legitimacy...), and "
        "folders the app doesn't know are named after themselves instead of \"game object\".",
    ]),
    ("New in 2.1: much faster, and only when you want it", "sparkle", [
        "Each mod is read once: what it defines and uses is kept, so a check only reads mods that are new or "
        "updated. Big mods are read on all your processor's cores at once, and only what a check needs is read "
        "(texts in one language, no pictures or models).",
        "Listing your mods is faster too (one look per folder instead of one per file), and files several mods "
        "share are only compared when they could be the same.",
        "Your playset is checked when you want: Check now, before Auto-sort, or when you press Play after the "
        "playset changed (it asks). Settings can make it check at every start instead.",
        "Every check is saved with its playset (the last 100). Turning a test mod off again, or switching back to "
        "a playset, loads its check at once. Re-sorting never needs a new check.",
        "A check covers the app with a progress screen (with Cancel); the loading screen at start has a real "
        "progress bar and sits in the middle of the screen it opens on, ultrawide included.",
    ]),
    ("New in 2.1: Conflicts, rebuilt", "conflicts", [
        "The app reads the game's own files once per game version and learns how its script refers to things "
        "(add_trait to traits, trigger_event to events...), how each folder merges, and what the game renamed.",
        "Fewer false alarms: a mod that only checks for another one has optional extras, it doesn't require it; "
        "\"incompatible\" needs the mod's page to name the other mod and say so; packs that already contain "
        "another mod, submods adjusting their base mod, placeholders, one author's shared code and blocks the "
        "game merges (genes, coats of arms) are recognised.",
        "Graded by how much is lost: the kind of thing, how big each piece is and how many; cosmetic overlaps "
        "stay minor.",
        "New checks: a mod using things that exist nowhere (with the game's renames, such as scholar to "
        "erudite), an unchanged copy of a game object undoing another mod's change, a pack plus the mod it "
        "contains, effect blocks put into the game's own on-actions.",
        "Compatch reports show what each mod changed compared with the game, the game's notes on that kind of "
        "file, and a step-by-step patch plan with file names that win; the AI prompt is stricter.",
        "The game's folder is also found from its own logs, for copies no Steam library or installer knows.",
    ]),
    ("New in 2.0.1", "sparkle", [
        "Linux: the native games, Windows copies run through Steam Play (Proton), Steam from Flatpak or Snap. "
        "Build it with build_linux.sh, or run it from source with run_linux.sh.",
        "Fixed an error in the details panel of Playsets and Library.",
    ]),
    ("Conflicts", "conflicts", [
        "Each conflict says what you'll notice in game, what solves it (load order, a compatch, turning one off) "
        "and how sure the app is.",
        "New checks: two mods setting the same game value (defines), the same interface template or type, and a "
        "mod's copy of a game file leaving out things another mod uses. Shared-file clashes list the exact "
        "objects each side loses.",
        "Compatches you have are recognised: their conflicts become harmless and Auto-sort loads them after both "
        "mods. An installed compatch that's turned off is offered to you.",
        "Look for a compatch searches the Workshop for one, saying how sure it is and whether it may be outdated.",
        "Save compatch report writes everything needed to make a compatch, with both mods' versions side by side "
        "and a ready prompt for an AI chat.",
        "Hide conflicts you've accepted; right-click menu.",
    ]),
    ("Playsets", "playsets", [
        "Auto-sort 2: says how sure it is of each move, places recognised compatches after both mods they "
        "patch, keeps fix packs near the top and interface mods near the bottom.",
        "New option: mods made for older game versions load first, so newer ones win the files they share.",
        "Rules at the top of a mod's details: First, Early, Late or Last, and \"loads after / before\" another mod. "
        "Clear one mod's rules, or all of them.",
        "Turn off, Remove, Open folder and Delete right in the details, and right-click menus.",
    ]),
    ("Library", "library", [
        "Show one playset's mods (yours, or the official launcher's), and sort the enabled ones first.",
        "Roles are worked out from weighed clues and explained; set a mod's role yourself when you disagree. "
        "Mods that tick \"Total conversion\" on the Workshop aren't called one without proof in their files.",
    ]),
    ("Browse", "browse", [
        "Searches show the best matches first (title, then author, then description), and a refresh button.",
        "Every screenshot of a mod, and a picture viewer inside the app.",
        "When a mod needs other Workshop mods, you're asked whether to catch them too.",
    ]),
    ("Catch", "download", [
        "The catch list is kept between sessions and shown in full: download or remove each mod, or all at once.",
        "Pasted links and collections go on the catch list instead of downloading at once; Library's Catch All "
        "adds every mod with an update. Caught mods with a newer version are updated, not skipped.",
        "Downloads that didn't work can be retried one by one or all together.",
    ]),
    ("Crashes", "crash", [
        "A new tab. After a crash it says what the game was doing and names the mods most likely to blame, with "
        "the evidence: files that don't load, things they use that this game version doesn't have (renamed "
        "traits explained), what one mod's copy of a game file leaves out for others, conflicts, missing "
        "required mods, older versions.",
        "Find the culprit: turns half of the suspects off in a copy of your playset, you play and answer, and a "
        "few rounds later one mod is left.",
        "Crash reports for an AI chat or the mod authors; suspects are marked in Library, Playsets and Conflicts.",
        "Every crash and every game that worked is remembered with its mods: mods that were in a game that "
        "worked are cleared, mods that never were (or changed just before) stand out, uninstalled ones too.",
    ]),
    ("Everywhere", "sparkle", [
        "Rescan and Check updates are in the top bar, so they work from every tab.",
        "Right-click menus in every list. Column dividers move the edge you drag, and widths are remembered.",
        "Cached pictures and pages have a size limit you choose; above it the app offers to clear them.",
        "Redesigned Settings, and a new Colorful palette (Settings > Appearance).",
        "Search boxes have an x to clear them; the Help topics scroll on small windows.",
    ]),
]


def role_lines(zomboid=False):
    if zomboid:
        from app.analysis import pz
        return [(r, f"{r.name}: {r.blurb}.") for r in pz.PZ_ROLES]
    return [(r, f"{r.name}: {r.blurb}.") for r in R.ROLES]
