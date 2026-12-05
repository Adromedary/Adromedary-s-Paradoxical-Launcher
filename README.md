<p align="center">
  <img src="docs/banner.png" alt="Adromedary's Paradoxical Launcher" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Adromedary/Adromedary-s-Paradoxical-Launcher/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Adromedary/Adromedary-s-Paradoxical-Launcher?style=flat-square&color=19e3ff&labelColor=0f0c1e"></a>
  <a href="https://github.com/Adromedary/Adromedary-s-Paradoxical-Launcher/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/Adromedary/Adromedary-s-Paradoxical-Launcher/total?style=flat-square&color=ff2fb4&labelColor=0f0c1e"></a>
  <img alt="Windows and Linux" src="https://img.shields.io/badge/Windows%20%7C%20Linux-2dff9b?style=flat-square&labelColor=0f0c1e&label=runs%20on">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-c08cff?style=flat-square&labelColor=0f0c1e">
</p>

# Adromedary's Paradoxical Launcher

*Version 3.0 · by Adromedary*

A mod manager and launcher for steam workshop games, mainly Paradox games: **Crusader Kings III**, **Europa Universalis IV / V**,
**Stellaris**, **Hearts of Iron IV**, **Imperator: Rome**, and now in 3.0 **Project Zomboid**.

Browse the Steam Workshop inside the app, download mods (even without owning the game on Steam),
see which ones clash and why, sort them into a working load order, and start the game with them.
No Paradox launcher needed.

![Browse, panel view](docs/screenshots/browse-panels.png)

## New in 3.0

* **Project Zomboid** (Build 42 first): mods from Zomboid\mods, Steam's Workshop downloads and your Workshop
  folder, read the way the game reads them (common / version folders, mod IDs, several mods in one Workshop
  item, the first copy of a mod ID wins). Browse and Catch its Workshop; Playsets import the game's own lists
  (main menu, presets, saves, servers); Play writes default.txt with the map order (and your last save's list
  if you ask), with backups. Conflicts check Lua, scripts, maps, tiles and translations; Auto-sort follows
  require / loadModAfter; Crashes read the game's session logs, where errors name their mod. The rules were 
  taken from the game's own code (Build 42.22): which folders it searches and in what order, how it picks a 
  version folder, how it reads mod.info (with its quirks), which file wins, how Lua and script files are 
  ordered, which files it merges instead of replacing.
* **Any game with a Steam Workshop**: game menu > Add a game (pick it or type its app ID, choose its mod
  folder). Browse, Catch, Library, Playsets and a basic conflict check (mods shipping the same files with
  different contents) work for it.
* **Pop-up notifications** in the bottom-left corner, over the window: the page never moves. Short ones fade
  by themselves (hover to keep them), the ones that need an answer stay.
* **A new look**: a Neon palette (glowing cyan and magenta on near-black, sharp corners, outlined buttons and
  a lit tube under the top bar) next to Classic and Colorful, and a new icon.
* **Handier tabs**: Rescan, Updates and a yellow Check (checks the playset, then opens Conflicts) are full
  buttons next to Play. Library has a Panels view with picture cards, like Browse. Playsets has a search box,
  and its "Not in this playset" list shows each mod's role, game version, when it was added, where it came
  from and how many files it shares with the mods that are on. Conflicts can Remove a mod from the playset,
  not only turn it off. A collection's side panel in Browse lists its mods, each with Catch and Add to list.
* **One download at a time** by default. As well as many small fixes and QOL changes.

Full list: [CHANGELOG.md](CHANGELOG.md).

<details>
<summary><b>Earlier versions</b> (2.0, 2.1, 2.2)</summary>


## What it does

| Tab | |
|---|---|
| **Browse** | Your game's Steam Workshop: search, sort (trending, popular, top rated, newest, recently updated), category filters (must have / hide), game-version fit, mods or collections. A list or big picture panels. Each mod shows its pictures, description, the mods it needs and whether you already have it. Catch one with a double-click; it downloads while you keep browsing. |
| **Catch** | Downloads mods and whole collections through a chain of sites (Steam, SkyMods, mod.io, Thunderstore, ModDB, GitHub, steamworkshop.download) and installs them into the game's mod folder. Pause and resume, even across restarts. Mods caught during a run start right after it. |
| **Library** | Every installed mod with its picture, a role badge (fix pack, overhaul, map, events, interface... 20 kinds), shared files, version notes and Workshop updates, as a list or as picture cards. |
| **Playsets** | Named mod lists in load order. Search, drag to reorder, undo / redo, your own "load after" rules, and **Auto-sort**, which works out the best order from the mods' files, what they use from each other and their Workshop pages, saying how sure it is of every move. |
| **Conflicts** | Everything that can go wrong in the active playset, from "these don't work together" to harmless, each explained with what happens in game and what solves it. Finds compatches on the Workshop and writes compatch reports. |
| **Crashes** | After a crash: what the game was doing, the mods most likely to blame (Likely / Possible, each with its evidence from the error log, conflicts, versions and your crash history: mods that were in a game that worked are cleared), a step-by-step culprit hunt on a copy of your playset, and crash reports for an AI chat or mod authors. |
| **Top bar** | **Rescan** reads the mod folder again, **Updates** asks the Workshop which mods changed, **Check** checks the playset for conflicts. They work from every tab. |
| **Play** | Writes the playset into the game's load file and starts the game the way the Paradox launcher does. |

