"""
Adromedary's Paradoxical Launcher

A mod manager and launcher for Paradox games (Crusader Kings III, Europa Universalis IV/V, Stellaris,
Hearts of Iron IV, Victoria 3, Imperator):

Browse:    the game's Steam Workshop inside the app: search, sort, categories, version fit, pictures.
Catch:     downloads mods (or whole collections) through a chain of sites and installs them into the
           game's mod folder. Downloads pause and resume.
Library:   every installed mod with its role, conflicts, version notes and Workshop updates.
Playsets:  named mod lists in load order, Auto-sort, and Play to start the game with them directly.
DLC:       the game's DLC, each one switched on or off, like the official launcher.
Conflicts: everything that can go wrong in the active playset, explained.
Crashes:   after a crash: the mods most likely to blame, with the evidence, and a step-by-step culprit hunt.

This file is the main window; the rest of the code is in app/ (core, online, analysis, gui).

Run:   python paradoxical_launcher.py
Build: double-click build.bat  (dist\\ParadoxicalLauncher.exe), or on Linux ./build_linux.sh  (dist/ParadoxicalLauncher)
"""
import json
import multiprocessing
import subprocess
import sys
import os
import pickle
import queue
import glob
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk

from app import legacy
from app.analysis import pz as PZ
from app.games import zomboid as Z
from app.games import is_zomboid, is_generic
from app.games import generic as G
from app.analysis import generic as GA
from app.analysis import analysis as A
from app.analysis import checks as C
from app.core import dlcs as D
from app.core import engine as E
from app.core import installer
from app.core import launcher as LA
from app.core import modscan
from app.core import storage as ST
from app.core import updates as U
from app.core import versions as V
from app.gui import appicon
from app.gui import help_text as HT
from app.gui import icons
from app.gui.browse import BrowsePage
from app.gui.catch import KIND_COLOR, CatchPage
from app.gui.common import DATA_HINT, DATA_ROOT_HINT, IS_WIN
from app.online import sources as S
from app.online.browser_helper import BrowserBridge
from app.gui.common import brand as brand_name
from app.gui.common import Tree, clearable, work_area, FONT
from app.gui.common import (COLORFUL, NEON, PALETTE, Ribbon, ACCENT_FILL, ON_PLAY, TOOL_BTN, tab_colors, ACCENT, ACCENT_HI, ACCENT_SOFT, APP_DIR, APP_NAME, APP_SHORT, APP_VERSION, AUTHOR, BG, BORDER,
                            CARD, CARD_HI, COLUMNS, CRIT, ERR, FAINT, MUTED, MUTED_SOFT, OK, PLAY, PLAY_HI, SHADOW,
                            SURFACE, TEXT, THEMES, WARN, WARN_ICON, WARN_SOFT, WHITE,
                            Notifier, button, card, center_on_screen, ctk_image, error_log, fit_geometry, font, icon,
                            open_folder, pick, px, set_root, Split, style_trees, TabBar, Tooltip, units)
from app.core.profiles import Profiles
from app.gui.conflicts import ConflictsPage
from app.gui.crash import CrashPage
from app.gui.dlc import DlcPage
from app.gui.library import LibraryPage
from app.gui.playsets import PlaysetsPage

SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")
REGISTRY_FILE = os.path.join(APP_DIR, "installed.json")
UPDATES_FILE = os.path.join(APP_DIR, "updates.json")
PROFILES_FILE = os.path.join(APP_DIR, "profiles.json")
CATCH_FILE = os.path.join(APP_DIR, "catch_list.json")     # Browse's catch list, kept until each mod is installed
WORK_DIR = os.path.join(APP_DIR, ".work")
HASHES_FILE = os.path.join(WORK_DIR, "file_hashes.json")    # fingerprints of files shared by several mods
ROLES_FILE = os.path.join(WORK_DIR, "roles.pkl")           # each mod's role from the last check that had it
TABS = ["Browse", "Catch", "Library", "Playsets", "DLC", "Conflicts", "Crashes"]
TAB_ICONS = {"Browse": "browse", "Catch": "download", "Library": "library", "Playsets": "playsets", "DLC": "dlc",
             "Conflicts": "conflicts", "Crashes": "crash"}
OTHER_FOLDER = "Other mod folder..."
ADD_GAME = "Add a game..."
CHECK_KEEP_CHOICES = (10, 25, 50, 100, 200, 500)

DEFAULTS = {
    "mod_dir": "",
    "other_dir": os.path.join(APP_DIR, "downloads"),
    "workers": 1,                 # downloads at a time
    "workers_reset": False,       # 3.0 set everyone to one download at a time, once
    "order": list(S.DEFAULT_ORDER),
    "enabled": {k: True for k in S.DEFAULT_ORDER},
    "steam_owned": {},            # {game: True/False}: Steam only serves Workshop files to owners
    "steam_user": "", "modio_key": "", "github_token": "",
    "skip_existing": True,
    "check_window": True,
    "check_adblock": True,        # the check window doesn't load ads, pop-ups or trackers
    "launch_options": {},         # {game: extra arguments for Play}
    "custom_games": {},           # games you added: {name: {"appid", "mod_dir", "exe"}}
    "verify_timeout": 300,        # seconds to wait for you to tick a site's human check
    "steam_idle_timeout": 0,      # 0 = automatic (4 min anonymous, 15 min with a login)
    "mod_sort": "Name",
    "mod_sort_desc": False,
    "ignored_mods": {},           # {mod folder: [.mod file names]} whose conflicts aren't flagged
    "game_versions": {},          # {mod folder: "1.20"} the game version you play, for version warnings
    "game_dirs": {},              # {game: install folder}
    "theme": "System",
    "tab": "Browse",
    "show_log": True,
    "workshop_hints": True,       # read Workshop pages for "load after X" notes when sorting
    "older_first": False,         # Auto-sort: mods made for older game versions load first
    "palette": "Classic",         # Classic or Colorful (read at start: changing it takes a restart)
    "seen_version": "",           # the last version whose "What's new" was shown
    "add_new_to_playset": True,   # freshly downloaded mods join the active playset
    "play_continue": False,
    "play_debug": False,
    "ws_sort": "Trending this week",
    "ws_hide_installed": False,
    "ws_view": "List",
    "panes": {},                  # remembered sizes of the resizable panels
    "welcome_done": False,
    "geometry": "",
    "catch_links": "",            # the Catch tab's links box, kept between sessions
    "columns": {},                # list column widths you dragged
    "ask_deps": True,             # ask whether to catch the mods a mod needs
    "cleanup_limit_mb": 250,      # offer to clear cached pictures and pages above this size
    "check_at_start": False,      # check the active playset at every start (else: only before playing, asked)
    "check_history": 100,         # saved checks of this many playsets
    "disabled_dlcs": {},          # game -> DLC descriptors the game skips (dlc_load.json "disabled_dlcs")
    "role_overrides": {},         # {mod folder: {.mod file: role id}} roles you set yourself
    "lib_playset": "All mods",    # which playset the Library shows
    "hidden_issues": {},          # {mod folder: [conflict signatures]} conflicts you've hidden
    "seen_crashes": [],           # crash folders already opened in the Crashes tab
    "crash_hunt": {},             # a culprit hunt in progress (Crashes tab)
}
# Kept as they are when the Settings window saves (they're changed elsewhere in the app).
NOT_IN_SETTINGS_WINDOW = ("mod_dir", "workers", "game_versions", "ignored_mods", "tab", "show_log", "play_continue",
                          "play_debug", "mod_sort", "mod_sort_desc", "ws_sort", "ws_hide_installed", "ws_view",
                          "panes", "welcome_done", "geometry", "catch_links", "columns", "role_overrides",
                          "lib_playset", "hidden_issues", "seen_version", "seen_crashes", "crash_hunt", "disabled_dlcs",
                          "workers_reset")


def load_settings():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        cfg.update({k: v for k, v in saved.items() if k in DEFAULTS})
        if saved and "welcome_done" not in saved:        # settings from an older version: not a first run
            cfg["welcome_done"] = True
    except Exception:
        pass
    order = [k for k in cfg["order"] if k in S.SOURCE_BY_KEY]
    cfg["order"] = order + [k for k in S.DEFAULT_ORDER if k not in order]
    cfg["enabled"] = {k: bool(cfg["enabled"].get(k, True)) for k in S.DEFAULT_ORDER}
    if not any(cfg["enabled"].values()):
        cfg["enabled"]["steam"] = True
    if not cfg.get("workers_reset"):                    # 3.0: one download at a time is the default now
        cfg["workers"], cfg["workers_reset"] = 1, True
    cfg["workers"] = max(1, min(5, int(cfg.get("workers") or 1)))
    if cfg.get("tab") not in TABS:
        cfg["tab"] = "Browse"
    if not cfg["mod_dir"]:
        found = installer.detect_mod_dirs()
        if found:
            cfg["mod_dir"] = found[0][1]          # Crusader Kings III first when present
    return cfg


def save_settings(cfg):
    try:
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    except Exception:
        pass


LOG_DIR = os.path.join(APP_DIR, "logs")
_log_lock = threading.Lock()


def write_log_file(msg):
    """Everything the Catch log shows also goes to logs\\launcher_<date>.log (14 days kept), so what went
    wrong in a long run can be read afterwards."""
    try:
        with _log_lock:
            os.makedirs(LOG_DIR, exist_ok=True)
            day = time.strftime("%Y-%m-%d")
            path = os.path.join(LOG_DIR, f"launcher_{day}.log")
            new = not os.path.exists(path)
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%H:%M:%S')}  {msg}\n")
            if new:
                old = sorted(glob.glob(os.path.join(LOG_DIR, "launcher_*.log")))[:-14]
                for o in old:
                    os.remove(o)
    except Exception:
        pass


def load_catch_list():
    """({workshop id: title} in the order they were added, {collection id: {"title", "members": [ids]}})."""
    try:
        with open(CATCH_FILE, encoding="utf-8") as f:
            data = json.load(f)
        items = {str(x["id"]): str(x.get("title") or x["id"]) for x in data.get("items", []) if x.get("id")}
        groups = {}
        for g in data.get("collections", []):
            if g.get("id"):
                members = [str(m) for m in g.get("members", []) if str(m) in items]
                if members:
                    groups[str(g["id"])] = {"title": str(g.get("title") or g["id"]), "members": members}
        return items, groups
    except Exception:
        return {}, {}


def save_catch_list(items, groups=None):
    try:
        tmp = CATCH_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"items": [{"id": k, "title": v} for k, v in items.items()],
                       "collections": [{"id": k, "title": g["title"], "members": g["members"]}
                                       for k, g in (groups or {}).items()]}, f, indent=1)
        os.replace(tmp, CATCH_FILE)
    except Exception:
        pass


def steam_allowed(cfg, game):
    """Is Steam part of the download chain for this game? (switched on, and the game is owned there)"""
    return bool(cfg["enabled"].get("steam", True)) and cfg.get("steam_owned", {}).get(game) is not False


