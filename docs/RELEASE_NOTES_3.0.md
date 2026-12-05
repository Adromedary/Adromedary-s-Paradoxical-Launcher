# Paradoxical Launcher 3.0

![Adromedary's Paradoxical Launcher](https://raw.githubusercontent.com/Adromedary/Adromedary-s-Paradoxical-Launcher/main/docs/banner.png)

A mod manager and launcher for Steam Workshop games, mainly Paradox games, and now **Project Zomboid** and
**any game with a Steam Workshop**.

## Highlights

* **Project Zomboid** (Build 42 first): mods read the way the game reads them (common / version folders,
  mod IDs, several mods in one Workshop item). Browse and Catch its Workshop, import the game's own mod
  lists, Play with default.txt (backups first). Conflicts check Lua, scripts, maps, tiles and translations;
  Auto-sort follows require / loadModAfter; Crashes read the game's session logs, where errors name their mod.
* **Any game with a Steam Workshop**: game menu > Add a game. Browse, Catch, Library, Playsets and a basic
  conflict check work for it.
* **A new look**: the Neon palette (glowing cyan and magenta on near-black) next to Classic and Colorful, and
  a new icon.
* **Handier tabs**: Rescan, Updates and a yellow Check next to Play; a Panels view in Library; a search box
  and a richer "Not in this playset" list in Playsets; Remove in Conflicts; a collection's own mod list in
  Browse, each mod with Catch and Add to list.
* **Steadier downloads**: one at a time by default; SteamCMD starts every run clean, reads its own log and
  never hangs the chain; an unticked human check only pauses SkyMods for a while; long lists start quickly.
* **Pop-up notifications** in the bottom-left corner, over the window.

Everything else: [CHANGELOG.md](https://github.com/Adromedary/Adromedary-s-Paradoxical-Launcher/blob/main/CHANGELOG.md).

## Download

| File | For |
|---|---|
| `ParadoxicalLauncher.exe` | Windows 10 / 11 |
| `ParadoxicalLauncher` | Linux (x86-64) |
| Source code (zip / tar.gz) | running from source or building it yourself (see the README) |

Put the program in a folder of its own: it keeps its settings, playsets and downloads next to itself.

## Updating from 2.x

* Keep the new program in the same folder as the old one: your settings, playsets, catch list and saved
  checks carry over.
* The first check after updating reads every mod once more (the analysis learned new things); later checks
  only read new or changed mods.
* A new palette applies after a restart (Settings > Appearance; the app offers to restart).

## Good to know

* SkyMods now shows a "verify you are human" check on its search pages too. The app never ticks it for you:
  when a check isn't passed, SkyMods is paused for a while and its mods get another try at the end.
* Victoria 3 and Europa Universalis V also describe mods in `metadata.json`, which the app doesn't read yet.
* Everything the Catch log shows is also written to `logs\launcher_<date>.log` next to the app: attach it
  when you report a download problem.
