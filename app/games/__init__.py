"""
Kinds of games the app handles. Each game in launcher.GAMES names its kind:

    paradox   Crusader Kings III, Stellaris, Europa Universalis, Hearts of Iron, Victoria, Imperator:
              .mod descriptors in Documents/Paradox Interactive/<game>/mod, dlc_load.json, Jomini script.
    zomboid   Project Zomboid: mod folders with mod.info in ~/Zomboid/mods (and Workshop folders),
              mods/default.txt and each save's mods.txt, Lua and PZ scripts (games/zomboid.py).
    generic   any other game you add: one folder per mod in the folder you chose, matched by Steam app ID
              (games/generic.py); its conflict check compares files (analysis/generic.py).

kind_of(game) is what the rest of the app asks before doing something the kinds do differently.
"""


def kind_of(game):
    from app.core import launcher as LA
    return LA.game_info(game).get("kind", "paradox") if game else "paradox"


def is_zomboid(game):
    return kind_of(game) == "zomboid"


def is_generic(game):
    return kind_of(game) == "generic"