# ================================================================== loading screen
class Splash(tk.Toplevel):
    """The loading screen, shown once while the app starts: the banner (assets/splash.jpg, drawn by
    tools/make_banner.py) with a progress bar, what's happening and how far it is. It builds every tab,
    reads the mods, loads (or works out) the playset's check, decodes the pictures and draws the lists, so
    the window opens ready to use.

    A plain Tk window drawn on one canvas, sized and placed in real screen pixels: nothing rescales or moves
    it afterwards, and it is put in the exact middle of the screen (the whole monitor the mouse is on, at its
    current resolution) before it appears, and kept there."""

    IMAGE = "splash.jpg"
    RATIO = 640 / 1600                        # the picture's shape
    WIDTH = 880                               # design width; never more than 62 % of the screen's width
    KEY = "#010103"                           # see-through around the rounded corners (Windows)

    def __init__(self, app):
        super().__init__(app)
        self.withdraw()                       # placed first, shown after: it never appears anywhere else
        self.overrideredirect(True)
        self.configure(bg=self.KEY)
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.rounded = True
        try:
            self.attributes("-transparentcolor", self.KEY)
        except tk.TclError:                   # not on this system: square corners
            self.rounded = False
        try:
            k = ctk.ScalingTracker.get_window_scaling(app)
        except Exception:
            k = 1.0
        ax, ay, aw, ah = work_area(self, whole=True)
        self.w = int(min(self.WIDTH * k, aw * 0.62, 1600))
        self.h = int(round(self.w * self.RATIO))
        self.k = self.w / 1600                # picture pixels -> screen pixels
        self.cv = tk.Canvas(self, width=self.w, height=self.h, bg=self.KEY, highlightthickness=0, bd=0)
        self.cv.pack()
        self._draw_picture()
        # the progress bar, what's happening and how far: over the dark band at the bottom of the picture
        self.bx0, self.bx1 = round(80 * self.k), self.w - round(80 * self.k)
        self.bh = max(6, round(14 * self.k))
        self.by = round(585 * self.k)
        self._track = self._bar_image(self.bx1 - self.bx0, False)
        self.cv.create_image(self.bx0, self.by, image=self._track, anchor="nw")
        self._fill_img, self._fill_w = None, -1
        self._fill = self.cv.create_image(self.bx0, self.by, anchor="nw")
        fs = max(9, round(22 * self.k))
        self.lbl = self.cv.create_text(self.bx0, self.by - round(14 * self.k), anchor="sw", text="Starting...",
                                       fill="#b9bde0", font=(FONT, -fs))
        self.pct = self.cv.create_text(self.bx1, self.by - round(14 * self.k), anchor="se", text="0%",
                                       fill="#eaf2ff", font=(FONT, -fs, "bold"))
        self.cv.create_text(self.w - round(34 * self.k), round(30 * self.k), anchor="ne",
                            text=f"version {APP_VERSION}  \u00B7  by {AUTHOR}", fill="#8d90c0",
                            font=(FONT, -max(8, round(18 * self.k))))
        self.target = self.shown = 0.0
        self._xy = None
        self.center()
        super().deiconify()
        self.update()
        self.center()                          # again, now that it's on screen
        self.after(60, self.center)
        self.after(300, self.center)
        self._tick()

    # ---------------------------------------------------------------- drawing
    def _draw_picture(self):
        self._pic = None
        try:
            from PIL import Image, ImageDraw, ImageTk
            path = os.path.join(os.path.dirname(appicon.icon_path()) or os.path.join(APP_DIR, "assets"),
                                self.IMAGE)
            im = Image.open(path).convert("RGB").resize((self.w, self.h), Image.LANCZOS)
            if self.rounded:
                r = max(6, round(26 * self.k))
                big = Image.new("L", (self.w * 3, self.h * 3), 0)     # drawn large and shrunk: smooth corners
                ImageDraw.Draw(big).rounded_rectangle((0, 0, self.w * 3 - 1, self.h * 3 - 1), r * 3, fill=255)
                mask = big.resize((self.w, self.h), Image.LANCZOS)
                key = tuple(int(self.KEY[i:i + 2], 16) for i in (1, 3, 5))
                bg = Image.new("RGB", (self.w, self.h), key)
                bg.paste(im, (0, 0), mask)
                im = bg
            self._pic = ImageTk.PhotoImage(im, master=self)
            self.cv.create_image(0, 0, image=self._pic, anchor="nw")
        except Exception:                     # no picture (or no Pillow): the name on the night colour
            self.cv.create_rectangle(0, 0, self.w, self.h, fill="#0b0918", outline="#ff2fb4", width=2)
            self.cv.create_text(self.w // 2, round(self.h * 0.4), text=APP_NAME, fill="#eaf2ff",
                                font=(FONT, -max(14, round(60 * self.k)), "bold"))

    def _bar_image(self, width, filled):
        """The bar's track (dark) or its fill (cyan to magenta), with round ends."""
        try:
            from PIL import Image, ImageDraw, ImageTk
            width = max(1, width)
            h = self.bh
            im = Image.new("RGBA", (width * 3, h * 3), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            if filled:
                for x in range(width * 3):
                    t = x / max(1, width * 3 - 1)
                    c = tuple(int(a + (b - a) * t) for a, b in zip((25, 227, 255), (255, 47, 180)))
                    d.line([(x, 0), (x, h * 3)], fill=c + (255,))
                m = Image.new("L", im.size, 0)
                ImageDraw.Draw(m).rounded_rectangle((0, 0, width * 3 - 1, h * 3 - 1), h * 3 // 2, fill=255)
                im.putalpha(m)
            else:
                d.rounded_rectangle((0, 0, width * 3 - 1, h * 3 - 1), h * 3 // 2, fill=(28, 24, 58, 255),
                                    outline=(60, 52, 110, 255), width=3)
            im = im.resize((width, h), Image.LANCZOS)
            return ImageTk.PhotoImage(im, master=self)
        except Exception:
            return None

    def _draw_fill(self):
        w = int(round((self.bx1 - self.bx0) * self.shown))
        if w == self._fill_w:
            return
        self._fill_w = w
        if w < self.bh:                       # too short for round ends yet
            self.cv.itemconfigure(self._fill, image="")
            return
        self._fill_img = self._bar_image(w, True)
        if self._fill_img is None:            # no Pillow: a plain bar
            self.cv.delete("plain")
            self.cv.create_rectangle(self.bx0, self.by, self.bx0 + w, self.by + self.bh, fill="#19e3ff",
                                     outline="", tags="plain")
        else:
            self.cv.itemconfigure(self._fill, image=self._fill_img)

    # ---------------------------------------------------------------- the exact middle of the screen
    def center(self):
        """Put it in the exact middle of the screen (the whole monitor the mouse is on, at its current
        resolution), in real pixels; its size is fixed in real pixels too, so display scaling can't shift it."""
        try:
            ax, ay, aw, ah = work_area(self, whole=True)
            x, y = ax + max(0, (aw - self.w) // 2), ay + max(0, (ah - self.h) // 2)
            self._xy = (x, y)
            self.geometry(f"{self.w}x{self.h}+{x}+{y}")
        except tk.TclError:
            pass

    def deiconify(self):
        self.center()
        super().deiconify()
        self.lift()
        self.after(60, self.center)

    # ---------------------------------------------------------------- progress
    def _tick(self):
        """Move the bar smoothly towards where the work is; during a long step it keeps creeping a little,
        so it never looks frozen. Also puts the window back in the middle if anything moved it."""
        try:
            if not self.winfo_exists():
                return
            if self.shown < self.target:
                self.shown += max(0.004, (self.target - self.shown) * 0.25)
                self.shown = min(self.shown, self.target)
            elif self.shown < min(0.985, self.target + 0.05):
                self.shown += 0.0006
            self._draw_fill()
            self.cv.itemconfigure(self.pct, text=f"{int(round(self.shown * 100))}%")
            if self._xy and self.winfo_viewable() and (self.winfo_x(), self.winfo_y()) != self._xy:
                self.center()
            self.after(30, self._tick)
        except tk.TclError:
            pass

    def note(self, text, fraction):
        """Like step, without drawing right away (for progress that arrives while the app is busy)."""
        try:
            self.cv.itemconfigure(self.lbl, text=text if len(text) <= 70 else text[:67] + "...")
            self.target = max(self.target, max(0.0, min(1.0, fraction)))
        except tk.TclError:
            pass

    def step(self, text, fraction):
        try:
            self.note(text, fraction)
            if fraction >= 1.0:
                self.shown = 1.0
                self._draw_fill()
                self.cv.itemconfigure(self.pct, text="100%")
            self.update()
        except tk.TclError:
            pass


# ================================================================== a check of the playset, on top of the app
class CheckOverlay(ctk.CTkFrame):
    """Covers the whole window while a playset is being checked: what's happening, a progress bar and
    Cancel. The app can't be used meanwhile (the check changes what every tab shows)."""

    def __init__(self, app, title, sub, on_cancel=None):
        super().__init__(app, fg_color=BG, corner_radius=0)
        self.app = app
        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        box.place(relx=0.5, rely=0.45, anchor="center")
        body = ctk.CTkFrame(box, fg_color="transparent")
        body.pack(padx=34, pady=(26, 22))
        try:
            self._logo = ctk_image(appicon.render(128), (64, 64))
            ctk.CTkLabel(body, text="", image=self._logo).pack(pady=(0, 8))
        except Exception:
            pass
        ctk.CTkLabel(body, text=title, text_color=TEXT, font=font(17, "bold")).pack()
        self.sub = ctk.CTkLabel(body, text=sub, text_color=MUTED, font=font(12), wraplength=440, justify="center")
        self.sub.pack(pady=(4, 0))
        self.bar = ctk.CTkProgressBar(body, width=440, height=14, corner_radius=7, progress_color=ACCENT,
                                      fg_color=MUTED_SOFT)
        self.bar.set(0)
        self.bar.pack(pady=(18, 6))
        row = ctk.CTkFrame(body, fg_color="transparent", width=440, height=20)
        row.pack(fill="x")
        row.pack_propagate(False)
        self.lbl = ctk.CTkLabel(row, text="Starting...", text_color=MUTED, font=font(11), anchor="w")
        self.lbl.pack(side="left")
        self.pct = ctk.CTkLabel(row, text="0%", text_color=TEXT, font=font(11, "bold"), anchor="e")
        self.pct.pack(side="right")
        self.time = ctk.CTkLabel(body, text="", text_color=MUTED, font=font(10))
        self.time.pack(pady=(6, 0))
        self.cancel_b = None
        if on_cancel:
            self.cancel_b = button(body, "Cancel", on_cancel, width=110, icon_name="close")
            self.cancel_b.pack(pady=(14, 0))
        self.t0 = time.time()
        self.target = self.shown = 0.0
        try:
            self.grab_set()                    # clicks and keys go nowhere else meanwhile
        except tk.TclError:
            pass
        self._tick()

    def _tick(self):
        try:
            if not self.winfo_exists():
                return
            if self.shown < self.target:
                self.shown = min(self.target, self.shown + max(0.004, (self.target - self.shown) * 0.25))
            elif self.shown < min(0.985, self.target + 0.04):
                self.shown += 0.0004
            self.bar.set(self.shown)
            self.pct.configure(text=f"{int(round(self.shown * 100))}%")
            el = int(time.time() - self.t0)
            self.time.configure(text=f"{el // 60}:{el % 60:02d}")
            self.after(40, self._tick)
        except tk.TclError:
            pass

    def step(self, text, fraction):
        try:
            self.lbl.configure(text=text if len(text) <= 70 else text[:67] + "...")
            self.target = max(self.target, max(0.0, min(1.0, fraction)))
        except tk.TclError:
            pass

    def close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class AskCheckDialog(ctk.CTkToplevel):
    """Before playing a playset that changed since its last check: check it first, or play now."""

    def __init__(self, app, text, on_choice):
        super().__init__(app, fg_color=BG)
        self.app, self.on_choice, self.done = app, on_choice, False
        self.title(f"Check this playset? - {APP_NAME}")
        self.resizable(False, False)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.protocol("WM_DELETE_WINDOW", lambda: self._choose(None))
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(20, 8))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="", image=icon("conflicts", 30, ACCENT)).pack(side="left", padx=(0, 12), anchor="n")
        tx = ctk.CTkFrame(top, fg_color="transparent")
        tx.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(tx, text="Check this playset before playing?", text_color=TEXT, font=font(16, "bold"),
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(tx, text=text, text_color=MUTED, font=font(12), anchor="w", justify="left",
                     wraplength=440).pack(fill="x", pady=(4, 0))
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=24, pady=(10, 20))
        button(foot, "Check, then play", lambda: self._choose("check"), primary=True, width=150,
               icon_name="check").pack(side="right")
        button(foot, "Play without checking", lambda: self._choose("play"), width=170,
               icon_name="right").pack(side="right", padx=8)
        button(foot, "Cancel", lambda: self._choose(None), width=90).pack(side="left")
        center_on_screen(self)
        self.after(120, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass

    def _choose(self, choice):
        if self.done:
            return
        self.done = True
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        self.on_choice(choice)


# ================================================================== adding a game
class AddGameDialog(ctk.CTkToplevel):
    """Add any game: pick it (a list of Workshop games, or any Steam app ID) and the folder its mods go in."""

    def __init__(self, app, on_done):
        super().__init__(app, fg_color=BG)
        self.app, self.on_done, self.done = app, on_done, False
        self.title(f"Add a game - {APP_NAME}")
        self.resizable(False, False)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(20, 8))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="", image=icon("plus", 30, ACCENT)).pack(side="left", padx=(0, 12), anchor="n")
        tx = ctk.CTkFrame(top, fg_color="transparent")
        tx.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(tx, text="Add a game", text_color=TEXT, font=font(16, "bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(tx, text="Any game with a Steam Workshop: Browse, Catch (Steam, SkyMods and the other sites), "
                              "the Library and a basic conflict check (mods shipping the same files) work for it. "
                              "Each folder in its mod folder is one mod.", text_color=MUTED, font=font(12),
                     anchor="w", justify="left", wraplength=460).pack(fill="x", pady=(4, 0))
        form = ctk.CTkFrame(body, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
        form.pack(fill="x", pady=(14, 0))
        form.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(form, text="Game", text_color=TEXT, font=font(12, "bold")).grid(row=0, column=0, sticky="nw",
                                                                                   padx=12, pady=(14, 4))
        # the game: type to filter the list (or type a name of your own), pick one in the list below
        gbox = ctk.CTkFrame(form, fg_color="transparent")
        gbox.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=(12, 4))
        gbox.grid_columnconfigure(0, weight=1)
        self.pick = ctk.CTkEntry(gbox, height=30, fg_color=CARD_HI, border_color=BORDER, text_color=TEXT,
                                 font=font(12), placeholder_text="Type to search the list, or the game's name")
        self.pick.set = lambda text: (self.pick.delete(0, "end"), self.pick.insert(0, text))
        self.pick.grid(row=0, column=0, sticky="ew")
        self.pick.bind("<KeyRelease>", lambda e: self._filter_games())
        clearable(self.pick, self._filter_games)
        self.games = Tree(gbox, [("name", "Workshop games", 260, "w", True), ("appid", "App ID", 80, "e", False)],
                          selectmode="browse", height=8, main="name")
        self.games.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.games.tree.bind("<<TreeviewSelect>>", lambda e: self._game_row())
        self.game_rows = {}
        self._filter_games()
        ctk.CTkLabel(form, text="Steam app ID", text_color=TEXT, font=font(12, "bold")).grid(row=1, column=0,
                                                                                           sticky="w", padx=12, pady=4)
        idrow = ctk.CTkFrame(form, fg_color="transparent")
        idrow.grid(row=1, column=1, sticky="ew", padx=(0, 12), pady=4)
        self.appid = ctk.StringVar()
        ctk.CTkEntry(idrow, textvariable=self.appid, width=120, height=30, fg_color=CARD_HI, border_color=BORDER,
                     text_color=TEXT, font=font(12)).pack(side="left")
        button(idrow, "Look up", self._lookup, width=90, icon_name="search").pack(side="left", padx=8)
        ctk.CTkLabel(form, text="Not in the list? Type its app ID (the number in its Steam store or Workshop "
                                "address) and Look up.", text_color=MUTED, font=font(11), anchor="w", justify="left",
                     wraplength=380).grid(row=2, column=1, sticky="w", padx=(0, 12))
        ctk.CTkLabel(form, text="Mod folder", text_color=TEXT, font=font(12, "bold")).grid(row=3, column=0,
                                                                                         sticky="w", padx=12, pady=4)
        frow = ctk.CTkFrame(form, fg_color="transparent")
        frow.grid(row=3, column=1, sticky="ew", padx=(0, 12), pady=4)
        frow.grid_columnconfigure(0, weight=1)
        self.folder = ctk.StringVar()
        ctk.CTkEntry(frow, textvariable=self.folder, height=30, fg_color=CARD_HI, border_color=BORDER,
                     text_color=TEXT, font=font(12)).grid(row=0, column=0, sticky="ew")
        button(frow, "", self._browse, width=36, icon_name="folder").grid(row=0, column=1, padx=(6, 0))
        ctk.CTkLabel(form, text="Where the game reads its mods from (for example RimWorld's Mods folder, Cities: "
                                "Skylines' Addons\\Mods, Kenshi's mods). Mods are installed here, one folder each.",
                     text_color=MUTED, font=font(11), anchor="w", justify="left", wraplength=380).grid(
            row=4, column=1, sticky="w", padx=(0, 12), pady=(0, 12))
        self.msg = ctk.CTkLabel(body, text="", text_color=WARN, font=font(12), anchor="w")
        self.msg.pack(fill="x", pady=(8, 0))
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=24, pady=(6, 20))
        button(foot, "Add the game", self._ok, primary=True, width=140, icon_name="check").pack(side="right")
        button(foot, "Cancel", self._cancel, width=90).pack(side="left")
        self.name_found = ""
        center_on_screen(self)
        self.after(120, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass

    def _filter_games(self):
        """Show the Workshop games whose name (or app ID) has what's typed in the Game box."""
        t = self.games.tree
        q = self.pick.get().strip().lower()
        t.delete(*t.get_children())
        self.game_rows.clear()
        rows = [(n, a) for n, a in sorted(G.WORKSHOP_GAMES, key=lambda g: g[0].lower())
                if not q or q in n.lower() or q == a]
        if not rows and q:                     # what's typed doesn't match: show the whole list again
            rows = sorted(G.WORKSHOP_GAMES, key=lambda g: g[0].lower())
        for i, (n, a) in enumerate(rows):
            self.game_rows[t.insert("", "end", values=(n, a), tags=("odd",) if i % 2 else ())] = n

    def _game_row(self):
        sel = self.games.tree.selection()
        if sel and sel[0] in self.game_rows:
            name = self.game_rows[sel[0]]
            self.pick.set(name)
            self._picked(name)

    def _picked(self, name):
        appid = dict(G.WORKSHOP_GAMES).get(name)
        if appid:
            self.appid.set(appid)
            self.name_found = name
            self.msg.configure(text="")

    def _lookup(self):
        appid = self.appid.get().strip()
        if not appid.isdigit():
            self.msg.configure(text="The app ID is a number (for example 294100 for RimWorld).")
            return
        known = {a: n for n, a in G.WORKSHOP_GAMES}.get(appid)
        if known:
            self.pick.set(known)
            self.name_found = known
            self.msg.configure(text="")
            return
        self.msg.configure(text="Asking Steam...", text_color=MUTED)

        def work():
            from app.online import net as N
            name = G.steam_name(N.Net(), appid)
            self.app.q.put(("call", lambda: self._found(appid, name)))
        threading.Thread(target=work, daemon=True).start()

    def _found(self, appid, name):
        if not self.winfo_exists() or self.appid.get().strip() != appid:
            return
        if name:
            self.pick.set(name)
            self.name_found = name
            self.msg.configure(text=f"Steam app {appid}: {name}", text_color=OK)
        else:
            self.msg.configure(text="Steam didn't answer with a game for that ID. Type the game's name in the Game "
                                    "box yourself.", text_color=WARN)

    def _browse(self):
        d = filedialog.askdirectory(title="Choose the game's mod folder", parent=self,
                                    initialdir=self.folder.get() or installer.documents_dir())
        if d:
            self.folder.set(os.path.normpath(d))

    def _ok(self):
        name = self.pick.get().strip()
        appid = self.appid.get().strip()
        folder = self.folder.get().strip()
        known = LA.game_info(name)
        if not name:
            self.msg.configure(text="Pick the game (or type its name).", text_color=WARN)
            return
        if not appid.isdigit():
            self.msg.configure(text="Its Steam app ID is needed (it tells the download sites which game it is).",
                               text_color=WARN)
            return
        if known and known.get("kind") != G.KIND:
            self.msg.configure(text=f"{name} is supported already: pick it in the game menu (or its mod folder "
                                    "with Other mod folder).", text_color=WARN)
            return
        if not folder or not os.path.isdir(folder):
            self.msg.configure(text="Choose the folder the game reads its mods from.", text_color=WARN)
            return
        self.done = True
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        self.on_done(name, appid, folder)

    def _cancel(self):
        if self.done:
            return
        self.done = True
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


# ================================================================== required mods
class DepsDialog(ctk.CTkToplevel):
    """A mod needs other Workshop mods you don't have (or have in an older version): catch them too?"""

    def __init__(self, app, ids, needed, on_choice):
        super().__init__(app, fg_color=BG)
        self.on_choice, self.done = on_choice, False
        titles = [app.catch_list.get(i) or app.browse_title(i) for i in ids]
        n = len(needed)
        self.title(f"Required mods - {APP_NAME}")
        fit_geometry(self, 580, 270 + 34 * min(n, 8), app)
        self.minsize(480, 300)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.protocol("WM_DELETE_WINDOW", lambda: self._choose("cancel"))
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=22, pady=(6, 18))       # first: always in view
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=22, pady=(20, 8))
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(body, text="", image=icon("chain", 30, ACCENT), width=48, height=48, corner_radius=24,
                     fg_color=ACCENT_SOFT).grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 14))
        who = f"\"{titles[0]}\"" if len(ids) == 1 and titles[0] else f"{len(ids)} mods you picked"
        ctk.CTkLabel(body, text=f"{who} need{'s' if len(ids) == 1 else ''} {n} other mod{'s' if n != 1 else ''}",
                     text_color=TEXT, font=font(16, "bold"), anchor="w", justify="left", wraplength=430
                     ).grid(row=0, column=1, sticky="ew")
        miss = sum(1 for x in needed if x[2] == "missing")
        upd = n - miss
        bits = ([f"{miss} you don't have"] if miss else []) + ([f"{upd} you have in an older version"] if upd else [])
        ctk.CTkLabel(body, text=" and ".join(bits).capitalize() + ". Without them, the mod may not work.",
                     text_color=MUTED, font=font(12), anchor="w", justify="left", wraplength=430
                     ).grid(row=1, column=1, sticky="ew", pady=(2, 0))
        box = ctk.CTkScrollableFrame(body, fg_color=CARD, corner_radius=10, border_width=1, border_color=BORDER,
                                     height=min(8, n) * 32 + 8)
        box.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(14, 0))
        box.grid_columnconfigure(1, weight=1)
        by_id = dict(zip(ids, titles))
        for r, (rid, title, kind, by) in enumerate(needed):
            col, soft = (ACCENT, ACCENT_SOFT) if kind == "update" else (WARN, WARN_SOFT)
            ctk.CTkLabel(box, text="Update" if kind == "update" else "Missing", height=20, corner_radius=10,
                         fg_color=soft, text_color=col, font=font(10, "bold"), padx=7
                         ).grid(row=r, column=0, sticky="w", padx=(10, 8), pady=4)
            parent = by_id.get(by, "")
            ctk.CTkLabel(box, text=title + (f"   (for {parent})" if parent and len(ids) > 1 else ""),
                         text_color=TEXT, font=font(12), anchor="w").grid(row=r, column=1, sticky="ew", pady=4)
        button(foot, "Cancel", lambda: self._choose("cancel"), width=86, height=34).pack(side="left")
        button(foot, f"Catch with the {n} needed", lambda: self._choose("with"), primary=True, height=34,
               icon_name="download").pack(side="right")
        button(foot, "Only what I picked", lambda: self._choose("only"), height=34).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda e: self._choose("cancel"))
        self.bind("<Return>", lambda e: self._choose("with"))
        self.after(120, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except Exception:
            pass

    def _choose(self, choice):
        if self.done:
            return
        self.done = True
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        self.on_choice(choice)


# ================================================================== first run
class WelcomeWindow(ctk.CTkToplevel):
    """Three questions before the app starts: which game, is it owned on Steam, and when to check mods."""

    def __init__(self, app, on_done):
        super().__init__(app, fg_color=BG)
        self.app, self.on_done = app, on_done
        self.title(f"Welcome - {APP_NAME}")
        fit_geometry(self, 660, 720, app)
        self.minsize(560, 560)
        if app.winfo_viewable():
            self.transient(app)
        self.resizable(True, True)
        appicon.apply(self, APP_DIR)
        self.protocol("WM_DELETE_WINDOW", self._finish)
        self.games = installer.detect_mod_dirs()
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=(22, 10))
        body.grid_columnconfigure(1, weight=1)
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        try:
            logo = ctk_image(appicon.render(128), (58, 58))
            ctk.CTkLabel(top, text="", image=logo).pack(side="left", padx=(0, 14))
        except Exception:
            pass
        tt = ctk.CTkFrame(top, fg_color="transparent")
        tt.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(tt, text=f"Welcome to {APP_NAME}", text_color=TEXT, font=font(19, "bold"), anchor="w",
                     justify="left", wraplength=480).pack(fill="x")
        ctk.CTkLabel(tt, text="Find, download, sort and play mods for Paradox games, Project Zomboid and any "
                              "Steam Workshop game. Three quick questions and you're set; all of them can be "
                              "changed later in Settings.", text_color=MUTED, font=font(12),
                     anchor="w", justify="left", wraplength=480).pack(fill="x", pady=(2, 0))

        # 1. the game
        self._step(body, 1, 1, "Which game do you play?")
        names = [g for g, _ in self.games] or ["(no Paradox game found)"]
        cur = app.game() or names[0]
        self.game = ctk.CTkOptionMenu(body, values=names, width=260, height=32, fg_color=CARD, button_color=CARD,
                                      button_hover_color=BORDER, text_color=TEXT, font=font(12, "bold"),
                                      dynamic_resizing=False, command=lambda v: self._game_changed())
        self.game.set(cur if cur in names else names[0])
        self.game.grid(row=2, column=1, sticky="w", padx=(0, 0), pady=(0, 2))
        self.where = ctk.CTkLabel(body, text="", text_color=MUTED, font=font(10), anchor="w", justify="left",
                                  wraplength=500)
        self.where.grid(row=3, column=1, sticky="ew")

        # 2. Steam
        self._step(body, 4, 2, "Do you own this game on Steam?")
        self.owned = ctk.StringVar(value="yes")
        opts = ctk.CTkFrame(body, fg_color="transparent")
        opts.grid(row=5, column=1, sticky="ew")
        self.r_yes = ctk.CTkRadioButton(opts, text="Yes, it's in my Steam library", variable=self.owned, value="yes",
                                        text_color=TEXT, font=font(12), fg_color=ACCENT, command=self._owned_changed)
        self.r_yes.pack(anchor="w", pady=3)
        ctk.CTkRadioButton(opts, text="No (GOG, Xbox / Game Pass, Paradox store or another shop)",
                           variable=self.owned, value="no", text_color=TEXT, font=font(12), fg_color=ACCENT,
                           command=self._owned_changed).pack(anchor="w", pady=3)
        self.hint = ctk.CTkLabel(body, text="", text_color=MUTED, font=font(11), anchor="w", justify="left",
                                 wraplength=500)
        self.hint.grid(row=6, column=1, sticky="ew", pady=(6, 0))
        self.acct = ctk.CTkFrame(body, fg_color="transparent")
        self.acct.grid(row=7, column=1, sticky="ew", pady=(10, 0))
        self.acct.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.acct, text="Your Steam account name (optional)", text_color=TEXT, font=font(12, "bold"),
                     anchor="w").grid(row=0, column=0, sticky="w")
        self.user = ctk.StringVar(value=app.cfg.get("steam_user", ""))
        ctk.CTkEntry(self.acct, textvariable=self.user, width=260, height=30, fg_color=CARD, border_color=BORDER,
                     text_color=TEXT, placeholder_text="login name, not your e-mail").grid(row=1, column=0, sticky="w",
                                                                                          pady=(3, 2))
        ctk.CTkLabel(self.acct, text="Paradox games only give Workshop files to the account that owns them. The "
                                     "first time, SteamCMD (Valve's downloader) opens its own window for your password "
                                     "and Steam Guard code; the app never sees them. Without a name, Steam is tried "
                                     "anonymously and the other sites take over.",
                     text_color=MUTED, font=font(10), anchor="w", justify="left", wraplength=500
                     ).grid(row=2, column=0, sticky="ew")

        # 3. when to check the playset
        self._step(body, 8, 3, "When should your playset be checked for conflicts?")
        self.when = ctk.StringVar(value="start" if app.cfg.get("check_at_start") else "play")
        wo = ctk.CTkFrame(body, fg_color="transparent")
        wo.grid(row=9, column=1, sticky="ew")
        ctk.CTkRadioButton(wo, text="Only when I play, and only if the playset changed (it asks first)",
                           variable=self.when, value="play", text_color=TEXT, font=font(12),
                           fg_color=ACCENT).pack(anchor="w", pady=3)
        ctk.CTkRadioButton(wo, text="Every time the app starts", variable=self.when, value="start", text_color=TEXT,
                           font=font(12), fg_color=ACCENT).pack(anchor="w", pady=3)
        ctk.CTkLabel(body, text="Each mod is read once; later checks only read new or updated mods, and a playset "
                                "checked before loads at once. Check now in the Conflicts tab works any time.",
                     text_color=MUTED, font=font(11), anchor="w", justify="left", wraplength=500
                     ).grid(row=10, column=1, sticky="ew", pady=(4, 0))
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=26, pady=(0, 20))
        button(foot, "Start", self._finish, primary=True, width=140, height=38, icon_name="right").pack(side="right")
        self._game_changed()
        center_on_screen(self)                 # in the middle of the screen it opens on
        self.after(150, self._grab)

    def _step(self, parent, row, n, text):
        ctk.CTkLabel(parent, text=str(n), width=30, height=30, corner_radius=15, fg_color=ACCENT_FILL, text_color="white",
                     font=font(13, "bold")).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=(22, 6))
        ctk.CTkLabel(parent, text=text, text_color=TEXT, font=font(15, "bold"), anchor="w"
                     ).grid(row=row, column=1, sticky="w", pady=(22, 6))

    def _grab(self):
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass

    def _game_changed(self):
        g = self.game.get()
        path = dict(self.games).get(g, "")
        self.where.configure(text=f"Mods go to {path}" if path else
                             f"No Paradox game was found in {DATA_ROOT_HINT}. Pick a mod folder "
                             "later with Game > Other mod folder.")
        known = self.app.cfg.get("steam_owned", {}).get(g)
        on_steam = LA.on_steam(g)
        self.owned.set("no" if known is False else "yes" if (known or on_steam) else "yes")
        self.found_on_steam = on_steam
        self._owned_changed()

    def _owned_changed(self):
        g = self.game.get()
        if self.owned.get() == "yes":
            self.hint.configure(text=(f"{g} was found in your Steam library. " if self.found_on_steam else "")
                                + "Steam is tried first for every mod; if it can't deliver one, the other sites "
                                  "take over.", text_color=MUTED)
            self.acct.grid()
        else:
            self.hint.configure(text="Steam only hands out Workshop mods to accounts that own the game, so Steam is "
                                     f"switched off for {g}. Mods come from the other sites (SkyMods, mod.io and "
                                     "more), which mirror most of the Workshop.", text_color=WARN)
            self.acct.grid_remove()

    def _finish(self):
        cfg = self.app.cfg
        g = self.game.get()
        path = dict(self.games).get(g, "")
        if path:
            cfg["mod_dir"] = path
            cfg.setdefault("steam_owned", {})[g] = self.owned.get() == "yes"
        if self.owned.get() == "yes":
            cfg["steam_user"] = self.user.get().strip()
        cfg["check_at_start"] = self.when.get() == "start"
        cfg["welcome_done"] = True
        self.app.save()
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        self.on_done()


# ================================================================== settings window
PROJECT_URL = "https://github.com/Adromedary/Adromedary-s-Paradoxical-Launcher"
# swatches for the palette cards in Settings > Appearance (fixed: the running palette may be the other one)
PALETTE_PREVIEW = [
    ("Classic", "Cool greys and blue: calm and plain.",
     ["#eceff5", "#ffffff", "#2563d9", "#13865a", "#b26a00", "#161b24"]),
    ("Colorful", "Warm parchment and royal tones. Every tab has its own colour, with a heraldic ribbon under "
                 "the top bar.", ["#ece2cf", "#fffaf1", "#7333a8", "#2458c9", "#1c8049", "#ad5f08", "#b8263a",
                                  "#1e1727"]),
    ("Neon", "A night city: glowing cyan and magenta on near-black, sharp corners, outlined buttons and a lit "
             "tube under the top bar. Always dark.", ["#07060f", "#0f0c1e", "#19e3ff", "#ff2fb4", "#2dff9b",
                                                       "#c08cff", "#ffb22e"]),
]


class _Nav:
    """The Settings sidebar: get() / set(name) like a tab view (older names still work)."""
    ALIASES = {"Downloads": "General", "Auto-sort": "Checks & sorting", "Sorting": "Checks & sorting"}

    def __init__(self, win):
        self.win = win

    def get(self):
        return self.win.current

    def set(self, name):
        self.win.show_section(self.ALIASES.get(name, name))