## A look around

| | |
|---|---|
| ![Browse, list view](docs/screenshots/browse-list.png)<br>**Browse**: the Workshop as a list, with every detail in columns. | ![A collection in Browse](docs/screenshots/browse-collection.png)<br>**Collections**: the side panel lists every mod in it, each with Catch and Add to list. |
| ![Library](docs/screenshots/library.png)<br>**Library**: every mod with its role, version notes, size and shared files. | ![Library, panel view, Neon](docs/screenshots/library-panels.png)<br>**Library, Panels view** (Neon palette): a card per mod with its game version and state. |
| ![Playsets](docs/screenshots/playsets.png)<br>**Playsets**: load order, Auto-sort, a search box, and the mods not in the playset with their details. | ![Conflicts](docs/screenshots/conflicts.png)<br>**Conflicts**: what clashes, what you'll notice in game and what solves it. |
| ![Add a game](docs/screenshots/add-game.png)<br>**Add a game**: any game with a Steam Workshop. | ![Settings, Appearance](docs/screenshots/settings.png)<br>**Settings**: download sites, accounts, games, storage and the look. |

### Three palettes

**Classic** (cool greys and blue) and **Colorful** (warm parchment and royal tones, every tab in its own colour,
a heraldic ribbon under the top bar), each in light and dark, and **Neon** (glowing cyan and magenta on
near-black, sharp corners, outlined buttons and a lit tube under the top bar; always dark).

![The same playset in Classic, Colorful and Neon](docs/screenshots/palettes.png)

## Games

| | What works |
|---|---|
| **Crusader Kings III**, **Europa Universalis IV / V**, **Stellaris**, **Hearts of Iron IV**, **Victoria 3**, **Imperator: Rome** | Everything: Browse, Catch, Library, Playsets with Auto-sort, Conflicts read against the game's own files, Crashes, DLC, Play. |
| **Project Zomboid** (Build 42 first) | Everything except DLC: mods read the way the game reads them, Lua / script / map / tile / translation conflicts, session-log crash analysis, Play with default.txt. |
| **Any other game with a Steam Workshop** (game menu > Add a game) | Browse, Catch, Library, Playsets and a basic conflict check (the same file shipped by two mods with different contents). Play through Steam or the game's program. |

## Getting started

1. Download `ParadoxicalLauncher.exe` (Windows) or `ParadoxicalLauncher` (Linux) from the Releases page
   (or build it, see below) and put it in a folder of its own. It keeps its settings and downloads next
   to itself.
2. Start it. It asks three things: which game you play, whether you own it on Steam (Steam only hands
   out Workshop files to owners; if you don't own the game there, Steam is skipped and the other sites
   are used), and when your playset should be checked for conflicts. For a game that isn't listed, use
   the game menu's **Add a game** afterwards.
3. Find mods in **Browse**, press **Catch now**, sort them in **Playsets**, press **Check**, then
   **Play**.

The **?** button explains every part of the app, starting with a step-by-step "Start here".
Buttons that only show an icon explain themselves when you rest the pointer on them.

A short loading screen opens the app: it lists your mods, loads your playset's saved check (if it has
one), prepares their pictures and draws every list, so the window opens ready to use. Your playset is
checked for conflicts when you press Check (top bar), Check now or Play (the app asks when the playset
changed since its last check), or at every start if you choose so in Settings.

![First start](docs/screenshots/welcome.png)

## How it works

### Downloading
Each mod is tried on every enabled site in order until one delivers it:

| # | Site | How it finds the mod |
|---|------|----------------------|
| 1 | **Steam** (SteamCMD) | The official source. Paradox games only serve Workshop files to accounts that own the game. Skipped for games you don't own there. |
| 2 | **SkyMods** | Exact Workshop ID. |
| 3 | **mod.io** | Game and mod name. Needs a free API key. |
| 4 | **Thunderstore** | Game and mod name. |
| 5 | **ModDB** | Game and mod name, newest file. |
| 6 | **GitHub Releases** | Repository name plus game. |
| 7 | **steamworkshop.download** | Exact Workshop ID; only copies it cached earlier. |