class SettingsWindow(ctk.CTkToplevel):
    SECTIONS = [("General", "settings"), ("Games", "play"), ("Checks & sorting", "sparkle"), ("Download sites", "download"),
                ("Accounts", "key"), ("Storage", "broom"), ("Appearance", "palette"), ("About", "crest")]

    def __init__(self, app, tab=None):
        super().__init__(app, fg_color=BG)
        self.app = app
        self.title(f"Settings - {APP_NAME}")
        fit_geometry(self, 940, 700, app)
        self.minsize(760, 540)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.cfg = json.loads(json.dumps(app.cfg))
        self.game = app.game()
        self.switch_vars = {}
        self.current = None
        self.tabs = _Nav(self)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        nav = ctk.CTkFrame(self, fg_color=CARD_HI, corner_radius=0, width=214)
        nav.grid(row=0, column=0, rowspan=2, sticky="ns")
        nav.grid_propagate(False)
        ctk.CTkLabel(nav, text="  Settings", text_color=TEXT, font=font(18, "bold"), anchor="w",
                     image=icon("settings", 20), compound="left").pack(fill="x", padx=16, pady=(16, 12))
        self.navbtn = {}
        for name, ic in self.SECTIONS:
            b = ctk.CTkButton(nav, text="  " + name, anchor="w", height=34, corner_radius=8, font=font(12),
                              fg_color="transparent", hover_color=BORDER, text_color=TEXT, image=icon(ic, 16),
                              compound="left", command=lambda n=name: self.show_section(n))
            b.pack(fill="x", padx=8, pady=1)
            self.navbtn[name] = b
        ctk.CTkLabel(nav, text=f"{APP_SHORT} {APP_VERSION}", text_color=MUTED, font=font(10), anchor="w"
                     ).pack(side="bottom", fill="x", padx=16, pady=12)
        self.stack = ctk.CTkFrame(self, fg_color="transparent")
        self.stack.grid(row=0, column=1, sticky="nsew", padx=(14, 14), pady=(10, 0))
        self.stack.grid_columnconfigure(0, weight=1)
        self.stack.grid_rowconfigure(0, weight=1)
        self.pages = {}

        # ---- general
        g0 = self._section("General", "How downloads and new mods are handled.")
        d = self._group(g0, "Downloads")
        self.other_dir = self._field(d, 1, "Other games' mods", self.cfg["other_dir"],
                                     "Mods for a different game than the chosen one are saved here.", browse=True)
        self.skip = ctk.BooleanVar(value=self.cfg["skip_existing"])
        self._switch(d, 2, "Skip mods that are already installed (also copies Steam installed for you)", self.skip)
        self.add_new = ctk.BooleanVar(value=self.cfg.get("add_new_to_playset", True))
        self._switch(d, 3, "Add newly downloaded mods to the active playset", self.add_new)
        self.ask_deps = ctk.BooleanVar(value=self.cfg.get("ask_deps", True))
        self._switch(d, 4, "When a mod needs other Workshop mods I don't have, ask whether to catch them too",
                     self.ask_deps)
        has_view = BrowserBridge.available()
        self.check = ctk.BooleanVar(value=self.cfg["check_window"] and has_view)
        self._switch(d, 5, "When a site shows a 'verify you are human' check, open it in a window so I can tick it",
                     self.check, enabled=has_view)
        self._note(d, 6, "Most checks pass by themselves and the window never shows. When one wants a click, the "
                         "window shows up and that mod waits; the app never ticks it for you. If nobody ticks it, "
                         "the site rests a little (longer each time) and the run goes on; those mods get another try "
                         "at the end." if has_view else
                         "Unavailable: the pywebview package is missing. Rebuild with " +
                         ("build.bat." if IS_WIN else "build_linux.sh."), indent=58)
        self.adblock = ctk.BooleanVar(value=self.cfg.get("check_adblock", True))
        self._switch(d, 7, "Block ads, pop-ups and trackers in the check window", self.adblock, enabled=has_view)

        # ---- games
        gs = self._section("Games", "For each game: where it's installed (Play starts it from there, and the "
                                    "conflict check compares mods with the game's own files) and whether you own it "
                                    "on Steam (Steam only gives Workshop files to owners).")
        self.game_vars, self.owned_vars, self.opt_vars = {}, {}, {}
        games = [n for n, _ in installer.detect_mod_dirs()]
        if app.game() and app.game() not in games:
            games.append(app.game())
        for game in dict.fromkeys(games + list(self.cfg.get("game_dirs", {}))):
            if not game:
                continue
            box = self._group(gs, game)
            cur = self.cfg.get("game_dirs", {}).get(game, "") or app.found_install(game)
            self.game_vars[game] = self._field(box, 1, "Install folder", cur, "", browse=True, find=game)
            var = ctk.BooleanVar(value=self.cfg.get("steam_owned", {}).get(game) is not False)
            self.owned_vars[game] = var
            ctk.CTkSwitch(box, text="I own it on Steam", variable=var, progress_color=ACCENT, text_color=TEXT,
                          font=font(12), command=self._draw_chain).grid(row=2, column=0, sticky="w", padx=12,
                                                                         pady=(2, 4))
            pz = LA.game_info(game).get("kind") == "zomboid"
            hint = ("Added when Play starts the game. Java options (-Xmx8g, -agentlib:zbNative, -javaagent:...) are "
                    "put before \"--\" and game options (-debug, -nosteam...) after it, the way "
                    "ProjectZomboid64.exe expects; type \"--\" yourself to split them your way." if pz else
                    "Added when Play starts the game, e.g. -debug_mode or -continuelastsave.")
            self.opt_vars[game] = self._field(box, 3, "Launch options",
                                              self.cfg.get("launch_options", {}).get(game, ""), hint)
            if LA.game_info(game).get("kind") == G.KIND:
                cg = self.cfg.get("custom_games", {}).get(game, {})
                self._note(box, 4, f"Added by you: Steam app {cg.get('appid', '?')}, mods in {cg.get('mod_dir', '?')}"
                                   + (f", program {cg['exe']}" if cg.get("exe") else
                                      " (Play starts it through Steam, or asks for its program once)") + ".",
                           indent=12)
                row = ctk.CTkFrame(box, fg_color="transparent")
                row.grid(row=5, column=0, sticky="w", padx=12, pady=(2, 10))
                current = game == app.game()
                b = button(row, "Remove this game", lambda g=game, w=row: self._remove_game(g, w), width=150,
                           icon_name="trash", danger=True)
                b.pack(side="left")
                if current:
                    b.configure(state="disabled")
                    ctk.CTkLabel(row, text="Pick another game at the top to remove this one.", text_color=MUTED,
                                 font=font(11)).pack(side="left", padx=8)

        # ---- sorting and conflicts
        so = self._section("Checks & sorting", "When your playset is checked for conflicts, how Auto-sort "
                                               "decides, and the conflicts you've hidden.")
        ck = self._group(so, "Checking your playset")
        self.check_start = ctk.BooleanVar(value=self.cfg.get("check_at_start", False))
        self._switch(ck, 1, "Check the playset every time the app starts", self.check_start)
        self._note(ck, 2, "Off: the app asks before you play, and only when the playset changed since its last check "
                          "(Check now in Conflicts works any time). Each mod is read once; later checks read only new "
                          "or updated mods.", indent=58)
        hrow = ctk.CTkFrame(ck, fg_color="transparent")
        hrow.grid(row=3, column=0, sticky="w", padx=12, pady=(6, 2))
        ctk.CTkLabel(hrow, text="Remember the checks of the last", text_color=TEXT, font=font(12)).pack(side="left")
        self.keep_checks = ctk.CTkOptionMenu(hrow, values=[str(n) for n in CHECK_KEEP_CHOICES], width=80, height=28,
                                             fg_color=CARD, button_color=CARD, button_hover_color=BORDER,
                                             text_color=TEXT, font=font(12, "bold"), dynamic_resizing=False)
        self.keep_checks.set(str(self.cfg.get("check_history", C.DEFAULT_KEEP)))
        self.keep_checks.pack(side="left", padx=6)
        ctk.CTkLabel(hrow, text="playsets", text_color=TEXT, font=font(12)).pack(side="left")
        h = app.history
        self.hist_lbl = ctk.CTkLabel(ck, text=f"{len(h.index)} saved now ({ST.human(h.size())}). Going back to a "
                                              "combination checked before, after testing a mod for example, loads it "
                                              "at once.", text_color=MUTED, font=font(11), anchor="w", justify="left",
                                     wraplength=560)
        self.hist_lbl.grid(row=4, column=0, sticky="w", padx=12)
        button(ck, "Forget saved checks", self._forget_checks, icon_name="trash", width=170).grid(
            row=5, column=0, sticky="w", padx=12, pady=(6, 12))
        a = self._group(so, "Auto-sort")
        self.hints = ctk.BooleanVar(value=self.cfg.get("workshop_hints", True))
        self._switch(a, 1, "Read the mods' Workshop pages for notes like \"load after X\"", self.hints)
        self.older = ctk.BooleanVar(value=self.cfg.get("older_first", False))
        self._switch(a, 2, "Mods made for older game versions load first (so newer ones win the files they share)",
                     self.older)
        self._note(a, 3, "Off by default: a mod made for an older version isn't always worse. Your own rules always "
                         "come first.", indent=58)
        c = self._group(so, "Conflicts")
        n_hidden = sum(len(v) for v in self.cfg.get("hidden_issues", {}).values())
        self.hidden_lbl = ctk.CTkLabel(c, text=f"{n_hidden} conflict{'s' if n_hidden != 1 else ''} hidden",
                                       text_color=TEXT, font=font(12), anchor="w")
        self.hidden_lbl.grid(row=1, column=0, sticky="w", padx=12, pady=(2, 4))
        self.unhide_btn = button(c, "Show them all again", self._unhide_all, icon_name="undo", width=170,
                                 state="normal" if n_hidden else "disabled")
        self.unhide_btn.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 12))

        # ---- download sites
        t = self._section("Download sites", "Each mod tries these sites from top to bottom until one delivers "
                                            "it. Switch sites off to shorten the chain; at least one stays on.")
        self.chain_box = ctk.CTkFrame(t, fg_color="transparent")
        self.chain_box.grid(row=2, column=0, sticky="ew")
        self.chain_box.grid_columnconfigure(0, weight=1)
        self.warn = ctk.CTkLabel(t, text="", text_color=WARN, font=font(12, "bold"), anchor="w")
        self.warn.grid(row=3, column=0, sticky="ew", padx=8)
        button(t, "Reset to default order", self._reset, width=170, icon_name="undo").grid(
            row=4, column=0, sticky="w", padx=4, pady=8)

        # ---- accounts
        ac = self._section("Accounts", "All optional. Without them those steps run anonymously or are skipped.")
        acc = self._group(ac, "Sign-ins and keys")
        self.steam_user = self._field(acc, 1, "Steam account name", self.cfg["steam_user"],
                                      "Your login name (not your e-mail), for games you own on Steam. SteamCMD asks "
                                      "for the password in its own window.")
        self.modio_key = self._field(acc, 2, "mod.io API key", self.cfg["modio_key"],
                                     "Free: mod.io > your account > API access. mod.io is skipped without it.",
                                     secret=True)
        self.github_token = self._field(acc, 3, "GitHub token", self.cfg["github_token"],
                                        "Optional. Raises GitHub's search limit from 10 to 30 a minute.", secret=True)

        # ---- storage
        st = self._section("Storage", "The app keeps pictures, screenshots and Workshop pages so they show up fast. "
                                      "They come back by themselves when needed, so clearing them loses nothing. "
                                      "Your mods, playsets, unfinished downloads, backups and the saved playset checks "
                                      "are never touched.")
        lim = self._group(st, "Offer to clear them above")
        cur_mb = int(self.cfg.get("cleanup_limit_mb", ST.DEFAULT_LIMIT_MB))
        steps = ST.LIMITS_MB
        idx = min(range(len(steps)), key=lambda i: abs(steps[i] - cur_mb))
        row = ctk.CTkFrame(lim, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", padx=12)
        row.grid_columnconfigure(1, weight=1)
        self.limit_lbl = ctk.CTkLabel(row, text=ST.label_mb(steps[idx]), text_color=ACCENT, font=font(14, "bold"),
                                      width=80, anchor="w")
        self.limit_lbl.grid(row=0, column=0, sticky="w")
        self.limit = ctk.CTkSlider(row, from_=0, to=len(steps) - 1, number_of_steps=len(steps) - 1,
                                   button_color=ACCENT, button_hover_color=ACCENT_HI, progress_color=ACCENT,
                                   command=lambda v: self.limit_lbl.configure(text=ST.label_mb(steps[int(round(v))])))
        self.limit.set(idx)
        self.limit.grid(row=0, column=1, sticky="ew")
        self._note(lim, 2, "100 MB to 10 GB. Checked each time the app starts.")
        now = self._group(st, "Right now")
        now.grid_columnconfigure(1, weight=0)
        self.usage = ctk.CTkLabel(now, text="Measuring...", text_color=TEXT, font=font(12), anchor="w",
                                  justify="left")
        self.usage.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        self.clear_btn = button(now, "Clear now", self._clear_storage, icon_name="broom", height=32,
                                state="disabled")
        self.clear_btn.grid(row=1, column=1, padx=12, pady=(0, 12))
        self._cats = []
        app.check_storage(on_done=self._measured)

        # ---- appearance
        ap = self._section("Appearance", "Pick a palette, and light or dark.")
        pg = self._group(ap, "Palette")
        cards = ctk.CTkFrame(pg, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="w", padx=8, pady=(0, 4))
        self.palette = self.cfg.get("palette", "Classic")
        self.pal_cards = {}
        for i, (name, blurb, sw) in enumerate(PALETTE_PREVIEW):
            card_ = ctk.CTkFrame(cards, fg_color=CARD, corner_radius=12, border_width=2, border_color=BORDER,
                                 cursor="hand2")
            card_.grid(row=0, column=i, padx=4, pady=4, sticky="n")
            strip = ctk.CTkFrame(card_, fg_color="transparent")
            strip.pack(anchor="w", padx=12, pady=(12, 6))
            for col in sw:
                ctk.CTkFrame(strip, width=22, height=22, corner_radius=5, fg_color=col, border_width=1,
                             border_color=BORDER).pack(side="left", padx=(0, 4))
            ctk.CTkLabel(card_, text=name, text_color=TEXT, font=font(13, "bold"), anchor="w").pack(anchor="w", padx=12)
            ctk.CTkLabel(card_, text=blurb, text_color=MUTED, font=font(11), anchor="w", justify="left",
                         wraplength=190).pack(anchor="w", padx=12, pady=(0, 12))
            for w in [card_, strip] + list(card_.winfo_children()) + list(strip.winfo_children()):
                w.bind("<Button-1>", lambda e, n=name: self._pick_palette(n), add="+")
            self.pal_cards[name] = card_
        self.pal_note = ctk.CTkLabel(pg, text="", text_color=WARN, font=font(11, "bold"), anchor="w")
        self.pal_note.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 10))
        self._pick_palette(self.palette)
        mg = self._group(ap, "Light or dark")
        self.theme = ctk.CTkSegmentedButton(mg, values=THEMES, font=font(12), selected_color=ACCENT,
                                            selected_hover_color=ACCENT_HI, unselected_color=CARD_HI,
                                            unselected_hover_color=BORDER, text_color=TEXT, fg_color=BORDER)
        self.theme.set("Dark" if NEON else self.cfg.get("theme", "System"))
        if not NEON:                            # Neon is always dark: only the note shows
            self.theme.grid(row=1, column=0, sticky="w", padx=12)
        self._note(mg, 2, "The Neon palette is always dark; light and dark apply to Classic and Colorful." if NEON
                   else "System follows your system's light/dark setting. The moon button in the top bar "
                        "switches too, with Classic and Colorful.")
        lg = self._group(ap, "Layout")
        button(lg, "Reset panel sizes", self._reset_panes, width=150, icon_name="grid").grid(
            row=1, column=0, sticky="w", padx=12)
        self._note(lg, 2, "The dividers between lists and their detail panels can be dragged; this puts them back.")

        # ---- about
        ab = self._section("About", "")
        box = self._group(ab, APP_NAME)
        ctk.CTkLabel(box, text=f"Version {APP_VERSION}  ·  by {AUTHOR}", text_color=MUTED, font=font(12),
                     anchor="w").grid(row=1, column=0, sticky="w", padx=12)
        ctk.CTkLabel(box, text="Find, download and sort mods for Paradox games, see how they conflict, and play.",
                     text_color=TEXT, font=font(12), anchor="w", justify="left", wraplength=560
                     ).grid(row=2, column=0, sticky="w", padx=12, pady=(6, 8))
        brow = ctk.CTkFrame(box, fg_color="transparent")
        brow.grid(row=3, column=0, sticky="w", padx=12, pady=(0, 12))
        button(brow, "What's new", lambda: WhatsNewWindow(app), icon_name="star", width=170).pack(side="left")
        button(brow, "Help", app._open_help, icon_name="help", width=90).pack(side="left", padx=8)
        button(brow, "Open the app folder", lambda: open_folder(APP_DIR), icon_name="folder", width=170
               ).pack(side="left")
        button(brow, "Project page", lambda: webbrowser.open(PROJECT_URL), icon_name="external", width=140
               ).pack(side="left", padx=8)

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=1, column=1, sticky="ew", padx=14, pady=10)
        button(foot, "Save", self._save, primary=True, width=110, height=34, icon_name="check").pack(side="right")
        button(foot, "Cancel", self.destroy, width=90, height=34).pack(side="right", padx=8)
        self._draw_chain()
        self.show_section(_Nav.ALIASES.get(tab, tab) if tab else "General")
        self.after(150, self._grab)

    # ---- layout helpers
    def _section(self, name, sub):
        page = ctk.CTkScrollableFrame(self.stack, fg_color="transparent")
        page.grid(row=0, column=0, sticky="nsew")
        page.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(page, text=name, text_color=TEXT, font=font(20, "bold"), anchor="w"
                     ).grid(row=0, column=0, sticky="w", padx=4, pady=(6, 0))
        if sub:
            ctk.CTkLabel(page, text=sub, text_color=MUTED, font=font(12), anchor="w", justify="left",
                         wraplength=620).grid(row=1, column=0, sticky="ew", padx=4, pady=(2, 8))
        page._next = 2
        self.pages[name] = page
        return page

    def _group(self, page, title):
        box = ctk.CTkFrame(page, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
        box.grid(row=page._next + 10, column=0, sticky="ew", padx=2, pady=5)
        page._next += 1
        box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text=title, text_color=TEXT, font=font(13, "bold"), anchor="w"
                     ).grid(row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(10, 4))
        return box

    def _note(self, parent, row, text, indent=12):
        ctk.CTkLabel(parent, text=text, text_color=MUTED, font=font(10), anchor="w", justify="left",
                     wraplength=560).grid(row=row, column=0, sticky="w", padx=(indent, 12), pady=(0, 10))

    def show_section(self, name):
        name = _Nav.ALIASES.get(name, name)
        if name not in self.pages:
            return
        self.current = name
        page = self.pages[name]
        getattr(page, "_parent_frame", page).tkraise()       # a scrollable frame lives inside an outer frame
        for n, b in self.navbtn.items():
            b.configure(fg_color=ACCENT_SOFT if n == name else "transparent",
                        text_color=ACCENT if n == name else TEXT, font=font(12, "bold" if n == name else "normal"))

    def _pick_palette(self, name):
        self.palette = name
        for n, c in self.pal_cards.items():
            c.configure(border_color=ACCENT if n == name else BORDER)
        self.pal_note.configure(text="" if name == PALETTE else "Takes effect when the app restarts (it offers to "
                                                                 "restart when you save).")

    def _forget_checks(self):
        if not messagebox.askyesno(APP_NAME, "Forget every saved playset check? The next check of each playset "
                                             "runs again (mods read before still aren't read again).", parent=self):
            return
        self.app.history.clear()
        self.app.check_sig = None
        self.app.refresh_check()
        self.hist_lbl.configure(text="0 saved now.")

    def _unhide_all(self):
        self.app.cfg["hidden_issues"] = {}
        self.cfg["hidden_issues"] = {}
        self.app.save()
        self.app.conflicts.render()
        self.app._tab_info()
        self.hidden_lbl.configure(text="0 conflicts hidden")
        self.unhide_btn.configure(state="disabled")

    def _measured(self, cats):
        if not self.winfo_exists():
            return
        self._cats = cats
        if not cats:
            self.usage.configure(text="Nothing cached right now.")
            self.clear_btn.configure(state="disabled")
            return
        lines = [f"{ST.human(ST.total(cats))} in cached files"] + [f"   {what}: {ST.human(n)}" for _, what, _, n in cats]
        self.usage.configure(text="\n".join(lines))
        self.clear_btn.configure(state="normal")

    def _clear_storage(self):
        if self._cats:
            self.clear_btn.configure(state="disabled")
            self.usage.configure(text="Clearing...")
            self.app.clear_storage(self._cats, on_done=lambda freed: self.app.check_storage(on_done=self._measured))

    def _grab(self):
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass

    def _switch(self, parent, row, text, var, enabled=True):
        ctk.CTkSwitch(parent, text=text, variable=var, progress_color=ACCENT, text_color=TEXT if enabled else MUTED,
                      font=font(12), state="normal" if enabled else "disabled"
                      ).grid(row=row, column=0, sticky="w", padx=12, pady=5)

    def _field(self, parent, row, label, value, hint, secret=False, browse=False, find=None):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=0, sticky="ew", padx=12, pady=5)
        box.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(box, text=label, text_color=TEXT, font=font(12), width=150, anchor="w", justify="left",
                     wraplength=145).grid(row=0, column=0, sticky="w")
        var = ctk.StringVar(value=value)
        ctk.CTkEntry(box, textvariable=var, fg_color=BG, border_color=BORDER, text_color=TEXT, height=30,
                     show="*" if secret else "").grid(row=0, column=1, sticky="ew")
        if browse:
            button(box, "", lambda: self._browse_into(var), width=32, icon_name="folder").grid(row=0, column=2, padx=(6, 0))
        if find:
            button(box, "Find", lambda: self._find(find, var), width=56, icon_name="search").grid(row=0, column=3, padx=(6, 0))
        if hint:
            ctk.CTkLabel(box, text=hint, text_color=MUTED, font=font(10), anchor="w", justify="left",
                         wraplength=480).grid(row=1, column=1, sticky="w")
        return var

    def _browse_into(self, var):
        d = filedialog.askdirectory(parent=self, initialdir=var.get() or APP_DIR)
        if d:
            var.set(os.path.normpath(d))

    def _find(self, game, var):
        found = LA.find_installs(game)
        if found:
            var.set(found[0])
        else:
            messagebox.showinfo(APP_NAME, f"{game} wasn't found in Steam's or GOG's records. Use the folder button "
                                          "to pick its install folder.", parent=self)

    def _steam_on(self):
        """The Steam row's switch: on for the current game when it's switched on and owned there."""
        owned = self.owned_vars.get(self.game)
        own = owned.get() if owned is not None else self.cfg.get("steam_owned", {}).get(self.game) is not False
        return self.cfg["enabled"].get("steam", True) and own

    def _effective(self, key):
        return self._steam_on() if key == "steam" else self.cfg["enabled"][key]

    def _remove_game(self, game, row):
        """Forget a game you added (its mods stay in their folder). Takes effect on Save."""
        if not messagebox.askyesno(APP_NAME, f"Remove {game} from the app?\n\nIts mods stay in their folder; "
                                             "you can add the game again any time.", parent=self):
            return
        self.removed_games = getattr(self, "removed_games", []) + [game]
        for w in row.winfo_children():
            w.destroy()
        ctk.CTkLabel(row, text="Removed when you press Save.", text_color=WARN, font=font(12)).pack(side="left")

    def _draw_chain(self):
        for w in self.chain_box.winfo_children():
            w.destroy()
        n_on = sum(1 for k in self.cfg["order"] if self._effective(k))
        pos = 0
        for i, key in enumerate(self.cfg["order"]):
            src = S.SOURCE_BY_KEY[key]
            on = self._effective(key)
            if on:
                pos += 1
            row = ctk.CTkFrame(self.chain_box, fg_color=CARD_HI if on else BG, corner_radius=10,
                               border_width=1, border_color=BORDER)
            row.grid(row=i, column=0, sticky="ew", padx=4, pady=3)
            row.grid_columnconfigure(2, weight=1)
            ctk.CTkLabel(row, text=str(pos) if on else "-", width=26, text_color=TEXT if on else MUTED,
                         font=font(14, "bold")).grid(row=0, column=0, rowspan=2, padx=(8, 2))
            var = ctk.BooleanVar(value=on)
            self.switch_vars[key] = var
            ctk.CTkSwitch(row, text="", width=46, variable=var, progress_color=ACCENT,
                          command=lambda k=key, v=var: self._toggle(k, v)).grid(row=0, column=1, rowspan=2, padx=(4, 6))
            head = ctk.CTkFrame(row, fg_color="transparent")
            head.grid(row=0, column=2, sticky="ew", pady=(8, 0))
            ctk.CTkLabel(head, text=src.name, text_color=TEXT if on else MUTED, font=font(13, "bold")).pack(side="left")
            ctk.CTkLabel(head, text=src.kind, height=18, corner_radius=9, fg_color=BG if on else CARD,
                         text_color=KIND_COLOR.get(src.kind, MUTED), font=font(9, "bold")).pack(side="left", padx=8, ipadx=4)
            if src.needs and on and not self.cfg.get(src.needs):
                ctk.CTkLabel(head, text="needs a key (Accounts)", text_color=WARN, font=font(10)).pack(side="left")
            blurb = src.blurb
            if key == "steam" and self.game:
                blurb += (f"  On for {self.game}: you own it on Steam." if on else
                          f"  Off for {self.game}: you said you don't own it on Steam (Games)."
                          if self.cfg["enabled"].get("steam", True) else "")
            ctk.CTkLabel(row, text=blurb, text_color=MUTED, font=font(11), anchor="w", justify="left",
                         wraplength=470).grid(row=1, column=2, sticky="ew", pady=(0, 8))
            arrows = ctk.CTkFrame(row, fg_color="transparent")
            arrows.grid(row=0, column=3, rowspan=2, padx=8)
            button(arrows, "", lambda j=i: self._move(j, -1), width=30, height=24, icon_name="up", icon_size=13,
                   state="normal" if i > 0 else "disabled").pack(pady=1)
            button(arrows, "", lambda j=i: self._move(j, 1), width=30, height=24, icon_name="down", icon_size=13,
                   state="normal" if i < len(self.cfg["order"]) - 1 else "disabled").pack(pady=1)
        self.warn.configure(text="Only one site is on, so it can't be switched off." if n_on == 1 else "")

    def _toggle(self, key, var):
        on_now = sum(1 for k in self.cfg["order"] if self._effective(k))
        if not var.get() and on_now <= 1:
            var.set(True)
            self.warn.configure(text="At least one site has to stay on.")
            self.bell()
            return
        if key == "steam" and self.game:
            if var.get():
                self.cfg["enabled"]["steam"] = True
            if self.game in self.owned_vars:
                self.owned_vars[self.game].set(bool(var.get()))
            self.cfg.setdefault("steam_owned", {})[self.game] = bool(var.get())
        else:
            self.cfg["enabled"][key] = bool(var.get())
        self._draw_chain()

    def _move(self, i, d):
        o = self.cfg["order"]
        j = i + d
        if 0 <= j < len(o):
            o[i], o[j] = o[j], o[i]
            self._draw_chain()

    def _reset(self):
        self.cfg["order"] = list(S.DEFAULT_ORDER)
        self._draw_chain()

    def _reset_panes(self):
        self.app.cfg["panes"] = {}
        self.app.save()
        messagebox.showinfo(APP_NAME, "Panel sizes are reset. They're used the next time the app starts.", parent=self)

    def _save(self):
        dirs = {}
        for game, var in self.game_vars.items():
            v = var.get().strip()
            if v and not LA.looks_like_install(game, v):
                messagebox.showwarning(APP_NAME, f"{v}\ndoesn't look like a {game} install (no launcher settings "
                                                 "or game program found there).", parent=self)
                return
            if v:
                dirs[game] = os.path.normpath(v)
        owned = dict(self.cfg.get("steam_owned", {}))
        for game, var in self.owned_vars.items():
            owned[game] = bool(var.get())
        for gone in getattr(self, "removed_games", ()):
            self.cfg.setdefault("custom_games", {}).pop(gone, None)
        opts = dict(self.cfg.get("launch_options", {}))
        for game, var in self.opt_vars.items():
            v = " ".join(var.get().split())
            if v:
                opts[game] = v
            else:
                opts.pop(game, None)
        self.cfg["launch_options"] = opts
        if not any(steam_allowed(dict(self.cfg, steam_owned=owned), self.game) if k == "steam" else
                   self.cfg["enabled"][k] for k in self.cfg["order"]):
            messagebox.showwarning(APP_NAME, "Every download site is off for this game. Switch at least one on.",
                                   parent=self)
            return
        self.cfg.update(steam_user=self.steam_user.get().strip(), modio_key=self.modio_key.get().strip(),
                        github_token=self.github_token.get().strip(), skip_existing=bool(self.skip.get()),
                        check_window=bool(self.check.get()), check_adblock=bool(self.adblock.get()), theme=self.cfg.get("theme", "System") if NEON else self.theme.get(), palette=self.palette,
                        other_dir=self.other_dir.get().strip() or DEFAULTS["other_dir"],
                        add_new_to_playset=bool(self.add_new.get()), workshop_hints=bool(self.hints.get()),
                        older_first=bool(self.older.get()), game_dirs=dirs, steam_owned=owned, ask_deps=bool(self.ask_deps.get()),
                        cleanup_limit_mb=ST.LIMITS_MB[int(round(self.limit.get()))],
                        check_at_start=bool(self.check_start.get()), check_history=int(self.keep_checks.get()))
        self.app.apply_settings(self.cfg)
        self.destroy()
        if self.palette != PALETTE:
            self.app.after(100, self.app.offer_restart)