Settings switches sites off or reorders them. Mods are matched to the game by Steam's app ID, and
installed as `mod\<id>\` plus `mod\<id>.mod`, whatever shape the download came in. Mods that are
already there (also copies Steam installed) are skipped. Partial downloads resume with HTTP range
requests; the queue survives closing the app.

SkyMods' file host shows a Cloudflare "verify you are human" check on downloads. With the check
window on, the page opens in a small browser window that loads no ads, pop-ups or trackers: if the
check passes by itself nothing is shown, otherwise the window appears and **you** tick the box. The app
never ticks it for you. A check nobody ticks doesn't stop the run: that mod moves on, the site rests a
while (longer after each miss) and those mods get one more try at the end, so long lists keep going.

A pasted collection is one entry on the catch list; open it to leave some of its mods out. Before
downloading, the mods each mod needs are looked up (several pages at a time, a minute at most).

### Analysis
After each scan every mod is read once in the background and compared with the game's own files
(when the install folder is known): which files it overrides and how much it changes in each, which
names it defines and uses, its texts, events and on-actions. From that come:

* **Roles**: what kind of mod it is, from what its files actually do.
* **Game knowledge**: once per game version the app reads the game's own files and learns which
  script words refer to which kind of thing (`add_trait` → traits, `trigger_event` → events,
  `title:` → titles...), how each folder merges (whole files, object by object, first or last file
  wins), nested definitions and the game's renames. With it, each mod's real uses of other mods are
  told apart from mere checks (optional extras), and packs, submods, placeholders and shared code are
  recognised.
* **Conflicts**, by severity and graded by how much is lost: critical (a page that says the mods don't
  work together, two total conversions, a missing dependency, the same mod twice), high (big clashes
  over the same files or windows, duplicate event IDs, overwritten on-action effects), medium (both
  change the same objects, defines or interface pieces in differently named files: only a compatch
  keeps both; things that exist nowhere), low and info. Each says what you'll notice in game, what solves it and how sure it is. Compatches you
  have are recognised; others can be searched for on the Workshop, and a **compatch report** (Markdown,
  with both mods' versions side by side and a ready prompt for an AI chat) helps you make one.
* **Auto-sort**: a weighted ordering of your rules, declared dependencies, compatch / add-on names,
  "load after X" notes on Workshop pages, merged files, mods building on others, and the real cost of
  each shared-file clash; recognised compatches after both mods they patch; fix packs near the top and
  interface mods near the bottom; optionally mods for older game versions first. Mods that share
  nothing keep your order. You see a preview with the reason for every move, and how sure it is,
  before anything changes.

### Play
The playset's mods go, in order, into `Documents\Paradox Interactive\<game>\dlc_load.json`
(`content_load.json` for Victoria 3 and EU V), DLC settings untouched, with a backup in
`.work\backups`. The game is started with the arguments from its `launcher-settings.json`. The
install folder is found through Steam and GOG, or set in Settings > Games.

## Files next to the app

| | |
|---|---|
| `settings.json` | your choices |
| `profiles.json` | your playsets |
| `installed.json` | what was installed from where |
| `updates.json` | the last update check |
| `not_found.txt` | mods no site had, with each site's reason |
| `catch_list.json` | your catch list (with its collections) |
| `logs\` | the Catch log of each day (`launcher_<date>.log`, 14 days kept) |
| `crash_history.json` | every crash and every game that worked, with their mods (for the Crashes tab) |
| `steamcmd\` | Valve's downloader |
| `.work\` | the resume queue and partial downloads, backups, cached Workshop pages, pictures and screenshots (cleared when they pass your limit, Settings > Storage), the game's definitions (once per version), `errors.log` |

## Build

**Windows**: Python 3.10 or newer ("Add python.exe to PATH" ticked). Double-click **`build.bat`**.
The result is `dist\ParadoxicalLauncher.exe`.

**Linux**: Python 3.10 or newer with Tk and venv (Debian/Ubuntu: `sudo apt install python3 python3-venv
python3-tk`; Fedora: `sudo dnf install python3 python3-tkinter`; Arch: `sudo pacman -S python tk`).
Run **`./build_linux.sh`**. The result is `dist/ParadoxicalLauncher`; `./install_desktop_entry.sh
dist/ParadoxicalLauncher` adds it to your applications menu.

## Run from source

    pip install -r requirements.txt
    pip install pywebview            (optional: the "verify you are human" window)
    python paradoxical_launcher.py

On Linux, `./run_linux.sh` does all of that in a private environment (`.venv`) on first run.

## Linux

* Game folders: `~/.local/share/Paradox Interactive/<game>` for the native games, `~/Documents/Paradox
  Interactive/<game>`, and the Documents folder inside a game's Proton prefix (a Windows copy run through
  Steam Play). The app looks in all of them.
* Steam is found in `~/.steam/steam`, `~/.local/share/Steam`, and the Flatpak and Snap folders, with every
  library in `libraryfolders.vdf`.
* Play starts a native copy directly, the way the Paradox launcher does; a Windows copy under Proton is
  started through Steam (`steam -applaunch`), with the mod list already written for it.
* `.rar` / `.7z` downloads need `bsdtar` (libarchive-tools), `7z` or `unrar` installed.
* The "verify you are human" window needs pywebview with GTK WebKit or Qt WebEngine; without it, sites
  that show that check are skipped.

## Code map

    paradoxical_launcher.py    the main window: settings, help, What's new, welcome, event loop (run this)
    build.bat, build_linux.sh, run_linux.sh, install_desktop_entry.sh
    assets/icon.ico, icon.png  the app's icon (bundled into the .exe; the .png for pages like this one)
    assets/splash.jpg          the loading screen's picture (bundled into the .exe)
    tools/make_icon.py         draws the icon (python tools/make_icon.py)
    tools/make_banner.py       draws docs/banner.png, docs/social-preview.png and assets/splash.jpg
    docs/                      the banner, the social preview, screenshots, release notes
    app/
      core/       mods, games, DLC, playsets, updates: no windows
      online/     Steam, the Workshop, downloads
      analysis/   reading mods against the game: conflicts, saved checks, roles, crashes
      games/      what differs per kind of game: Paradox (the default), Project Zomboid, games you add
      gui/        every tab and window, the palettes, icons and Help

| File | |
|---|---|
| `app/core/launcher.py`, `dlcs.py`, `profiles.py`, `updates.py`, `versions.py`, `storage.py` | games, DLC, playsets, updates, versions, cached-file clean-up |
| `app/core/engine.py`, `installer.py` | downloading and installing |
| `app/core/modscan.py`, `script.py`, `loadorder.py` | reading mods and Paradox script, Auto-sort |
| `app/games/generic.py`, `app/analysis/generic.py` | games you add: mod folders, installing, the file-level conflict check |
| `app/online/net.py`, `sources.py`, `browser_helper.py` | web requests, Steam metadata and download sources, the "verify you are human" window |
| `app/online/workshop.py`, `compat.py` | reading the Steam Workshop (browse pages, item details), finding compatches on it |
| `app/analysis/gamedb.py`, `analysis.py`, `checks.py`, `roles.py` | the game's rules and learned references, conflicts, saved playset checks, roles |
| `app/analysis/report.py` | compatch reports |
| `app/analysis/crash.py` | crash analysis: reading crash folders and logs, suspects, the culprit hunt, crash reports |
| `app/games/zomboid.py` | Project Zomboid: its folders, version folders, mod.info, mods\default.txt / saves / presets / servers, installing downloads |
| `app/analysis/pz.py`, `pz_report.py`, `pz_crash.py` | Project Zomboid: conflicts (Lua, scripts, maps, tiles, translations), roles, load order, compatch reports, session logs |
| `app/gui/browse.py`, `catch.py`, `library.py`, `playsets.py`, `dlc.py`, `conflicts.py`, `crash.py` | the tabs |
| `app/gui/common.py`, `viewer.py`, `glyphs.py`, `icons.py`, `cards.py`, `appicon.py` | look: the three palettes, shared widgets (tabs, detail panels, dividers, tips, right-click menus), the picture viewer, drawn icons, pictures, Browse cards, app icon |
| `app/gui/help_text.py` | the Help window's text |
| `app/legacy.py` | reads files saved before the move to folders (saved checks, mods' facts, roles) |

Settings, `.work`, downloads and the other files the app keeps stay next to `paradoxical_launcher.py` when it
runs from source, and next to the program when it's built.

## Notes

* Developed and tested with **Crusader Kings III** and **Project Zomboid** (Build 42.22). The other Paradox
  games use the same mod layout and should work; Victoria 3 and Europa Universalis V also describe mods in a newer `metadata.json` file, which
  the app doesn't read yet.
* SkyMods and steamworkshop.download re-host Workshop content without the creators' involvement;
  using them may conflict with Steam's terms. They can be switched off in Settings.
* Nexus Mods can't be automated (it blocks automated access; its download API needs Premium).
* If Steam changes its Workshop page, Browse may stop working until the app is updated; Catch keeps
  working with links.