# ================================================================== what's new
class WhatsNewWindow(ctk.CTkToplevel):
    """What changed in this version, shown once after updating (and from Settings > About)."""

    def __init__(self, app):
        super().__init__(app, fg_color=BG)
        self.app = app
        self.title(f"What's new - {APP_NAME}")
        fit_geometry(self, 760, 680, app)
        self.minsize(560, 420)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0)
        head.grid(row=0, column=0, sticky="ew")
        try:
            self._logo = ctk_image(appicon.render(96), (44, 44))
            ctk.CTkLabel(head, text="", image=self._logo).pack(side="left", padx=(20, 12), pady=14)
        except Exception:
            pass
        txt = ctk.CTkFrame(head, fg_color="transparent")
        txt.pack(side="left", pady=14)
        ctk.CTkLabel(txt, text=f"What's new in {APP_VERSION}", text_color=TEXT, font=font(22, "bold"), anchor="w"
                     ).pack(anchor="w")
        ctk.CTkLabel(txt, text=HT.WHATS_NEW_INTRO, text_color=MUTED, font=font(12), anchor="w", justify="left",
                     wraplength=560).pack(anchor="w")
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=12, pady=(10, 0))
        body.grid_columnconfigure(0, weight=1)
        for r, (title, ic, lines) in enumerate(HT.WHATS_NEW):
            strong = tab_colors(title)[0]
            c = ctk.CTkFrame(body, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
            c.grid(row=r, column=0, sticky="ew", padx=4, pady=5)
            c.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(c, text="  " + title, image=icon(ic, 18, strong), compound="left", text_color=TEXT,
                         font=font(14, "bold"), anchor="w").grid(row=0, column=0, columnspan=2, sticky="w",
                                                                 padx=12, pady=(10, 4))
            for n, line in enumerate(lines, 1):
                ctk.CTkLabel(c, text="•", text_color=strong, font=font(15, "bold"), width=18, height=20, anchor="n"
                             ).grid(row=n, column=0, sticky="n", padx=(16, 4), pady=1)
                ctk.CTkLabel(c, text=line, text_color=TEXT, font=font(12), anchor="w", justify="left",
                             wraplength=600).grid(row=n, column=1, sticky="w", padx=(0, 12),
                                                  pady=(1, 10 if n == len(lines) else 1))
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=2, column=0, sticky="ew", padx=16, pady=10)
        button(foot, "Close", self.destroy, primary=True, width=100, height=34).pack(side="right")
        button(foot, "Open Help", lambda: (self.destroy(), app._open_help()), icon_name="help", width=120,
               height=34).pack(side="right", padx=8)
        if PALETTE == "Classic":
            button(foot, "Try the Colorful palette", self._try_colorful, icon_name="palette", width=200,
                   height=34).pack(side="left")
        self.after(100, self.lift)

    def _try_colorful(self):
        self.destroy()
        self.app._open_settings("Appearance")


# ================================================================== help window
class HelpWindow(ctk.CTkToplevel):
    """Topics on the left, one topic shown at a time on the right."""

    def __init__(self, app, topic=None):
        super().__init__(app, fg_color=BG)
        self.title(f"Help - {APP_NAME}")
        fit_geometry(self, 940, 720, app)
        self.minsize(720, 480)
        self.transient(app)
        appicon.apply(self, APP_DIR)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        nav = ctk.CTkFrame(self, fg_color=CARD_HI, corner_radius=0, width=220)
        nav.grid(row=0, column=0, rowspan=2, sticky="ns")
        nav.grid_propagate(False)
        ctk.CTkLabel(nav, text="  Help", text_color=TEXT, font=font(18, "bold"), anchor="w", image=icon("help", 20),
                     compound="left").pack(fill="x", padx=16, pady=(16, 0))
        ctk.CTkLabel(nav, text=f"{APP_SHORT} {APP_VERSION}\nby {AUTHOR}", text_color=MUTED, font=font(11), anchor="w",
                     justify="left").pack(fill="x", padx=16, pady=(2, 10))
        self.navbtn = {}
        # the topics scroll when the window is too short for all of them
        topics = ctk.CTkScrollableFrame(nav, fg_color="transparent", corner_radius=0)
        topics.pack(fill="both", expand=True, padx=(0, 2), pady=(0, 8))
        self.topics = topics
        for title, _ in HT.TOPICS:
            b = ctk.CTkButton(topics, text=title, anchor="w", height=30, corner_radius=8, font=font(12),
                              fg_color="transparent", hover_color=BORDER, text_color=TEXT,
                              command=lambda t=title: self.show(t))
            b.pack(fill="x", padx=(4, 2), pady=1)
            self.navbtn[title] = b
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.grid(row=0, column=1, sticky="nsew", padx=(8, 8), pady=(8, 0))
        self.body.grid_columnconfigure(0, weight=1)
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=1, column=1, sticky="ew", padx=8, pady=8)
        self.prev_b = button(foot, "Previous", lambda: self.step(-1), width=110, icon_name="left")
        self.prev_b.pack(side="left", padx=6)
        self.next_b = button(foot, "Next", lambda: self.step(1), width=110, icon_name="right")
        self.next_b.pack(side="left")
        button(foot, "Close", self.destroy, primary=True, width=100, height=32).pack(side="right", padx=6)
        self.current = None
        self._wrap, self._job = 0, None
        self.body.bind("<Configure>", self._resized, add="+")
        self.show(topic if topic in self.navbtn else HT.TOPICS[0][0])

    def _resized(self, e):
        w = max(360, units(e.width) - 60)
        if abs(w - self._wrap) > 30 and self.current:
            self._wrap = w
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(150, lambda: self.show(self.current, keep_scroll=True))

    def _nav_into_view(self, title):
        """Scroll the topic list so the open topic's button shows (Previous / Next, or opened at a topic)."""
        try:
            b = self.navbtn[title]
            cv = self.topics._parent_canvas
            total = max(1, b.master.winfo_height())
            top, bot = cv.yview()
            y0, y1 = b.winfo_y() / total, (b.winfo_y() + b.winfo_height()) / total
            if y0 < top:
                cv.yview_moveto(y0)
            elif y1 > bot:
                cv.yview_moveto(max(0.0, y1 - (bot - top)))
        except Exception:
            pass

    def step(self, d):
        names = [t for t, _ in HT.TOPICS]
        i = names.index(self.current) + d
        if 0 <= i < len(names):
            self.show(names[i])

    def show(self, title, keep_scroll=False):
        self.current = title
        for t, b in self.navbtn.items():
            b.configure(fg_color=ACCENT_FILL if t == title else "transparent",
                        text_color=WHITE if t == title else TEXT)
        self.after_idle(lambda: self._nav_into_view(title))
        for w in self.body.winfo_children():
            w.destroy()
        names = [t for t, _ in HT.TOPICS]
        i = names.index(title)
        self.prev_b.configure(state="normal" if i > 0 else "disabled")
        self.next_b.configure(state="normal" if i < len(names) - 1 else "disabled")
        blocks = dict(HT.TOPICS)[title]
        wrap = self._wrap or 640
        row = 0

        def put(w, py=(0, 8), px=14):
            nonlocal row
            w.grid(row=row, column=0, sticky="ew", padx=px, pady=py)
            row += 1

        put(ctk.CTkLabel(self.body, text=title, text_color=TEXT, font=font(22, "bold"), anchor="w"), (10, 10))
        for kind, val in blocks:
            if kind == "p":
                put(ctk.CTkLabel(self.body, text=val, text_color=TEXT, font=font(13), anchor="w", justify="left",
                                 wraplength=wrap))
            elif kind == "h":
                put(ctk.CTkLabel(self.body, text=val, text_color=TEXT, font=font(15, "bold"), anchor="w"), (8, 4))
            elif kind in ("steps", "bullets"):
                box = ctk.CTkFrame(self.body, fg_color="transparent")
                box.grid_columnconfigure(1, weight=1)
                for n, line in enumerate(val, 1):
                    mark = f"{n}." if kind == "steps" else "•"
                    ctk.CTkLabel(box, text=mark, text_color=ACCENT, font=font(13, "bold"), width=22, anchor="ne"
                                 ).grid(row=n, column=0, sticky="ne", padx=(0, 6), pady=2)
                    ctk.CTkLabel(box, text=line, text_color=TEXT, font=font(13), anchor="w", justify="left",
                                 wraplength=wrap - 30).grid(row=n, column=1, sticky="w", pady=2)
                put(box)
            elif kind == "tip":
                c = card(self.body)
                ctk.CTkLabel(c, text="  " + val, image=icon("info", 18, ACCENT), compound="left", text_color=TEXT,
                             font=font(12), anchor="w", justify="left", wraplength=wrap - 50
                             ).pack(fill="x", padx=12, pady=10)
                put(c, (4, 10))
            elif kind in ("roles", "roles_pz"):
                box = ctk.CTkFrame(self.body, fg_color="transparent")
                box.grid_columnconfigure(1, weight=1)
                for n, (role, line) in enumerate(HT.role_lines(kind == "roles_pz")):
                    img = ctk_image(icons.badge(role, 40), (20, 20)) if icons.available() else None
                    ctk.CTkLabel(box, text="" if img else role.glyph, image=img, width=24
                                 ).grid(row=n, column=0, sticky="nw", padx=(0, 8), pady=3)
                    ctk.CTkLabel(box, text=line, text_color=TEXT, font=font(13), anchor="w", justify="left",
                                 wraplength=wrap - 40).grid(row=n, column=1, sticky="w", pady=3)
                put(box)
        if not keep_scroll:
            try:
                self.body._parent_canvas.yview_moveto(0)
            except Exception:
                pass


# ================================================================== main window
class App(ctk.CTk):
    def __init__(self):
        cfg = load_settings()
        ctk.set_appearance_mode("Dark" if NEON else cfg.get("theme", "System"))  # before the window: no flash
        super().__init__(fg_color=BG, className="ParadoxicalLauncher")  # Linux menus
        self.withdraw()                        # shown once everything is ready (the loading screen covers it)
        set_root(self)
        self.cfg = cfg
        G.register(cfg.get("custom_games", {}))                 # the games you added (before anything asks)
        COLUMNS["cfg"], COLUMNS["save"] = cfg.setdefault("columns", {}), self.save   # dragged column widths
        self._prerender = False
        self.splash = Splash(self)
        self.splash.step("Preparing the interface...", 0.04)
        appicon.apply(self, APP_DIR)
        self.title(f"{APP_NAME} {APP_VERSION}")
        if cfg.get("geometry"):
            self.geometry(cfg["geometry"])
        else:
            fit_geometry(self, 1440, 900)
        sw, sh = units(self.winfo_screenwidth()), units(self.winfo_screenheight())
        self.minsize(int(min(920, sw * 0.9)), int(min(600, sh * 0.82)))
        self.report_callback_exception = self._tk_error
        self.registry_file, self.updates_file, self.work_dir = REGISTRY_FILE, UPDATES_FILE, WORK_DIR
        self.profiles = Profiles(PROFILES_FILE)
        self.q = queue.Queue()
        self.engine = None
        self.update_run = None          # {workshop id: [old copies]} while an update run is going
        self.pending = None             # saved queue of an unfinished run
        self.up_next = []               # workshop ids caught while a run was going: they start after it
        self.dl_state = {}              # workshop id -> (state, progress) of the current / last run
        self.run_total, self.run_done = 0, 0
        self.mods, self.mods_loaded, self.scan_token, self.scan_error = [], False, 0, ""
        self.updates, self.checked_at = {}, 0
        self.to_add = []                # freshly installed mods waiting for the next scan to join the playset
        self.analysis, self.analyzing, self.an_sig, self.an_token = None, False, None, 0
        self.an_progress = ""
        # playset checks: each mod's facts are kept once (FactStore), each checked playset's result too
        self.facts_store = A.FactStore(os.path.join(WORK_DIR, "facts"))
        self.pz_store = PZ.FactStore(os.path.join(WORK_DIR, "pzfacts"))   # Project Zomboid mods' facts
        self.g_store = GA.Store(os.path.join(WORK_DIR, "gfacts"))         # added games' mods' file hashes
        self.history = C.CheckHistory(os.path.join(WORK_DIR, "checks"), cfg.get("check_history", C.DEFAULT_KEEP))
        self.check_sig, self.checking, self.check_stop, self.overlay = None, False, None, None
        self._check_after = None
        self._pc_memo = None
        self._boot_check = False
        self.known_roles = {}
        try:
            with open(ROLES_FILE, "rb") as fh:
                self.known_roles = legacy.load(fh)
        except Exception:
            self.known_roles = {}
        modscan.load_hashes(HASHES_FILE)
        try:                                   # the old all-mods check (2.1 and before): replaced by the above
            os.remove(os.path.join(WORK_DIR, "analysis_cache.pkl"))
        except OSError:
            pass
        self._thumbs, self._wids, self._reg_cache = {}, None, None
        # workshop id -> title, waiting to be caught (kept on disk); collections keep their mods together:
        # collection id -> {"title", "members": [ids in catch_list]}
        self.catch_list, self.catch_groups = load_catch_list()
        self.dep_check = set()          # workshop ids whose required mods are being looked up
        self.link_check = set()         # pasted links whose names (or collection contents) are being looked up
        self.thumbs_dir = os.path.join(WORK_DIR, "thumbs")
        self.shots_dir = os.path.join(WORK_DIR, "shots")        # full-size screenshots (picture viewer)
        self._installs = {}
        self._last_error = 0
        self._browse_dirty_status = False
        self.settings_win = self.help_win = None
        self.bridge = BrowserBridge(on_event=lambda e: self.q.put(("bridge", e)), title=f"Site check - {APP_NAME}",
                                    adblock=self.cfg.get("check_adblock", True)) if BrowserBridge.available() else None
        style_trees(self)
        self._build()
        try:
            ctk.AppearanceModeTracker.add(lambda mode: self.after(10, self._restyle), self)
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Configure>", self._on_configure, add="+")
        self.after(100, self._drain)
        self._first_run = not self.cfg.get("welcome_done")
        if self.cfg.get("welcome_done"):
            self.after(30, self._boot)
        else:
            self.splash.withdraw()
            self.after(100, lambda: WelcomeWindow(self, self._welcomed))

    # ================================================================ layout
    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        appbar = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0)
        appbar.grid(row=0, column=0, sticky="ew")
        appbar.grid_columnconfigure(0, weight=1)
        if COLORFUL or NEON:
            self.ribbon = Ribbon(self)
            self.ribbon.grid(row=1, column=0, sticky="ew")
        else:
            self.ribbon = None
            ctk.CTkFrame(self, fg_color=SHADOW, height=1, corner_radius=0).grid(row=1, column=0, sticky="ew")
        head = ctk.CTkFrame(appbar, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(12, 0))
        head.grid_columnconfigure(1, weight=1)
        brand = ctk.CTkFrame(head, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w")
        try:
            self._logo = ctk_image(appicon.render(128), (40, 40))
            ctk.CTkLabel(brand, text="", image=self._logo).pack(side="left", padx=(0, 8))
        except Exception:
            pass
        self.name_lbl = ctk.CTkLabel(brand, text=brand_name(APP_NAME), text_color=ACCENT if NEON else TEXT,
                                     font=font(19, "bold"))
        self.name_lbl.pack(side="left")
        self.ver_chip = ctk.CTkLabel(brand, text=APP_VERSION, text_color=MUTED, font=font(10, "bold"), fg_color=CARD,
                                     corner_radius=8, height=20, width=34)
        self.ver_chip.pack(side="left", padx=(8, 0), pady=(4, 0))

        ctl = ctk.CTkFrame(head, fg_color="transparent")
        ctl.grid(row=0, column=2, sticky="e")
        self.ctl = ctl
        self.ctl_labels = []

        def lbl(text, col, padx):
            w = ctk.CTkLabel(ctl, text=text, text_color=MUTED, font=font(11))
            w.grid(row=0, column=col, padx=padx)
            self.ctl_labels.append(w)
        lbl("Game", 0, (0, 4))
        self.detected = installer.detect_mod_dirs()
        self.game_menu = ctk.CTkOptionMenu(ctl, values=[OTHER_FOLDER], width=190, height=32, fg_color=CARD_HI,
                                           button_color=CARD_HI, button_hover_color=BORDER, text_color=TEXT,
                                           font=font(12, "bold"), dropdown_font=font(12), dynamic_resizing=False,
                                           command=self._pick_game, corner_radius=9)
        self.game_menu.grid(row=0, column=1)
        lbl("Version", 2, (10, 4))
        self.version_box = ctk.CTkComboBox(ctl, values=[""], width=88, height=32, fg_color=CARD_HI,
                                           border_color=BORDER, button_color=CARD_HI, button_hover_color=BORDER,
                                           text_color=TEXT, dropdown_fg_color=CARD, dropdown_text_color=TEXT,
                                           font=font(12), corner_radius=9, dropdown_font=font(12),
                                           command=lambda v: self._version_changed())
        self.version_box.grid(row=0, column=3, padx=(6, 0))
        self.version_box._entry.bind("<Return>", lambda e: self._version_changed())
        self.version_box._entry.bind("<FocusOut>", lambda e: self._version_changed())
        lbl("Playset", 4, (12, 4))
        self.profile_menu = ctk.CTkOptionMenu(ctl, values=["-"], width=180, height=32, fg_color=CARD_HI,
                                              button_color=CARD_HI, button_hover_color=BORDER, text_color=TEXT,
                                              font=font(12), dropdown_font=font(12), dynamic_resizing=False,
                                              command=self.set_active_profile, corner_radius=9)
        self.profile_menu.grid(row=0, column=5, padx=(6, 0))
        Tooltip(self.game_menu, "The game whose mods you're working on")
        Tooltip(self.version_box, "The game version you play: mods made for another one get a quiet note")
        Tooltip(self.profile_menu, "The playset Play starts the game with")
        self.play_btn = ctk.CTkButton(ctl, text="Play", width=96, height=34, corner_radius=9, fg_color=PLAY,
                                      hover_color=PLAY_HI, text_color=ON_PLAY, font=font(13, "bold"), command=self.play,
                                      image=icon("play", 15, ON_PLAY), compound="left")
        self.play_btn.grid(row=0, column=6, padx=(10, 0))
        self.play_more = ctk.CTkButton(ctl, text="", width=28, height=34, corner_radius=9, fg_color=PLAY,
                                       hover_color=PLAY_HI, command=self._play_menu, image=icon("down", 14, ON_PLAY))
        self.play_more.grid(row=0, column=7, padx=(2, 12))
        Tooltip(self.play_btn, "Start the game with this playset")
        Tooltip(self.play_more, "More: continue the last save, debug mode, open folders and the error log")
        # tools that work from every tab: look through the mod folder again, ask the Workshop for updates,
        # check the playset for conflicts. Solid and labelled like Play; on a narrow window only the icons stay.
        self.tools = {}
        for col, (name, text, ic, tip, cmd) in enumerate((
                ("scan", "Rescan", "scan", "Rescan: read the mod folder again (new, changed or removed mods)",
                 self.rescan),
                ("updates", "Updates", "update", "Check updates: ask the Workshop which of your mods have a newer "
                                                 "version", self.check_updates),
                ("check", "Check", "conflicts", "Check: look through the playset for conflicts, missing "
                                                "requirements and load-order problems (the Conflicts tab shows "
                                                "what it finds)", self.check_now))):
            fill, hover, ink = TOOL_BTN[name]
            b = ctk.CTkButton(ctl, text=text, width=96, height=34, corner_radius=9, fg_color=fill, hover_color=hover,
                              text_color=ink, text_color_disabled=FAINT, font=font(13, "bold"), border_width=0,
                              image=icon(ic, 15, ink), compound="left", command=cmd)
            b.grid(row=0, column=8 + col, padx=(0 if col else 6, 4))
            Tooltip(b, tip)
            self.tools[name] = (b, ic, text)
        ctk.CTkFrame(ctl, width=1, height=22, fg_color=BORDER).grid(row=0, column=11, padx=(4, 8))
        self.theme_btn = button(ctl, "", self._toggle_theme, width=34, height=32, icon_name="moon",
                                tip="Light / dark look")
        if not NEON:                            # Neon is always dark
            self.theme_btn.grid(row=0, column=12, padx=(0, 4))
        button(ctl, "", self._open_help, width=34, height=32, icon_name="help",
               tip="Help: how every part of the app works").grid(row=0, column=13, padx=(0, 4))
        self.settings_btn = button(ctl, "Settings", self._open_settings, width=104, height=32, icon_name="settings",
                                   tip="Settings: download sites, accounts, games, look")
        self.settings_btn.grid(row=0, column=14)

        bar = ctk.CTkFrame(appbar, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=12, pady=(8, 0))
        bar.grid_columnconfigure(1, weight=1)
        self.tabs = TabBar(bar, TABS, self.show_tab, TAB_ICONS)
        self.tabs.grid(row=0, column=0, sticky="w")
        self.run_lbl = ctk.CTkLabel(bar, text="", text_color=MUTED, font=font(11), anchor="e")
        self.run_lbl.grid(row=0, column=1, sticky="e", padx=(8, 8))
        self.run_bar = ctk.CTkProgressBar(bar, width=140, height=6, corner_radius=3, fg_color=CARD_HI,
                                          progress_color=ACCENT)
        self.run_bar.grid(row=0, column=2, sticky="e", padx=(0, 6))
        self.run_bar.grid_remove()
        self.banner = Notifier(self)            # pop-up notifications, bottom left, over the pages

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=3, column=0, sticky="nsew", padx=18, pady=(12, 12))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self.splash.step("Building the Browse tab...", 0.08)
        self.browse = BrowsePage(body, self)
        self.splash.step("Building the Catch tab...", 0.11)
        self.catch = CatchPage(body, self)
        self.splash.step("Building the Library tab...", 0.14)
        self.library = LibraryPage(body, self)
        self.splash.step("Building the Playsets tab...", 0.17)
        self.playsets = PlaysetsPage(body, self)
        self.splash.step("Building the Conflicts tab...", 0.20)
        self.conflicts = ConflictsPage(body, self)
        self.crashes = CrashPage(body, self)
        self.dlc = DlcPage(body, self)
        self.pages = {"Browse": self.browse, "Catch": self.catch, "Library": self.library, "Playsets": self.playsets,
                      "DLC": self.dlc, "Conflicts": self.conflicts, "Crashes": self.crashes}
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")

        ctk.CTkFrame(self, fg_color=SHADOW, height=1, corner_radius=0).grid(row=4, column=0, sticky="ew")
        status = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0, height=28)
        status.grid(row=5, column=0, sticky="ew")
        status.grid_columnconfigure(1, weight=1)
        self.status_dot = ctk.CTkFrame(status, width=10, height=10, corner_radius=5, fg_color=OK)
        self.status_dot.grid(row=0, column=0, padx=(20, 8), pady=7)
        self.status_left = ctk.CTkLabel(status, text="", text_color=MUTED, font=font(11), anchor="w")
        self.status_left.grid(row=0, column=1, sticky="w")
        self.status_right = ctk.CTkLabel(status, text="", text_color=MUTED, font=font(11), anchor="e")
        self.status_right.grid(row=0, column=2, sticky="e", padx=(8, 20))
        self._fill_games()
        self._fill_versions()
        self._theme_label()
        self._game_tabs()
        self.show_tab(self.cfg.get("tab", "Browse"))
        self._compact = None
        self.after(60, lambda: self._responsive(self.winfo_width()))

    # ---- the header adapts to the window width
    def _on_configure(self, e):
        if e.widget is self and hasattr(self, "ctl"):
            self._responsive(e.width)

    def _apply_level(self, level):
        for w in self.ctl_labels:
            w.grid() if level == 0 else w.grid_remove()
        self.name_lbl.configure(text=brand_name(APP_NAME if level < 2 else APP_SHORT),
                                font=font(19 if level < 2 else 17, "bold"))
        self.name_lbl.pack(side="left") if level < 3 else self.name_lbl.pack_forget()   # 3+: the logo alone
        self.ver_chip.pack(side="left", padx=(8, 0), pady=(4, 0)) if level < 2 else self.ver_chip.pack_forget()
        self.settings_btn.configure(text="Settings" if level <= 1 else "", width=104 if level <= 1 else 34)
        self._tools_compact(level >= 4)
        self.game_menu.configure(width=190 if level < 2 else 178)
        self.profile_menu.configure(width=180 if level < 2 else 150)

    def _responsive(self, width):
        """The header folds its labels, then shortens the name, so it always fits the window."""
        if width < 200:
            return
        if not getattr(self, "_need", None):
            self._need = {}
            for level in (0, 1, 2, 3, 4):
                self._apply_level(level)              # 4, the narrowest: the tools keep only their icons
                self.update_idletasks()
                self._need[level] = self.name_lbl.master.winfo_reqwidth() + self.ctl.winfo_reqwidth() + px(52)
            self._compact = None
        level = next((lv for lv in (0, 1, 2, 3) if self._need[lv] <= width), 4)
        if level == self._compact:
            return
        self._compact = level
        self._apply_level(level)

    def visible(self, name):
        return self._prerender or self.tabs.get() == name

    def show_tab(self, name):
        if name == "DLC" and not self.has_dlc():
            name = "Library"
        if name == "Crashes":
            self.banner.hide("crash")             # the notice led here (or you came yourself)
        self.tabs.set(name)
        if self.ribbon is not None:
            self.ribbon.set_tab(name)
        page = self.pages[name]
        page.tkraise()
        if hasattr(page, "on_show"):
            page.on_show()
        if self.cfg.get("tab") != name:
            self.cfg["tab"] = name
            self.save()

    def _restyle(self):
        style_trees(self)
        for t in (self.catch.queue, self.catch.clist, self.library.table, self.playsets.order, self.playsets.extra,
                  self.playsets.plist, self.conflicts.table):
            t.restyle()
        for s in Split.instances:
            s.restyle()
        for page in (self.library, self.playsets):
            page.dp.restyle()
        self.conflicts.dp.restyle()
        self.crashes.restyle()
        self.browse.restyle()
        if self.library.view == "Panels":         # the cards' blank squares follow the theme
            self.library.render()
        self._theme_label()

    def tool_busy(self, name, busy):
        """A top-bar tool is working (or can't run right now): it greys out until it's free again."""
        b, ic, text = self.tools[name]
        fill, hover, ink = TOOL_BTN[name]
        b.configure(state="disabled" if busy else "normal", fg_color=MUTED_SOFT if busy else fill,
                    image=icon(ic, 15, FAINT if busy else ink))

    def _tools_compact(self, compact):
        for name, (b, ic, text) in self.tools.items():
            b.configure(text="" if compact else text, width=38 if compact else 96)

    def check_now(self):
        """The Check button: check the active playset for conflicts now and show what it found."""
        if self.checking:
            return
        sig, mods = self.playset_check()
        if sig is None:
            self.toast("Nothing to check: no mods are on in this playset." if self.mods_loaded else
                       "The mods are still being read.", color=MUTED)
            return
        self.run_check(then=lambda: self.show_tab("Conflicts"))

    def check_updates(self):
        if not self.mods:
            self.toast("No mods to check yet.", color=MUTED)
            return
        self.library.check_updates()

    # ================================================================ errors never stop the app
    def _tk_error(self, exc, val, tb):
        self._report("".join(traceback.format_exception(exc, val, tb)), val)

    def _report(self, text, val=None):
        error_log(APP_DIR, text)
        try:
            self.catch.log("Unexpected error: " + str(val or text.strip().splitlines()[-1]))
        except Exception:
            pass
        if time.time() - self._last_error > 8:
            self._last_error = time.time()
            try:
                self.banner.show(f"{WARN_ICON}  Something went wrong ({val or 'see the log'}). The app carries on; "
                                 "details are in .work\\errors.log.", kind="error", color=ERR,
                                 actions=[("Close", lambda: self.banner.hide("error"))])
            except Exception:
                pass

    # ================================================================ helpers used by the pages
    def save(self):
        save_settings(self.cfg)

    def log(self, msg):
        self.catch.log(msg)
        write_log_file(msg)

    def registry(self):
        """installed.json (what this app installed, from where), read again only when the file changes."""
        try:
            mt = os.path.getmtime(REGISTRY_FILE)
        except OSError:
            mt = 0
        if self._reg_cache is None or self._reg_cache[0] != mt:
            self._reg_cache = (mt, installer.load_registry(REGISTRY_FILE))
        return self._reg_cache[1]

    def thumb(self, m):
        """Path of the best picture for a mod ('' if none), cached per scan."""
        key = (m.key, self.scan_token)
        if key not in self._thumbs:
            self._thumbs[key] = icons.thumb_file(m, U.workshop_id(m, self.registry()), self.thumbs_dir) \
                if icons.available() else ""
        return self._thumbs[key]

    def installed_wids(self):
        """{workshop id: ModInfo} of what's installed (by registry, remote_file_id or file name)."""
        if self._wids is None or self._wids[0] is not self.mods:
            reg = self.registry()
            out = {}
            for m in self.mods:
                wid = U.workshop_id(m, reg)
                if wid and not m.missing:
                    out[wid] = m
            self._wids = (self.mods, out)
        return self._wids[1]

    def steam_ok(self):
        return steam_allowed(self.cfg, self.game())

    def effective_enabled(self):
        en = dict(self.cfg["enabled"])
        en["steam"] = self.steam_ok()
        return en

    # ---- the catch list (Browse adds to it; the Catch tab shows it)
    def catch_list_changed(self):
        for cid in list(self.catch_groups):              # members that left the list leave their collection too
            g = self.catch_groups[cid]
            g["members"] = [m for m in g["members"] if m in self.catch_list]
            if not g["members"]:
                del self.catch_groups[cid]
        save_catch_list(self.catch_list, self.catch_groups)
        self.browse._render_list()
        self.browse.refresh_status()
        self.catch.render_list()

    def add_to_catch_list(self, items):
        """items: {workshop id: title}"""
        for wid, title in items.items():
            self.catch_list[wid] = title
        self.catch_list_changed()

    def add_links_to_list(self, ids):
        """Workshop links (mods or collections) go to the catch list, not straight to downloading. A
        collection is opened up into its mods; names come from Steam in the background."""
        ids = [i for i in dict.fromkeys(ids) if i]
        if not ids:
            return
        for wid in ids:
            self.catch_list.setdefault(wid, self.catch_list.get(wid) or self.browse_title(wid) or f"Workshop item {wid}")
        self.link_check |= set(ids)
        self.catch_list_changed()
        self.toast(f"Added {len(ids)} link{'s' if len(ids) != 1 else ''} to the catch list. Press Download all "
                   "when you're ready.", color=ACCENT)

        def work():
            from app.online import net as N
            names, kids = {}, {}
            try:
                net = N.Net()
                kids = S.steam_collection_children(net, ids)
                every = list(ids) + [c for cs in kids.values() for c in cs]
                names = {k: (d.get("title") or "") for k, d in S.steam_details(net, every).items()}
            except Exception:
                pass
            self.q.put(("links_resolved", ids, names, kids))
        threading.Thread(target=work, daemon=True).start()

    def _links_resolved(self, ids, names, kids):
        self.link_check -= set(ids)
        for wid in ids:
            if wid not in self.catch_list:
                continue                               # removed meanwhile
            if kids.get(wid):                          # a collection: one entry holding its mods (each removable)
                pos = list(self.catch_list).index(wid)
                order = list(self.catch_list.items())
                del order[pos]
                taken = {m for g in self.catch_groups.values() for m in g["members"]}
                members = []
                for c in kids[wid]:
                    if c not in self.catch_list and c not in members:
                        order.insert(pos + len(members), (c, names.get(c) or f"Workshop item {c}"))
                        members.append(c)
                    elif c in self.catch_list and c not in taken and c not in members:
                        members.append(c)              # was loose on the list: now listed under its collection
                self.catch_list.clear()
                self.catch_list.update(order)
                if members:
                    self.catch_groups[wid] = {"title": names.get(wid) or f"Collection {wid}", "members": members}
                self.log(f"Collection \"{names.get(wid) or wid}\": {len(kids[wid])} mods added to the catch list "
                         "(open it there to leave some out).")
            elif names.get(wid):
                self.catch_list[wid] = names[wid]
        self.catch_list_changed()

    def update_jobs_for(self, ids):
        """{workshop id: old copies} for the ids that are installed and have a newer version: those are
        updates, not mods to skip because they're already there."""
        reg = self.registry()
        jobs = {}
        want = set(ids)
        for m in self.mods:
            if not self.updates.get(m.key, {}).get("update"):
                continue
            wid = self.updates.get(m.key, {}).get("id") or U.workshop_id(m, reg)
            if wid in want:
                jobs.setdefault(wid, [])
        for wid in jobs:
            jobs[wid] = [{"modfile": o.modfile, "folder": o.folder} for o in self.mods if U.workshop_id(o, reg) == wid]
        return jobs

    def remove_from_catch_list(self, ids):
        """ids may include collection ids: those take all their mods with them."""
        for wid in ids:
            g = self.catch_groups.pop(wid, None)
            for m in (g or {}).get("members", []):
                self.catch_list.pop(m, None)
            self.catch_list.pop(wid, None)
        self.catch_list_changed()

    def group_of(self, wid):
        return next((cid for cid, g in self.catch_groups.items() if wid in g["members"]), None)

    def catch_from_list(self, ids=None):
        """Download mods from the catch list (all of them by default). They stay listed until installed."""
        ids = [i for i in (ids or list(self.catch_list)) if not self.list_state(i)[0].startswith("↓")]
        if ids:
            self.catch_ids(ids)

    def list_state(self, wid):
        """(status text, tree tag) of a catch-list mod."""
        if wid in self.dep_check:
            return self.dep_progress_text(), "muted"
        if wid in self.link_check:
            return "Looking up...", "muted"
        st = self.dl_state.get(wid)
        if st and st[0] == "Working":
            return (f"↓ {int(st[1] * 100)}%" if st[1] is not None else "↓ Working"), "update"
        if st and st[0] == "Queued":
            return "↓ Queued", "update"
        if wid in self.up_next:
            return "↓ Up next", "update"
        if st and st[0] in ("Not found", "Interrupted", "Stopped"):
            return {"Not found": "✗ Not found", "Interrupted": "✗ Failed", "Stopped": "Stopped"}[st[0]], "missing"
        if st and st[0] == "Paused":
            return "Paused", "conflict"
        return "Waiting", ""

    def browse_title(self, wid):
        it = self.browse.items.get(wid)
        return it.title if it else ""

    def retry_ids(self, ids):
        """Try downloads that didn't work again (nothing asked: they were chosen already)."""
        self.catch_ids(ids, deps=False)

    # ---- catching from other tabs
    def catch_ids(self, ids, show_catch=False, deps=True):
        """Download these Workshop IDs now, or right after the current run. First, when a mod needs other
        Workshop mods you don't have (or have in an older version), you're asked whether to catch them too."""
        ids = [i for i in dict.fromkeys(ids) if i]
        if not ids:
            return
        if deps and self.cfg.get("ask_deps", True):
            self._check_deps(ids, show_catch)
            return
        self._catch_now(ids, show_catch)

    DEP_WORKERS = 8           # Workshop pages read at the same time while looking for required mods
    DEP_BUDGET = 75           # seconds: past this the check stops and downloading starts with what's known

    def _check_deps(self, ids, show_catch):
        """Look up the mods these mods need (three levels deep), several pages at a time, never longer than
        DEP_BUDGET seconds. Every check ends with a "deps" event (even when something fails), so mods never
        stay on "Checking..."."""
        token = getattr(self, "_dep_token", 0) + 1
        self._dep_token = token
        ids = [i for i in ids if i not in self.dep_check]          # already being checked by another press
        if not ids:
            return
        self.dep_check |= set(ids)
        self.dep_progress = getattr(self, "dep_progress", {})
        self.dep_progress[token] = (0, len(ids))
        self.catch.refresh_list()
        have = dict(self.installed_wids())
        reg = self.registry()
        mine = {}
        for wid, m in have.items():
            mine[wid] = (reg.get(wid, {}) or {}).get("steam_updated") or int(m.installed_at or 0)
        stop = self.dep_stop = getattr(self, "dep_stop", None) or threading.Event()
        stop.clear()

        def work():
            from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
            from app.online import net as N
            from app.online import workshop as W
            out, note = [], ""
            try:
                net = N.Net(stop=stop)
                need, names, seen, frontier = {}, {}, set(ids), list(ids)
                deadline = time.time() + self.DEP_BUDGET
                done_n, total_n, unread = 0, len(ids), 0
                pool = ThreadPoolExecutor(max_workers=self.DEP_WORKERS, thread_name_prefix="deps")
                try:
                    for _ in range(3):                         # mods needed by the needed mods, three levels deep
                        nxt = []
                        futs = {pool.submit(W.required_of, net, wid): wid for wid in frontier}
                        pending = set(futs)
                        last = 0.0
                        while pending:
                            left = deadline - time.time()
                            if left <= 0 or stop.is_set():
                                break
                            fin, pending = wait(pending, timeout=min(1.0, left), return_when=FIRST_COMPLETED)
                            for f in fin:
                                done_n += 1
                                try:
                                    req = f.result()
                                except Exception:
                                    req = None
                                if req is None:
                                    unread += 1
                                    continue
                                for rid, name in req:
                                    names[rid] = name
                                    if rid not in seen:
                                        seen.add(rid)
                                        nxt.append(rid)
                                        need.setdefault(rid, futs[f])
                            if time.time() - last > 0.4:
                                last = time.time()
                                self.q.put(("dep_progress", token, done_n, total_n))
                        if pending:                            # out of time (or stopped): go with what's known
                            for f in pending:
                                f.cancel()
                            note = (f"Looking for required mods took too long; checked {done_n} of {total_n} "
                                    "pages, downloading without waiting for the rest.")
                            break
                        frontier = nxt
                        total_n += len(nxt)
                        if not frontier:
                            break
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)
                if unread and not note:
                    note = f"{unread} Workshop page(s) couldn't be read while looking for required mods."
                info = {}
                if need and not stop.is_set():
                    try:
                        info = S.steam_details(net, list(need))
                    except Exception:
                        info = {}
                for rid, by in need.items():
                    d = info.get(rid) or {}
                    title = d.get("title") or names.get(rid) or rid
                    if rid in have:
                        upd = int(d.get("time_updated", 0) or 0)
                        if upd and mine.get(rid) and upd > mine[rid] + U.SLACK:
                            out.append((rid, title, "update", by))
                    else:
                        out.append((rid, title, "missing", by))
            except Exception as e:
                note = f"Looking for required mods failed ({type(e).__name__}); downloading anyway."
            finally:
                self.q.put(("deps", token, ids, out, show_catch, note))
        threading.Thread(target=work, daemon=True).start()

    def _dep_progress(self, token, done, total):
        if token in getattr(self, "dep_progress", {}):
            self.dep_progress[token] = (done, total)
            self.catch.refresh_list()

    def dep_progress_text(self, short=True):
        """Rows say "Checking..."; the catch list's header says how far the check is ("checking 12/90")."""
        p = [v for v in getattr(self, "dep_progress", {}).values()]
        if short or not p:
            return "Checking..."
        done, total = sum(d for d, _ in p), sum(t for _, t in p)
        return f"checking {min(done, total)}/{total}" if total else "checking..."

    def _deps_found(self, token, ids, needed, show_catch, note=""):
        """Always clears these mods' "Checking..." (even for an older press), then downloads them."""
        self.dep_check -= set(ids)
        getattr(self, "dep_progress", {}).pop(token, None)
        self.catch.refresh_list()
        if note:
            self.log(note)
        if not needed:
            self._catch_now(ids, show_catch)
            return
        DepsDialog(self, ids, needed, lambda choice: self._deps_chosen(choice, ids, needed, show_catch))

    def _deps_chosen(self, choice, ids, needed, show_catch):
        if choice == "cancel":
            return
        if choice == "only":
            self._catch_now(ids, show_catch)
            return
        missing = [rid for rid, _, kind, _ in needed if kind == "missing"]
        updates = [rid for rid, _, kind, _ in needed if kind == "update"]
        jobs = {}
        if updates:
            reg = self.registry()
            for wid in updates:
                jobs[wid] = [{"modfile": o.modfile, "folder": o.folder} for o in self.mods
                             if U.workshop_id(o, reg) == wid]
        self._catch_now(missing + list(ids) + updates, show_catch, update_jobs=jobs)

    def _catch_now(self, ids, show_catch=False, update_jobs=None):
        ids = [i for i in dict.fromkeys(ids) if i]
        if not ids:
            return
        auto = self.update_jobs_for(ids)             # caught mods that need an update are updated, not skipped
        if auto:
            update_jobs = dict(auto, **(update_jobs or {}))
        if self.running():
            have = {it for it in self.dl_state if self.dl_state[it][0] in ("Queued", "Working")}
            new = [i for i in ids if i not in self.up_next and i not in have]
            self.up_next += new
            self._refresh_browse_status()
            self._run_status()
            if new:
                self.toast(f"Up next: {len(self.up_next)} mod{'s' if len(self.up_next) != 1 else ''}. They start "
                           "as soon as the current downloads finish.", color=ACCENT)
            return
        resume = None
        if self.pending:
            ans = messagebox.askyesnocancel(APP_NAME, f"{self._pending_count()} unfinished download(s) from before "
                                                      "are waiting. Continue them in this run too?\n\nNo throws "
                                                      "them away.", parent=self)
            if ans is None:
                return
            if ans:
                resume = self.pending
            else:
                E.discard_queue(WORK_DIR)
            self.pending = None
        if show_catch:
            self.show_tab("Catch")
        else:
            self.toast(f"Catching {len(ids)} mod{'s' if len(ids) != 1 else ''}. Progress shows here and in the "
                       "Catch tab.", color=ACCENT)
        if update_jobs and not resume:
            self.update_run = update_jobs
            self._launch(ids, {"force_ids": list(update_jobs), "replace": update_jobs})
            return
        self._launch(ids, resume=resume)

    def show_issue(self, issue):
        """The Conflicts tab with this conflict selected."""
        self.show_tab("Conflicts")
        self.conflicts.focus_issue(issue)

    def crash_note(self, key):
        """(text, crash) when this mod is a likely or possible suspect of the newest crash, else None."""
        r = self.crashes.latest_result() if hasattr(self, "crashes") else None
        s = r.suspect(key) if r else None
        if s is None or s.sure == "unlikely":
            return None
        when = time.strftime("%d %b %H:%M", time.localtime(r.crash.when))
        return (f"{'A likely' if s.sure == 'likely' else 'A possible'} suspect in the crash of {when}: "
                f"{s.reasons[0][1] if s.reasons else ''}", r.crash)

    def show_crash_suspect(self, key):
        self.show_tab("Crashes")
        cp = self.crashes
        if cp.crashes and cp.current is not cp.crashes[0]:
            cp.show(cp.crashes[0])
        t = cp.table.tree
        rid = next((rid for rid, s in cp.by_row.items() if s.key == key), None)
        if rid:
            t.selection_set(rid)
            t.see(rid)

    def crash_badge(self):
        cp = getattr(self, "crashes", None)
        n = len(cp.unseen()) if cp is not None else 0
        self.tabs.set_badge("Crashes", n or "", CRIT)

    def _crash_banner(self):
        cp = self.crashes
        new = cp.unseen()
        if not new or self.cfg.get("crash_hunt"):
            return
        c = new[0]
        when = time.strftime("%d %b at %H:%M", time.localtime(c.when))
        self.banner.show(f"The game crashed on {when}" + (f" ({len(new)} crashes you haven't looked at)"
                                                          if len(new) > 1 else "") + ". See what likely caused it.",
                         actions=[("Show the crash", lambda: (self.banner.hide("crash"), self.show_tab("Crashes"))),
                                  ("Later", lambda: self.banner.hide("crash"))], kind="crash", tone="warn")

    def show_conflicts_for(self, key):
        self.show_tab("Conflicts")
        self.conflicts.focus_on(key)

    def show_in_playset(self, key):
        self.show_tab("Playsets")
        self.playsets.select_key(key)

    def show_in_library(self, key):
        self.show_tab("Library")
        self.library.select_key(key)

    def show_in_browse_search(self, text):
        self.show_tab("Browse")
        self.browse.search_for(text)

    def conflicts_changed(self):
        """The active playset (or the analysis) changed: refresh the Conflicts tab and the counters, and
        look for a saved check of the playset as it is now."""
        self.conflicts.render()
        self._tab_info()
        if self.mods_loaded and not self.checking:
            self.refresh_check()

    def _tab_info(self):
        mods = self.mods
        ps = self.playsets
        bits = [f"{len(mods)} mod{'s' if len(mods) != 1 else ''} installed"]
        if ps.name:
            bits.append(f"playset \"{ps.name}\": {len(ps.enabled_keys())} on")
        c = A.summary(self.conflicts.counted_issues()) if self.analysis is not None and ps.name else None
        if c is not None:
            bad = [f"{n} {w}" for n, w in ((c["critical"], "critical"), (c["high"], "high")) if n]
            bits.append(f"{', '.join(bad)} conflict{'s' if sum((c['critical'], c['high'])) != 1 else ''}" if bad
                        else "no serious conflicts")
        self.status_left.configure(text="  ·  ".join(bits))
        bad = c is not None and (c["critical"] or c["high"])
        self.status_dot.configure(fg_color=(CRIT if c and c["critical"] else WARN) if bad else
                                  (ACCENT if self.analyzing else OK))
        if self.checking:
            right = f"Checking the playset: {self.an_progress}" if self.an_progress else "Checking the playset..."
        elif self.analyzing:
            right = "Loading the playset's saved check..."
        elif ps.name and self.mods_loaded and self.check_state() == "stale":
            right = "Playset not checked since it changed"
        else:
            right = ""
        self.status_right.configure(text=right)
        # tab counters
        n_up = sum(1 for m in mods if self.updates.get(m.key, {}).get("update"))
        self.tabs.set_badge("Library", n_up or "", ACCENT)
        if c is not None and (c["critical"] or c["high"]):
            self.tabs.set_badge("Conflicts", c["critical"] + c["high"], CRIT if c["critical"] else WARN)
        else:
            self.tabs.set_badge("Conflicts", "")

    def _run_status(self):
        """The download counter next to the tabs and on the Catch tab."""
        if self.running():
            left = max(0, self.run_total - self.run_done)
            txt = f"Downloading: {self.run_done} of {self.run_total} done" if self.run_total else "Looking up mods..."
            if self.up_next:
                txt += f"  ·  {len(self.up_next)} up next"
            self.run_lbl.configure(text=txt, text_color=TEXT)
            self.run_bar.grid()
            self.run_bar.set(self.run_done / self.run_total if self.run_total else 0)
            self.tabs.set_badge("Catch", (left + len(self.up_next)) or "", ACCENT)
        else:
            self.run_bar.grid_remove()
            n = self._pending_count()
            self.run_lbl.configure(text=f"{n} download{'s' if n != 1 else ''} paused" if n else "", text_color=WARN)
            self.tabs.set_badge("Catch", n or "", WARN)

    # ================================================================ checking the playset
    # A check reads the active playset's mods (each mod's facts come from the store when it's unchanged)
    # and works out their conflicts. Results are saved per playset fingerprint (checks.py): coming back to
    # a combination checked before loads it at once. Checks run when you ask (Check now), before playing
    # when the playset changed since its last check (you're asked), and at start if Settings say so.
    def _van(self):
        if self.is_generic():
            return GA.NO_GAME
        if self.is_pz():
            return PZ.vanilla_for(self.game_install(), WORK_DIR, Z.game_version(self.user_dir()))
        return A.vanilla_for(self.game_install(), WORK_DIR)

    # ---- the kind of game (Paradox / Project Zomboid) decides how mods are read and checked
    def is_pz(self):
        return is_zomboid(self.game())

    def is_generic(self):
        """A game you added (analysis/generic.py: files only)."""
        return is_generic(self.game())

    def checker(self):
        """The checker for this game: analysis (Paradox), analysis.pz (Project Zomboid), analysis.generic."""
        return GA if self.is_generic() else (PZ if self.is_pz() else A)

    def store(self):
        return self.g_store if self.is_generic() else (self.pz_store if self.is_pz() else self.facts_store)

    def user_dir(self):
        md = self.mod_dir()
        return LA.data_dir_of(md) if md else ""

    def has_dlc(self):
        g = self.game()
        return bool(g) and D.supported(g)

    def _game_tabs(self):
        """Tabs that only some games have (DLC: Paradox games with dlc_load.json; Crashes: games whose crashes
        the app can read)."""
        on = self.has_dlc()
        self.tabs.set_visible("DLC", on)
        crashes = not self.is_generic()
        self.tabs.set_visible("Crashes", crashes)
        if (not on and self.tabs.get() == "DLC") or (not crashes and self.tabs.get() == "Crashes"):
            self.show_tab("Library")

    def playset_check(self):
        """(fingerprint, mods) of a check of the active playset, or (None, []) when there's nothing to check.
        Asked by every redraw of the status bar, so it's worked out again only when something it depends on
        changed (the mods on disk, the playset, the game, the settings)."""
        ps = self.playsets
        if not self.mods_loaded or not ps.name or not self.mod_dir():
            return None, []
        key = (self.scan_token, id(self.mods), ps.name, tuple(ps.enabled_keys()), self.game_install(),
               self.cfg.get("workshop_hints", True))
        if self._pc_memo and self._pc_memo[0] == key:
            return self._pc_memo[1]
        mods = C.check_set(self.mods, ps.enabled_keys())
        if not mods:
            res = (None, [])
        else:
            van = self._van()
            res = (C.signature(mods, self.game_install(), van.stamp, self.cfg.get("workshop_hints", True)), mods)
        self._pc_memo = (key, res)
        return res

    def check_state(self):
        """'checked' (the shown check is of exactly this playset), 'stale' (it changed since) or 'none'."""
        sig, mods = self.playset_check()
        if sig is None:
            return "none"
        return "checked" if sig == self.check_sig else "stale"

    def check_gap(self):
        """How the active playset differs from the shown check: (mods not in it, mods changed since)."""
        an = self.analysis
        if an is None:
            return len(self.playsets.enabled_keys()), 0
        have = {m.key: m for m in self.mods}
        new = [k for k in self.playsets.enabled_keys() if k not in an.facts]
        changed = [k for k, f in an.facts.items() if k in have and getattr(f.mod, "sig", "") != have[k].sig]
        return len(new), len(changed)

    def schedule_analysis(self, force=False):
        """Kept for callers: the playset or the mods changed, so look for a saved check of it."""
        self.refresh_check()

    def refresh_check(self, delay=250):
        """After a change: a saved check of this exact playset is loaded (in moments); without one, the
        playset is marked as not checked (Conflicts offers Check now; Play asks)."""
        if self._check_after:
            try:
                self.after_cancel(self._check_after)
            except Exception:
                pass
        self._check_after = self.after(delay, self._refresh_check_now)

    def _refresh_check_now(self):
        self._check_after = None
        if self.checking:
            return
        sig, mods = self.playset_check()
        if sig is None or sig == self.check_sig:
            return
        if self.history.has(sig):
            self._load_saved_check(sig, mods)
        else:
            self._check_changed()

    def _load_saved_check(self, sig, mods):
        self.an_token += 1
        token = self.an_token
        self.analyzing = True
        self._tab_info()
        by_key = {m.key: m for m in self.mods}
        reg = self.registry()
        wids = {m.key: U.workshop_id(m, reg) for m in mods}
        van = self._van()
        store = self.store()

        def work():
            try:
                van.knowledge()
                an = self.history.load(sig, by_key, store, van, wids)
                self.q.put(("check_loaded", token, sig, an))
            except Exception:
                error_log(APP_DIR, traceback.format_exc())
                self.q.put(("check_loaded", token, sig, None))
        threading.Thread(target=work, daemon=True).start()

    def _check_loaded(self, token, sig, an):
        if token != self.an_token:
            return
        self.analyzing = False
        if an is None:                         # the saved check couldn't be used (its facts were forgotten)
            self._check_changed()
            return
        self._set_analysis(an, sig, f"Loaded the saved check of this playset ({len(an.facts)} mods).")

    def run_check(self, then=None, reason="", overlay=True):
        """Check the active playset now, with the app covered by a progress screen (Cancel stops it).
        then: called once the result is in. overlay=False: the loading screen at start shows the progress."""
        if self.checking:
            return
        sig, mods = self.playset_check()
        if sig is None:
            if then:
                then()
            return
        van = self._van()
        store = self.store()
        known = sum(1 for m in mods if store.has(m, van))
        todo = len(mods) - known
        sub = (f"Playset \"{self.playsets.name}\": {len(mods)} mods. " +
               (f"{todo} new or changed mod{'s' if todo != 1 else ''} to read; the other {known} were read before."
                if known and todo else "All of them were read before: this takes a few moments."
                if not todo else "Each mod is read once; next time only new or changed mods are."))
        self.checking = True
        self.analyzing = True
        self.tool_busy("check", True)
        self.check_stop = threading.Event()
        if overlay:
            self.overlay = CheckOverlay(self, "Checking your playset" if reason != "play" else
                                        "Checking your playset before playing", sub, on_cancel=self._cancel_check)
        self.an_token += 1
        token = self.an_token
        game_dir = self.game_install()
        reg = self.registry()
        wids = {m.key: U.workshop_id(m, reg) for m in mods}
        hints = self.cfg.get("workshop_hints", True)
        stop = self.check_stop
        name, game = self.playsets.name, self.game()
        checker = self.checker()
        gv_full = Z.game_version(self.user_dir()) if self.is_pz() else ""
        self._tab_info()

        def work():
            t0 = time.time()
            try:
                from app.online import net as N
                meta = {}
                self.q.put(("check_progress", token, "Reading the mods' Workshop pages", 0.01))
                try:
                    meta = A.load_workshop(N.Net(), [w for w in wids.values() if w],
                                           os.path.join(WORK_DIR, "workshop_pages.json"))
                except Exception:
                    error_log(APP_DIR, traceback.format_exc())
                used_meta = meta if hints else {}
                an = checker.analyze(mods, game_dir, used_meta, wids, cache_dir=WORK_DIR, stop=stop,
                               store=store, game_version=gv_full,
                               progress=lambda txt, p: self.q.put(("check_progress", token, txt, p)))
                if stop.is_set():
                    self.q.put(("check_done", token, sig, None, "cancelled", then))
                    return
                self.history.save(sig, an, name, game, time.time() - t0)
                modscan.save_hashes(HASHES_FILE)
                self.q.put(("check_done", token, sig, an, "", then))
            except Exception as e:
                error_log(APP_DIR, traceback.format_exc())
                self.q.put(("check_done", token, sig, None, f"{type(e).__name__}: {e}", then))
        threading.Thread(target=work, daemon=True).start()

    def _cancel_check(self):
        if self.check_stop is not None:
            self.check_stop.set()
        if self.overlay is not None:
            self.overlay.step("Stopping...", 0)
            if self.overlay.cancel_b is not None:
                self.overlay.cancel_b.configure(state="disabled")

    def _check_progress(self, token, txt, p):
        if token != self.an_token:
            return
        self.an_progress = txt
        if self.overlay is not None:
            self.overlay.step(txt, p)
        if getattr(self, "_boot_check", False):
            self.splash.note(txt, 0.33 + 0.37 * p)

    def _check_done(self, token, sig, an, error, then):
        if token != self.an_token:
            return
        self.checking = self.analyzing = False
        self.tool_busy("check", False)
        if self.overlay is not None:
            self.overlay.close()
            self.overlay = None
        if error == "cancelled":
            self.toast("Check cancelled. The playset stays unchecked.", color=WARN)
            self._check_changed()
            return
        if error or an is None:
            self.log(f"Checking the playset failed: {error}")
            self.toast(f"Couldn't check the playset ({error})", color=WARN)
            self._check_changed()
            return
        self._set_analysis(an, sig, f"Checked {len(an.facts)} mods in {an.seconds:.1f}s"
                           + ("" if an.used_vanilla else " (game folder unknown: set it in Settings for a deeper check)")
                           + ".")
        if then:
            self.after(50, then)

    def _set_analysis(self, an, sig, note):
        self.analysis, self.check_sig = an, sig
        self.remember_roles(an)
        self.apply_role_overrides()
        self.log(note)
        self.library.refresh_view()
        self.playsets.analysis_ready()
        self.conflicts_changed()
        self.crashes.reanalyse()

    def _check_changed(self):
        """The shown check and the playset don't match (or do again): every tab that shows it updates."""
        self.playsets.refresh_derived()
        self.playsets.render_order()
        self.conflicts.render()
        self._tab_info()

    # ---- roles of mods outside the shown check (the Library shows every installed mod)
    def remember_roles(self, an):
        for k, f in an.facts.items():
            if f.role is not None:
                self.known_roles[k] = f.role
        try:
            tmp = ROLES_FILE + ".tmp"
            with open(tmp, "wb") as fh:
                pickle.dump(self.known_roles, fh, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, ROLES_FILE)
        except Exception:
            pass

    def role_of(self, key):
        """A mod's role: from the shown check, else from the last check that had it (None if never checked)."""
        an = self.analysis
        f = an.facts.get(key) if an is not None else None
        if f is not None and f.role is not None:
            return f.role
        return self.known_roles.get(key)

    def fetch_pictures(self):
        """Pictures for mods that don't ship their own: from their Workshop pages (in the background)."""
        if not icons.available() or not self.mods:
            return
        mods = list(self.mods)
        reg = self.registry()
        wids = {m.key: U.workshop_id(m, reg) for m in mods}
        thumbs_dir = self.thumbs_dir

        def work():
            try:
                from app.online import net as N
                net = N.Net()
                meta = A.load_workshop(net, [w for w in wids.values() if w],
                                       os.path.join(WORK_DIR, "workshop_pages.json"))
                by_key = {m.key: m for m in mods}
                want = {w: (meta.get(w) or {}).get("preview", "") for k, w in wids.items()
                        if w and not icons.thumb_file(by_key[k])}
                if icons.fetch_previews(net, want, thumbs_dir):
                    self.q.put(("thumbs",))
            except Exception:
                error_log(APP_DIR, traceback.format_exc())
        threading.Thread(target=work, daemon=True).start()

    def _thumbs_ready(self):
        self._thumbs.clear()
        self.library.render()
        self.playsets.render_order()

    def toast(self, msg, color=OK, action=None):
        """A short pop-up (bottom left) that hides by itself; an action keeps it a little longer."""
        self.log(msg)
        self.banner.show(msg, kind="toast", color=color, actions=[action] if action else (),
                         timeout=10 if action else 6.5)

    def mod_dir(self):
        return (self.cfg.get("mod_dir") or "").strip()

    def game(self):
        d = self.mod_dir()
        return installer.game_of_mod_dir(d) if d else ""

    def game_version(self):
        return self.cfg.get("game_versions", {}).get(os.path.normcase(self.mod_dir()), "")

    def found_install(self, game):
        if game not in self._installs:
            try:
                found = LA.find_installs(game)
            except Exception:
                found = []
            if not found and self.cfg.get("mod_dir"):
                try:                                   # the game's own logs name the folder it ran from
                    found = LA.installs_from_logs(game, os.path.dirname(os.path.normpath(self.cfg["mod_dir"])))
                except Exception:
                    found = []
            self._installs[game] = found[0] if found else ""
        return self._installs[game]

    def game_install(self):
        game = self.game()
        if not game:
            return ""
        d = self.cfg.get("game_dirs", {}).get(game, "")
        if d and os.path.isdir(d):
            return d
        return self.found_install(game)

    def running(self):
        return self.engine is not None

    # ---- DLC the game skips (the DLC tab; written into dlc_load.json, like the official launcher)
    def dlc_off(self, game=None):
        """Descriptor keys of the DLC turned off for this game. The first time, what dlc_load.json says
        (so a choice made in the official launcher carries over)."""
        game = game or self.game()
        if not game:
            return []
        saved = self.cfg.setdefault("disabled_dlcs", {})
        if game not in saved:
            md = self.mod_dir()
            saved[game] = D.read_disabled(game, LA.data_dir_of(md)) if md else []
        return list(saved.get(game) or [])

    def set_dlc_off(self, keys, game=None):
        game = game or self.game()
        if not game:
            return
        self.cfg.setdefault("disabled_dlcs", {})[game] = list(keys)
        self.save()
        md = self.mod_dir()
        if md and D.supported(game):
            try:
                D.write_disabled(game, LA.data_dir_of(md), keys, os.path.join(WORK_DIR, "backups"))
            except Exception as e:
                self.log(f"Couldn't write the DLC choice: {e}")
        n = len(keys)
        self.toast(f"{n} DLC will be off when the game starts." if n else "Every DLC will load.")

    def playset_keys(self):
        """(keys in the active playset, keys turned on in it)"""
        e = self.playsets.entries
        return {k for k, _ in e}, {k for k, on in e if on}

    def add_to_playset(self, keys):
        self.playsets.add_keys(keys)
        self.toast(f"Added to playset \"{self.playsets.name}\".")

    def remove_from_playset(self, keys):
        self.playsets.remove_keys(keys)
        self.toast(f"Removed from playset \"{self.playsets.name}\".", color=MUTED)

    def forget_in_playsets(self, keys):
        md = self.mod_dir()
        if md:
            self.profiles.forget_keys(md, keys)
            self.playsets.entries = [(k, on) for k, on in self.playsets.entries if k not in set(keys)]

    def set_active_profile(self, name):
        if name and name != "-":
            self.playsets.activate(name)

    def header_profiles(self, names, active):
        self.profile_menu.configure(values=names or ["-"])
        self.profile_menu.set(active or "-")
        self.library.fill_playsets()
        if self.library.pset_filter.get() != "All mods":
            self.library.render()

    # ---- roles you set yourself (Library > right-click > Role)
    def role_overrides(self):
        return self.cfg.setdefault("role_overrides", {}).setdefault(os.path.normcase(self.mod_dir()), {})

    def apply_role_overrides(self):
        an = self.analysis
        if an is None:
            return
        from app.analysis import roles as R
        ov = self.role_overrides()
        for k, f in an.facts.items():
            auto = getattr(f, "role_auto", None) or f.role
            f.role_auto = auto
            rid = ov.get(k)
            if rid in R.BY_ID and auto is not None:
                f.role = R.RoleResult(R.BY_ID[rid], "set by you", [x for x in auto.secondary if x.id != rid],
                                      auto.focus, auto.attrs, auto.evidence, manual=True)
            else:
                f.role = auto

    def set_role(self, keys, rid):
        """rid: a role id, or None to go back to the automatic one."""
        ov = self.role_overrides()
        for k in keys:
            if rid:
                ov[k] = rid
            else:
                ov.pop(k, None)
        self.save()
        self.apply_role_overrides()
        self.library.render()
        self.playsets.render_all()
        self.toast("Role set." if rid else "Back to the automatic role.", color=MUTED)

    def launcher_playsets(self):
        """The official Paradox launcher's playsets for this game (read-only, re-read when the file changes).
        Project Zomboid: the game's own mod lists (presets, saves, servers)."""
        md = self.mod_dir()
        if self.is_pz():
            return self.pz_lists()
        db = os.path.join(LA.data_dir_of(md), "launcher-v2.sqlite") if md else ""
        try:
            mt = os.path.getmtime(db) if db else 0
        except OSError:
            mt = 0
        if not mt:
            return []
        c = getattr(self, "_lp_cache", None)
        if c and c[0] == (db, mt):
            return c[1]
        try:
            got = LA.read_playsets(db)
        except Exception:
            got = []
        self._lp_cache = ((db, mt), got)
        return got

    def pz_lists(self):
        """Project Zomboid's own mod lists: [{"name", "source", "active", "mods": [(id, on)], "path"}]."""
        ud = self.user_dir()
        if not ud:
            return []
        out = []
        cur = Z.read_active(Z.default_txt(ud))[0]
        if cur:
            out.append({"name": "Main menu (default.txt)", "source": "Game", "active": True,
                        "mods": [(i, True) for i in cur], "path": Z.default_txt(ud)})
        for p in Z.read_presets(ud):
            out.append({"name": p["name"], "source": "Game preset", "active": False,
                        "mods": [(i, True) for i in p["mods"]], "path": ""})
        for s in Z.saves(ud)[:30]:
            if s["mods"]:
                out.append({"name": f"{s['mode']} / {s['name']}", "source": "Save", "active": False,
                            "mods": [(i, True) for i in s["mods"]], "path": os.path.join(s["path"], "mods.txt")})
        for s in Z.servers(ud):
            out.append({"name": s["name"], "source": "Server", "active": False,
                        "mods": [(i, True) for i in s["mods"]], "path": s["path"]})
        return out

    def open_mod_dir(self):
        d = self.mod_dir() or self.cfg["other_dir"]
        os.makedirs(d, exist_ok=True)
        open_folder(d)

    # ================================================================ game + version
    def _fill_games(self):
        names = [g for g, _ in self.detected]
        cur = self.game()
        if cur and cur not in names:
            names.append(cur)
        self.game_menu.configure(values=names + [ADD_GAME, OTHER_FOLDER])
        self.game_menu.set(cur or (os.path.basename(self.mod_dir()) if self.mod_dir() else "Choose..."))

    def _pick_game(self, name):
        if name == ADD_GAME:
            self._fill_games()
            AddGameDialog(self, self._game_added)
            return
        if name == OTHER_FOLDER:
            d = filedialog.askdirectory(title="Choose a mod folder (" + DATA_HINT.split(" (")[0] + ("\\mod)" if IS_WIN else "/mod)"),
                                        initialdir=self.mod_dir() or installer.documents_dir())
            if not d:
                self._fill_games()
                return
            self.set_mod_dir(os.path.normpath(d))
            return
        for g, path in self.detected:
            if g == name:
                self.set_mod_dir(path)

    def _game_added(self, name, appid, mod_dir):
        """A game added with Add a game: remembered in settings.json, known everywhere, then picked."""
        games = self.cfg.setdefault("custom_games", {})
        games[name] = {**games.get(name, {}), "appid": str(appid), "mod_dir": os.path.normpath(mod_dir)}
        G.register(games)
        self.detected = installer.detect_mod_dirs()
        self.save()
        self.log(f"Added {name} (Steam app {appid}); its mods go in {mod_dir}.")
        self.set_mod_dir(os.path.normpath(mod_dir))

    def ask_steam_owned(self, game):
        """First time a game is picked: does the user own it on Steam? (Steam is skipped for it if not)"""
        if not game or game in self.cfg.setdefault("steam_owned", {}):
            return
        hint = f"\n\n{game} was found in your Steam library." if LA.on_steam(game) else ""
        own = messagebox.askyesno(APP_NAME, f"Do you own {game} on Steam?\n\nSteam only hands out Workshop mods to "
                                            "accounts that own the game. If you don't, Steam is skipped for this game "
                                            "and mods come from the other sites." + hint, parent=self)
        self.cfg["steam_owned"][game] = bool(own)
        self.save()
        self.catch.draw_chain_strip()

    def set_mod_dir(self, d):
        if d == self.mod_dir():
            self._fill_games()
            return
        if self.mod_dir():                     # switching games: start the app again, straight into the new one
            new = installer.game_of_mod_dir(d) or os.path.basename(d)
            if self.engine or self.checking:
                messagebox.showinfo(APP_NAME, f"Switching to {new} restarts the app. "
                                    + ("Downloads are running: pause or cancel them first."
                                       if self.engine else "Wait for the playset check to finish first."),
                                    parent=self)
                self._fill_games()
                return
            if not messagebox.askyesno(APP_NAME, f"Switch to {new}?\n\nThe app restarts and opens with {new}. "
                                                 "Your catch list and settings stay as they are.", parent=self):
                self._fill_games()
                return
            self.cfg["mod_dir"] = d
            self.save()
            self.restart()
            return
        self.cfg["mod_dir"] = d
        self.save()
        self._fill_games()
        self._fill_versions()
        self.mods, self.mods_loaded, self.updates, self.checked_at = [], False, {}, 0
        self.analysis, self.an_sig, self.check_sig = None, None, None
        self.ask_steam_owned(self.game())
        self._game_tabs()
        if self.cfg.get("tab") == "DLC" and self.has_dlc():
            self.dlc.on_show()
        self.catch.draw_chain_strip()
        self.browse.game_changed()
        self.rescan()

    def _fill_versions(self):
        game = self.game()
        vals = V.versions_for(game) or [""]
        self.version_box.configure(values=vals)
        cur = self.cfg.get("game_versions", {}).get(os.path.normcase(self.mod_dir()), "")
        if self.is_pz():                       # the game writes its version into Zomboid\version.txt
            v = Z.short_version(Z.game_version(self.user_dir()))
            if v and v != cur:
                cur = v
                self.cfg.setdefault("game_versions", {})[os.path.normcase(self.mod_dir())] = cur
                self.save()
        if not cur and game:
            inst = self.game_install()
            cur = ".".join(LA.installed_version(inst).split(".")[:2]) if inst else ""
            if cur:                      # the game tells us which version is installed
                self.cfg.setdefault("game_versions", {})[os.path.normcase(self.mod_dir())] = cur
                self.save()
        self.version_box.set(V.clean(cur))

    def _version_changed(self):
        d = self.mod_dir()
        if not d:
            return
        v = V.clean(self.version_box.get())
        if self.version_box.get() != v:
            self.version_box.set(v)
        store = self.cfg.setdefault("game_versions", {})
        if store.get(os.path.normcase(d), "") != v:
            store[os.path.normcase(d)] = v
            self.save()
            self.library.refresh_view()
            self.playsets.refresh_derived()
            self.playsets.render_order()
            self.conflicts_changed()
            self.browse.version_changed()

    # ================================================================ scanning
    def rescan(self):
        md = self.mod_dir()
        self.scan_token += 1
        token = self.scan_token
        cache = U.load_cache(UPDATES_FILE, md) if md else {}
        self.updates, self.checked_at = cache.get("mods", {}), cache.get("checked_at", 0)
        if not md or not os.path.isdir(md):
            self.mods, self.mods_loaded, self.scan_error = [], bool(md), ""
            self._wids = None
            self.library.refresh_view()
            self.playsets.load()
            self.browse.installed_changed()
            self._tab_info()
            return
        self.library.summary.configure(text="Scanning...", text_color=MUTED)
        self.tool_busy("scan", True)
        ignored = set(self.cfg.get("ignored_mods", {}).get(os.path.normcase(md), []))

        def work():
            try:
                mods, n = modscan.scan(md, ignored=ignored)
                self.q.put(("scan", token, md, mods, ""))
            except Exception as e:
                error_log(APP_DIR, traceback.format_exc())
                self.q.put(("scan", token, md, [], f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _scanned(self, token, md, mods, error):
        if token != self.scan_token or md != self.mod_dir():
            return
        self.tool_busy("scan", False)
        first = not self.mods_loaded or getattr(self.playsets, "loaded_for", None) != md
        self.mods, self.mods_loaded, self.scan_error = mods, True, error
        self._thumbs.clear()
        self._wids = None                     # what's installed changed: asked again from the new list
        self.library.refresh_view()
        if first:
            self.playsets.loaded_for = md
            self.playsets.load()
        else:
            self.playsets.refresh_derived()
            self.playsets.render_all()
        if self.to_add:
            have = {m.key for m in mods}
            keys = [k for k in self.to_add if k in have]
            self.to_add = []
            if keys and self.playsets.name:
                listed = {k for k, _ in self.playsets.entries}
                new = [k for k in keys if k not in listed]
                if new:
                    self.playsets.add_keys(new)
                    self.toast(f"Added {len(new)} new mod{'s' if len(new) != 1 else ''} to playset "
                               f"\"{self.playsets.name}\" (at the bottom; Auto-sort can place them).")
        self.browse.installed_changed()
        self.refresh_check(delay=10)
        self.fetch_pictures()
        store = self.store()
        threading.Thread(target=lambda: (modscan.save_hashes(HASHES_FILE), store.prune(list(self.mods))),
                         daemon=True).start()
        self._tab_info()

    # ================================================================ play
    def _play_menu(self):
        m = tk.Menu(self, tearoff=0, bg=pick(CARD), fg=pick(TEXT), activebackground=pick(ACCENT),
                    activeforeground="white", selectcolor=pick(TEXT))
        self._v_cont = tk.BooleanVar(value=self.cfg.get("play_continue", False))
        self._v_dbg = tk.BooleanVar(value=self.cfg.get("play_debug", False))
        pz = self.is_pz()
        m.add_checkbutton(label="Also put the playset on my last save (its own mod list)" if pz else
                          "Continue the last save", variable=self._v_cont,
                          command=lambda: self._set_play("play_continue", self._v_cont.get()))
        m.add_checkbutton(label="Debug mode (-debug: debug menus, more logging)" if pz else
                          "Debug mode (console, error log)", variable=self._v_dbg,
                          command=lambda: self._set_play("play_debug", self._v_dbg.get()))
        m.add_separator()
        m.add_command(label="Only set the mod list (don't start the game)", command=lambda: self.play(start=False))
        m.add_command(label="Open the game's install folder", command=lambda: self.game_install() and open_folder(self.game_install()))
        m.add_command(label="Open the mod folder", command=self.open_mod_dir)
        m.add_command(label="Open the game's error log", command=self._open_error_log)
        m.tk_popup(self.play_more.winfo_rootx(), self.play_more.winfo_rooty() + self.play_more.winfo_height())

    def _set_play(self, key, val):
        self.cfg[key] = bool(val)
        self.save()

    def _open_error_log(self):
        p = os.path.join(LA.data_dir_of(self.mod_dir()), "logs", "error.log") if self.mod_dir() else ""
        if self.is_pz():
            p = os.path.join(self.user_dir(), "console.txt")
        if p and os.path.isfile(p):
            open_folder(p)
        else:
            self.toast("No error log yet (the game writes one while it runs).", color=MUTED)

    def _ask_install(self, game):
        messagebox.showinfo(APP_NAME, f"Where is {game} installed?\n\nIt wasn't found in Steam's or GOG's "
                                      "records. Pick the game's install folder (for Paradox games the one with the 'launcher' or "
                                      "'binaries' folder).", parent=self)
        d = filedialog.askdirectory(parent=self, title=f"{game} install folder")
        if not d:
            return ""
        d = os.path.normpath(d)
        if not LA.looks_like_install(game, d):
            messagebox.showwarning(APP_NAME, f"{d}\ndoesn't look like a {game} install.", parent=self)
            return ""
        self.cfg.setdefault("game_dirs", {})[game] = d
        self.save()
        return d

    def play(self, start=True, checked=False):
        md, game = self.mod_dir(), self.game()
        if not md or not game:
            messagebox.showinfo(APP_NAME, "Pick your game at the top first.", parent=self)
            return
        if self.is_generic():
            self._play_generic(game, start)
            return
        if not LA.game_info(game).get("load"):
            messagebox.showinfo(APP_NAME, f"Starting {game} with a playset isn't supported.", parent=self)
            return
        ps = self.playsets
        if not ps.name:
            messagebox.showinfo(APP_NAME, "Make a playset first (Playsets tab).", parent=self)
            return
        if start and not checked and not self.checking and self.check_state() == "stale":
            # the playset changed since its last check: ask (never twice for the same playset)
            sig, mods = self.playset_check()
            van = self._van()
            todo = sum(1 for m in mods if not self.store().has(m, van))
            new, changed = self.check_gap()
            parts = ([f"{new} mod{'s' if new != 1 else ''} added"] if new else []) + \
                ([f"{changed} updated"] if changed else [])
            why = ("It hasn't been checked yet." if self.analysis is None else
                   "It changed since its last check" + (f" ({', '.join(parts)})" if parts else "") + ".")
            if not todo:
                cost = "Every mod was read before, so it only takes a few moments."
            elif todo == len(mods):
                cost = (f"Its {todo} mods are read this once; later checks only read new or updated mods.")
            else:
                cost = (f"{todo} new or updated mod{'s' if todo != 1 else ''} to read; the other "
                        f"{len(mods) - todo} were read before.")
            AskCheckDialog(self, f"{why} A check finds mods that don't work together, missing mods and lost "
                                 f"changes before the game starts. {cost}",
                           lambda c: self._play_choice(c, start))
            return
        have = {m.key: m for m in self.mods}
        keys = [k for k, on in ps.entries if on and k in have]
        missing = [k for k, on in ps.entries if on and k not in have]
        issues = []
        if missing:
            issues.append(f"{len(missing)} mod(s) in the playset aren't installed and will be skipped.")
        for i in ps.issues:
            if i.severity == "critical":
                issues.append(f"{i.title}.")
        gv = self.game_version()
        if self.is_pz():
            full = Z.game_version(self.user_dir()) or gv
            off = [have[k].name for k in keys if Z.availability(have[k], full)]
            if off:
                issues.append(f"{len(off)} mod(s) won't load in this game version (Build 41 mods or outside their "
                              f"version range): {', '.join(off[:3])}{'...' if len(off) > 3 else ''}.")
        else:
            off = [have[k].name for k in keys if V.compatible(have[k].supported, gv) is False]
            if off:
                issues.append(f"{len(off)} mod(s) were made for another game version (they usually still work).")
        if self.running():
            issues.append("Downloads are still running; mods that finish later join the next start.")
        if issues and start and not messagebox.askyesno(APP_NAME, f"Start {game} with \"{ps.name}\"?\n\n"
                                                                  + "\n".join("• " + i for i in issues[:8]),
                                                         parent=self):
            return
        inst = self.game_install() if start else ""
        if start and not inst:
            inst = self._ask_install(game)
            if not inst:
                return
        save_note = ""
        try:
            exe, args, ver, plat = LA.game_exe(game, inst) if start else ("", [], "", "")
            if self.is_pz():
                save_note = self._pz_write(keys, have)
                if save_note is None:
                    return
            else:
                LA.write_load_file(game, LA.data_dir_of(md), keys, os.path.join(WORK_DIR, "backups"))
            if D.supported(game):              # the DLC tab's choice, in case another launcher changed it
                D.write_disabled(game, LA.data_dir_of(md), self.dlc_off(game))
        except (LA.LauncherError, OSError) as e:
            messagebox.showwarning(APP_NAME, str(e), parent=self)
            return
        if not start:
            self.toast(f"The game will load \"{ps.name}\" ({len(keys)} mods) next time it starts.{save_note}")
            return
        if self.is_pz():
            extra = ["-debug"] if self.cfg.get("play_debug") else []
        else:
            extra = (["-continuelastsave"] if self.cfg.get("play_continue") else []) + \
                    (["-debug_mode"] if self.cfg.get("play_debug") else [])
        extra = LA.launch_args(game, extra, self.cfg.get("launch_options", {}).get(game, ""))
        if extra:
            self.log(f"Starting {game} with: {' '.join(extra)}")
        try:
            proc = LA.start_game(exe, args, extra, appid=LA.game_info(game).get("appid", ""))
        except LA.LauncherError as e:
            messagebox.showwarning(APP_NAME, str(e), parent=self)
            return
        n_off = len(self.dlc_off(game)) if D.supported(game) else 0
        self.toast(f"Starting {game} with \"{ps.name}\" ({len(keys)} mods" +
                   (f", {n_off} DLC off" if n_off else "") + ")." + save_note)

        def watch():
            t0 = time.time()
            try:
                proc.wait(timeout=20)
            except Exception:
                return                                # still running after 20 s: it started fine
            if LA.proton_copy(exe):
                return                                # Steam started it; its own process ends at once
            if time.time() - t0 < 20 and plat == "steam" and not LA.running("steam.exe"):
                self.q.put(("play_failed", "The game closed right away. Steam isn't running, and Steam copies "
                                           "of the game need it."))
        threading.Thread(target=watch, daemon=True).start()

    def _play_generic(self, game, start):
        """A game you added reads its mod folder itself (most load every mod there; some want mods turned on in
        their own menu too), so Play just starts it: its program when you picked one, else through Steam."""
        if not start:
            self.toast(f"{game} reads its mod folder itself: there's no mod list to write for it.")
            return
        g = self.cfg.setdefault("custom_games", {}).setdefault(game, {})
        info = LA.game_info(game)
        exe = g.get("exe", "")
        opts = LA.split_options(self.cfg.get("launch_options", {}).get(game, ""))
        if not (exe and os.path.isfile(exe)):
            inst = self.game_install()
            cand = LA.biggest_exe(inst) if inst else ""
            owned = self.cfg.get("steam_owned", {}).get(game) is not False
            if info.get("appid") and owned and (LA.on_steam(game) or not cand):
                try:
                    LA.open_steam_run(info["appid"], opts)
                    self.toast(f"Asking Steam to start {game}.")
                except LA.LauncherError as e:
                    messagebox.showwarning(APP_NAME, str(e), parent=self)
                return
            exe = cand or filedialog.askopenfilename(
                title=f"Choose {game}'s program", parent=self,
                filetypes=[("Programs", "*.exe" if IS_WIN else "*"), ("All files", "*")])
            if not exe:
                return
            g["exe"] = os.path.normpath(exe)
            G.register(self.cfg["custom_games"])
            self.save()
        if opts:
            self.log(f"Starting {game} with: {' '.join(opts)}")
        try:
            LA.start_game(exe, [], opts, appid=info.get("appid", ""))
        except LA.LauncherError as e:
            messagebox.showwarning(APP_NAME, str(e), parent=self)
            return
        self.toast(f"Starting {game}.")

    def _pz_write(self, keys, have):
        """Project Zomboid: the playset into mods\\default.txt (main menu and new games), maps in order, and,
        when asked, into the last save's mods.txt (a save loads its own list). Backups first. Returns a note
        for the toast, or None when the player cancelled."""
        ud = self.user_dir()
        backups = os.path.join(WORK_DIR, "backups")
        ids = list(dict.fromkeys(getattr(have[k], "mod_id", k) for k in keys))
        maps = [mp for k in keys for mp in getattr(have[k], "maps", [])]
        path = Z.default_txt(ud)
        Z.write_active(path, ids, Z.map_order(maps, Z.read_active(path)[1]), backups)
        Z.clear_loaded_txt(ud, backups)
        if not self.cfg.get("play_continue"):
            return ""
        s = Z.latest_save(ud)
        if s is None:
            return " (no save to continue yet: it's for new games)"
        gone = [i for i in s["mods"] if i not in ids]
        if gone and not messagebox.askyesno(
                APP_NAME, f"Your last save \"{s['mode']} / {s['name']}\" uses {len(gone)} mod(s) this playset "
                          f"doesn't have ({', '.join(gone[:5])}{'...' if len(gone) > 5 else ''}).\n\nRemoving mods "
                          "from a running save can break it (items, buildings or vehicles from them vanish). A "
                          "backup of its mod list is made either way.\n\nPut the playset on that save anyway?",
                parent=self):
            return " (your last save keeps its own mods)"
        Z.write_active(os.path.join(s["path"], "mods.txt"), ids, Z.map_order(maps, s["maps"]), backups)
        return f" Your last save ({s['name']}) uses it too."

    def _play_choice(self, choice, start):
        if choice == "check":
            self.run_check(then=lambda: self.play(start, checked=True), reason="play")
        elif choice == "play":
            self.play(start, checked=True)

    # ================================================================ downloads
    def start_run(self):
        """The Catch tab's Start: everything on the catch list (plus unfinished downloads, if you want them).
        Links still in the box go to the list first; they download with the next Start."""
        typed = self.catch.ids()
        if typed:
            self.catch.to_list()
            self.toast(f"{len(typed)} link{'s' if len(typed) != 1 else ''} from the box went to the catch list "
                       "first: press Start again (or Download all) to download them.", color=ACCENT)
            return
        ids = [i for i in self.catch_list if not self.list_state(i)[0].startswith("↓") and i not in self.dep_check]
        if self.pending and not ids:
            return self.resume_run()
        if not ids:
            messagebox.showwarning(APP_NAME, "The catch list is empty. Paste Workshop links (mods or collections) "
                                             "in the box, or find mods in the Browse tab.", parent=self)
            return
        if not self.mod_dir():
            if not messagebox.askyesno(APP_NAME, "No game chosen at the top. Save the mods to the downloads "
                                                 "folder instead?", parent=self):
                return
        self.catch_ids(ids)

    def _pending_count(self):
        if not self.pending:
            return 0
        return sum(1 for it in self.pending["items"] if not it.is_collection and it.state in E.RESUMABLE)

    def resume_run(self):
        q = self.pending or E.load_queue(os.path.join(WORK_DIR, "queue.json"))
        if not q:
            self.catch.set_running(False, False)
            return
        self.pending = None
        if q.get("replace"):
            self.update_run = dict(q["replace"])
        self._launch([], resume=q)

    def pause_run(self):
        if self.engine:
            self.engine.request_stop(pause=True)
            self.log("Pausing: what's downloaded so far is kept...")

    def cancel_run(self):
        if self.engine:
            if messagebox.askyesno(APP_NAME, "Stop and throw away the partial downloads?" +
                                   (f"\n\nThe {len(self.up_next)} mod(s) waiting to start after this run are "
                                    "cancelled too." if self.up_next else ""), parent=self):
                self.up_next = []
                self.engine.request_stop(pause=False)
                self.log("Stopping...")
        elif self.pending or os.path.exists(os.path.join(WORK_DIR, "queue.json")):
            if messagebox.askyesno(APP_NAME, "Throw away the unfinished downloads?", parent=self):
                E.discard_queue(WORK_DIR)
                self.pending = None
                self.banner.hide("resume")
                self.catch.set_running(False, False)
                self._run_status()

    def start_updates(self, jobs):
        """jobs = {workshop id: [old copies to remove once the new version is installed]}"""
        if self.running():
            messagebox.showinfo(APP_NAME, "A download is running. Update once it has finished.", parent=self)
            return
        names = sorted({os.path.basename(o["modfile"]) for olds in jobs.values() for o in olds})
        self.log(f"Updating {len(jobs)} mod(s). Old copies are removed only after the new version is installed: "
                 + ", ".join(names))
        self.update_run = jobs
        self.show_tab("Catch")
        self._launch(list(jobs), {"force_ids": list(jobs), "replace": jobs})

    def _launch(self, ids, extra=None, resume=None):
        cfg = json.loads(json.dumps(self.cfg))
        cfg.update(extra or {})
        cfg["enabled"] = self.effective_enabled()
        if not any(cfg["enabled"].values()):
            messagebox.showwarning(APP_NAME, "Every download site is switched off for this game (Steam is off "
                                             "because you don't own it there). Switch a site on in Settings.",
                                   parent=self)
            return
        cfg["have_ids"] = sorted(self.installed_wids())
        self.catch.clear_queue()
        self.banner.hide("resume")
        self.catch.set_running(True)
        self.library.set_busy(True)
        self.dl_state = {i: ("Queued", None) for i in ids}
        self.run_total, self.run_done = 0, 0
        self.engine = E.Engine(cfg, APP_DIR, lambda *a: self.q.put(a), bridge=self.bridge)
        threading.Thread(target=self.engine.run, args=(ids,), kwargs={"resume": resume}, daemon=True).start()
        self.playsets._buttons_state()
        self._run_status()
        self._refresh_browse_status()

    def _finished(self, s):
        self.engine = None
        self.library.set_busy(False)
        self.banner.hide("check")
        if self.bridge:                                  # the check window never outlives a run
            threading.Thread(target=self.bridge.close, daemon=True).start()
        parts = [f"{n} from {src}" for src, n in s.get("by_source", {}).items()]
        if s.get("installed"):
            parts.append(f"{s['installed']} installed")
        if s.get("saved"):
            parts.append(f"{s['saved']} saved to the downloads folder")
        if s.get("already"):
            parts.append(f"{s['already']} already had")
        if s.get("missing"):
            parts.append(f"{s['missing']} not found (see not_found.txt)")
        if s.get("paused"):
            parts.append(f"{s['paused']} paused")
        if s.get("interrupted"):
            parts.append(f"{s['interrupted']} interrupted")
        head = "Paused" if s.get("paused") else ("Stopped" if s.get("stopped") else
                                                 ("Failed" if s.get("error") else "Finished"))
        self.log(f"{head} in {s.get('seconds', 0)}s: " + (", ".join(parts) or "nothing downloaded"))
        md = self.mod_dir()
        if self.update_run:
            done = set(s.get("done_ids", [])) & set(self.update_run)
            failed = set(self.update_run) - done
            if done:
                U.clear_ids(UPDATES_FILE, md, done)
                for wid in done:                     # playsets follow a mod whose .mod file got a new name
                    for old in self.update_run.get(wid, []):
                        ok = os.path.basename(old.get("modfile", ""))
                        if ok and ok != wid + ".mod" and md:
                            self.profiles.rename_key(md, ok, wid + ".mod")
                self.playsets.loaded_for = None
            if failed and not s.get("resumable"):
                self.log(f"{len(failed)} update(s) could not be downloaded; those mods were left as they were.")
            if not s.get("resumable"):
                self.update_run = None
        if self.cfg.get("add_new_to_playset", True) and md:
            self.to_add = [i + ".mod" for i in s.get("installed_ids", s.get("done_ids", []))
                           if not (self.update_run or {}).get(i)]
        finished_ids = set(s.get("done_ids", [])) | set(s.get("already_ids", []))
        if finished_ids:
            self.catch.remove_ids(finished_ids)
            if finished_ids & set(self.catch_list):        # installed: they leave the catch list
                for wid in finished_ids:
                    self.catch_list.pop(wid, None)
                self.catch_list_changed()
        self.catch.render_list()
        self.catch._retry_button()
        self.pending = E.load_queue(os.path.join(WORK_DIR, "queue.json")) if s.get("resumable") else None
        self.catch.set_running(False, bool(self.pending))
        if self.pending:
            self._resume_banner()
        nxt, self.up_next = self.up_next, []
        if nxt and (s.get("paused") or s.get("stopped") or self.pending):
            self.catch.add_links(nxt)                # not lost: they wait in the links box
            self.log(f"{len(nxt)} mod(s) that were up next are waiting in the links box.")
            nxt = []
        self.playsets._buttons_state()
        self._run_status()
        self.rescan()
        if nxt:
            def go(nxt=nxt):
                jobs = self.update_jobs_for(nxt)
                if jobs:
                    self.update_run = jobs
                    self._launch(nxt, {"force_ids": list(jobs), "replace": jobs})
                else:
                    self._launch(nxt)
            self.after(600, go)
        elif head == "Finished" and (s.get("installed") or s.get("missing")):
            bits = []
            if s.get("installed"):
                bits.append(f"{s['installed']} mod{'s' if s['installed'] != 1 else ''} installed")
            if s.get("missing"):
                bits.append(f"{s['missing']} not found")
            self.toast("Downloads finished: " + ", ".join(bits) + ".", color=WARN if s.get("missing") else OK)

    def _resume_banner(self):
        n = self._pending_count()
        self.banner.show(f"{n} download{'s' if n != 1 else ''} waiting. Resume continues each one where "
                         "it stopped.", actions=[("Resume", self.resume_run), ("Discard", self.cancel_run)],
                         kind="resume")

    def _refresh_browse_status(self):
        self._browse_dirty_status = True

    # ================================================================ event loop
    def _drain(self):
        try:
            self._drain_events()
        except Exception:
            self._report(traceback.format_exc())
        finally:
            self.after(120, self._drain)

    def _drain_events(self):
        latest = {}
        changed_dl = False

        def flush():
            nonlocal changed_dl
            for iid, st in latest.items():
                self.catch.set_status(iid, *st)
                self.dl_state[iid] = (st[0], st[2])
                changed_dl = True
            latest.clear()
        handlers = {
            "add": lambda it: self.catch.add_item(it),
            "log": lambda msg: self.log(msg),
            "progress": self._progress,
            "bridge": self._bridge_event,
            "scan": self._scanned,
            "updates": lambda *a: (self.library.show_updates(*a), self._tab_info()),
            "check_loaded": self._check_loaded,
            "check_progress": self._check_progress,
            "check_done": self._check_done,
            "call": lambda fn: fn(),                 # work finished in a thread: run its result here
            "thumbs": lambda: self._thumbs_ready(),
            "ws_page": lambda *a: self.browse.page_loaded(*a),
            "ws_thumb": lambda *a: self.browse.thumb_ready(*a),
            "ws_details": lambda *a: self.browse.details_loaded(*a),
            "ws_card": lambda *a: self.browse.card_ready(*a),
            "play_failed": lambda msg: self.banner.show(f"{WARN_ICON}  {msg}", actions=[("Start Steam", LA.start_steam)],
                                                        kind="play"),
            "finished": self._finished,
            "deps": self._deps_found,
            "dep_progress": self._dep_progress,
            "links_resolved": self._links_resolved,
            "compat": lambda *a: self.conflicts.compat_found(*a),
            "storage": self._storage_measured,
            "storage_cleared": self._storage_cleared,
        }
        for _ in range(3000):
            try:
                ev, *a = self.q.get_nowait()
            except queue.Empty:
                break
            if ev == "status":
                latest[a[0]] = a[1:]
                continue
            flush()
            h = handlers.get(ev)
            if h is None:
                continue
            try:
                h(*a)
            except Exception as e:
                self._report(traceback.format_exc(), e)
        flush()
        if changed_dl and self.catch_list:
            self.catch.refresh_list()
        if (changed_dl or self._browse_dirty_status) and self.visible("Browse"):
            self._browse_dirty_status = False
            self.browse.refresh_status()

    def _progress(self, done, total):
        self.catch.set_progress(done, total)
        self.run_done, self.run_total = done, total
        self._run_status()

    def _bridge_event(self, e):
        if e.get("event") == "verify_needed":
            what = "this download" if e.get("kind") == "file" else "its pages"
            self.banner.show(f"{WARN_ICON}  {e.get('host')} wants a human check for {what}. Tick "
                             "'Verify you are human' in the 'Site check' window to continue.", kind="check")
        elif e.get("event") == "verified":
            self.banner.hide("check")
            self.log(f"{e.get('host')}: check passed, continuing.")
        elif e.get("event") == "verify_missed":
            self.banner.hide("check")
            self.log(f"{e.get('host')}: the human check wasn't ticked in time; that mod gets another try at the "
                     "end of the run.")

    # ================================================================ startup / settings / theme
    def _welcomed(self):
        self._fill_games()
        self._fill_versions()
        self.catch.draw_chain_strip()
        self.browse.game_changed()
        self._need = None
        try:
            self.splash.deiconify()
        except tk.TclError:
            pass
        self.after(30, self._boot)
        self.after(4000, self._open_help_first)

    # ---- the loading screen's work, in steps (each step returns to the event loop so it stays responsive)
    def _boot(self):
        self._boot_t0 = time.time()
        self.ask_steam_owned(self.game())
        self.splash.step("Reading your mods...", 0.25)
        self.rescan()
        self._boot_wait(lambda: self.mods_loaded, 600, self._boot_analysis)

    def _boot_wait(self, ready, limit, then, every=80):
        t0 = time.time()

        def check():
            if ready() or time.time() - t0 > limit:
                then()
            else:
                self.after(every, check)
        check()

    def _boot_analysis(self):
        """The playset's saved check, if there's one of it as it is now; else a check if Settings say to
        check at every start; else nothing (Play asks before starting the game)."""
        if self._check_after:
            try:
                self.after_cancel(self._check_after)
            except Exception:
                pass
            self._check_after = None
        sig, mods = self.playset_check()
        if sig is None or sig == self.check_sig:
            self._boot_pictures()
            return
        if self.history.has(sig):
            self.splash.step("Loading the saved check of your playset...", 0.4)
            self._load_saved_check(sig, mods)
            self._boot_wait(lambda: not self.analyzing, 90, self._boot_pictures, every=100)
            return
        if not self.cfg.get("check_at_start", False):
            self._boot_pictures()
            return
        self.splash.step(f"Checking your playset ({len(mods)} mods)...", 0.33)
        self._boot_check = True
        self.run_check(overlay=False)

        def done():
            self._boot_check = False
            self._boot_pictures()
        self._boot_wait(lambda: not self.checking, 24 * 3600, done, every=150)

    def _boot_pictures(self):
        self.splash.step("Preparing pictures...", 0.68)
        mods = list(self.mods)
        H = px(32)
        done = {"n": False}

        def work():
            try:
                for m in mods:
                    path = self.thumb(m)
                    if path:
                        icons.load_thumb(path, H)
            finally:
                done["n"] = True
        threading.Thread(target=work, daemon=True).start()
        self._boot_wait(lambda: done["n"], 15, self._boot_workshop)

    def _boot_workshop(self):
        if self.cfg.get("tab", "Browse") == "Browse" and self.browse.appid():
            self.splash.step("Opening the Workshop...", 0.78)
            self.browse.first_visit()
            self._boot_wait(lambda: not self.browse.loading, 8, self._boot_draw)
        else:
            self._boot_draw()

    def _boot_draw(self):
        self.splash.step("Drawing your lists...", 0.88)
        self._prerender = True
        try:
            for page in (self.library, self.playsets, self.conflicts, self.browse):
                if hasattr(page, "on_show"):
                    page.dirty = True
                    page.on_show() if page is not self.browse else page.render()
                self.update_idletasks()
        finally:
            self._prerender = False
        self.splash.step("Ready", 1.0)
        self.after(120, self._boot_done)

    def _boot_done(self):
        try:
            self.splash.destroy()
        except tk.TclError:
            pass
        self.deiconify()
        self.show_tab(self.cfg.get("tab", "Browse"))
        self.lift()
        self.focus_force()
        self.log(f"Ready in {time.time() - self._boot_t0:.1f}s.")
        self.pending = E.load_queue(os.path.join(WORK_DIR, "queue.json"))
        if self.pending:
            for it in self.pending["items"]:
                self.catch.add_item(it)
                self.catch.set_status(it.id, "Paused" if it.state in E.RESUMABLE else it.state, "", None)
            self.catch.set_running(False, True)
            self._resume_banner()
        self._run_status()
        self._tab_info()
        self.after(2500, self.check_storage)
        self.after(3500, self._crash_banner)
        if self.cfg.get("seen_version") != APP_VERSION:
            if not self._first_run:
                self.after(1200, lambda: WhatsNewWindow(self))
            self.cfg["seen_version"] = APP_VERSION
            self.save()

    # ---- cached files that only take up room
    def check_storage(self, on_done=None):
        """Measure the cached pictures and pages (in the background); above the limit, offer to clear them."""
        busy = self.running() or bool(self.pending)

        def work():
            cats = ST.categories(WORK_DIR, busy)
            self.q.put(("storage", cats, on_done))
        threading.Thread(target=work, daemon=True).start()

    def _storage_measured(self, cats, on_done=None):
        if on_done:
            on_done(cats)
            return
        total = ST.total(cats)
        limit = int(self.cfg.get("cleanup_limit_mb", ST.DEFAULT_LIMIT_MB)) * 1000 * 1000
        if total <= limit:
            return
        if self.banner.kind is not None:          # something more important is showing: ask a bit later
            self.after(60000, self.check_storage)
            return
        self.banner.show(f"Cached pictures and pages take {ST.human(total)} (your limit is "
                         f"{ST.label_mb(int(self.cfg.get('cleanup_limit_mb', ST.DEFAULT_LIMIT_MB)))}). They come back "
                         "by themselves when needed. Clear them?",
                         actions=[("Clear them", lambda: self.clear_storage(cats)),
                                  ("Change the limit", lambda: self._open_settings("Storage")),
                                  ("Not now", lambda: self.banner.hide("storage"))], kind="storage", tone="info")

    def clear_storage(self, cats, on_done=None):
        self.banner.hide("storage")

        def work():
            freed = ST.clear(cats)
            self.q.put(("storage_cleared", freed, on_done))
        threading.Thread(target=work, daemon=True).start()

    def _storage_cleared(self, freed, on_done=None):
        self._thumbs.clear()
        self.toast(f"Freed {ST.human(freed)} of cached files.")
        if on_done:
            on_done(freed)

    def _open_help_first(self):
        self.toast("Tip: ? (top right) explains every part of the app, starting with \"Start here\".", color=ACCENT)

    def _theme_label(self):
        dark = ctk.get_appearance_mode() == "Dark"
        self.theme_btn.configure(image=icon("sun" if dark else "moon", 15))

    def offer_restart(self):
        """The palette changed: it applies when the app starts again."""
        new = self.cfg.get("palette", "Classic")
        if self.engine:
            messagebox.showinfo(APP_NAME, f"The {new} palette applies the next time the app starts (downloads are "
                                          "running, so it doesn't restart now).", parent=self)
            return
        if messagebox.askyesno(APP_NAME, f"The {new} palette applies when the app starts again.\n\nRestart now?",
                               parent=self):
            self.restart()

    def restart(self):
        args = [sys.executable] + (sys.argv[1:] if getattr(sys, "frozen", False) else
                                   [os.path.abspath(sys.argv[0])] + sys.argv[1:])
        env = os.environ.copy()
        if getattr(sys, "frozen", False):
            # A one-file .exe started from itself would reuse this copy's unpack folder in %TEMP%, which
            # is deleted when this copy closes (the new one then can't find its files and crashes).
            # Tell PyInstaller to start fresh, and drop what this copy passed on.
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            for k in list(env):
                if k.startswith("_PYI_") or k in ("_MEIPASS2", "_PYI_SPLASH_IPC"):
                    env.pop(k, None)
        self._close()                       # saves everything; no downloads run (offer_restart checked)
        try:
            subprocess.Popen(args, cwd=APP_DIR, close_fds=True, env=env)
        except Exception as e:
            print("restart failed:", e)

    def _toggle_theme(self):
        if NEON:
            return
        new = "Light" if ctk.get_appearance_mode() == "Dark" else "Dark"
        self.cfg["theme"] = new
        self.save()
        ctk.set_appearance_mode(new)
        self._restyle()

    def _open_help(self):
        if self.help_win and self.help_win.winfo_exists():
            self.help_win.focus()
            return
        tab = self.tabs.get() or ""
        topic = next((t for t, _ in HT.TOPICS if t.split(":")[0].strip() == tab), None)
        self.help_win = HelpWindow(self, topic)

    def _open_settings(self, tab=None):
        if self.settings_win and self.settings_win.winfo_exists():
            self.settings_win.focus()
            if tab:
                self.settings_win.tabs.set(tab)
            return
        self.settings_win = SettingsWindow(self, tab)

    def apply_settings(self, cfg):
        for k in NOT_IN_SETTINGS_WINDOW:
            cfg[k] = self.cfg.get(k, DEFAULTS[k])
        hints_changed = cfg.get("workshop_hints") != self.cfg.get("workshop_hints")
        older_changed = cfg.get("older_first") != self.cfg.get("older_first")
        dirs_changed = cfg.get("game_dirs") != self.cfg.get("game_dirs")
        self.cfg = cfg
        self.save()
        ctk.set_appearance_mode("Dark" if NEON else cfg.get("theme", "System"))
        self._restyle()
        self.catch.draw_chain_strip()
        self.catch.update_workers_warn()
        if dirs_changed:
            self._installs.clear()
            self._fill_versions()
        self.history.set_keep(cfg.get("check_history", C.DEFAULT_KEEP))
        if self.bridge:
            self.bridge.adblock = cfg.get("check_adblock", True)       # used by the next check window
        G.register(cfg.get("custom_games", {}))
        self.detected = installer.detect_mod_dirs()
        self._fill_games()
        if hints_changed or dirs_changed:
            self.refresh_check()
        elif older_changed:
            self.playsets.refresh_derived()
        en = self.effective_enabled()
        self.log("Settings saved. Chain: " + "  >  ".join(
            S.SOURCE_BY_KEY[k].name for k in cfg["order"] if en.get(k)))
        if self.running():
            self.log("The running downloads keep the old settings; the next run uses the new ones.")

    def _close(self):
        if self.engine:
            ans = messagebox.askyesnocancel(APP_NAME, "Downloads are running. Pause them and continue next time?\n\n"
                                                      "No stops them and throws partial downloads away.", parent=self)
            if ans is None:
                return
            self.engine.request_stop(pause=bool(ans))
            t0 = time.time()
            while self.engine and time.time() - t0 < 8:      # let the engine save its queue
                self.update()
                try:
                    ev, *a = self.q.get(timeout=0.1)
                    if ev == "finished":
                        break
                except queue.Empty:
                    pass
        try:
            if self.state() == "normal":
                self.cfg["geometry"] = self.geometry()
        except Exception:
            pass
        if self.up_next:
            self.catch.add_links(self.up_next)
        self.cfg["catch_links"] = self.catch.links_text()
        self.save()
        if self.bridge:
            threading.Thread(target=self.bridge.close, daemon=True).start()
        self.destroy()


if __name__ == "__main__":
    multiprocessing.freeze_support()          # the check window runs as a second copy of the .exe
    if sys.platform.startswith("win"):
        try:                                  # the taskbar shows our icon (not Python's) and groups our windows
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Adromedary.ParadoxicalLauncher")
        except Exception:
            pass
    App().mainloop()
