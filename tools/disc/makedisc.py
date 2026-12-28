"""Build a SuperDisc-style installer disc for 5thMIX.

    python tools/disc/makedisc.py build --preset 5th --out Source/discs/5th-stock/5th.iso
    python tools/disc/makedisc.py build --preset 5th --out Source/out/x.iso --onboard 5th=Source/out/fix/GAME.DAT
    python tools/disc/makedisc.py size [--preset 5th]      # what the game needs, vs CD/DVD sizes

The disc holds the SuperDisc installer (PSX.EXE from the user's SuperDisc DVD, under its four
boot names) with our menu, each game's flash images under IN/, and each game's CD folder. The
installer copies the chosen images into the onboard flash and the PC card; the game then runs
from flash and reads its folder from this same disc, which stays in the drive. See docs/installer.md.

Game data comes from the stock discs under Source/ unless overridden per game:
  --onboard G=FILE   the 16 MB onboard flash image (GAME.DAT); patched programs go here
  --card G=FILE|none the PC card image (CARD.DAT)
  --cd G=DIR         a folder of CD files that replaces the stock folder (e.g. all songs)
  --cd-add G=DIR     files added to / replacing files in the stock folder
  --title G=TEXT     the menu title
  --folder G=NAME    the disc folder (3 letters, as long as DAT)
Every literal CD path in an onboard image must exist on the disc, or the build stops: that
catches a patched program whose files weren't supplied. Paths in folders that aren't on the disc
at all (5thMIX's two /MOV/4THMOV*.SBS strings) are only listed as "unplaced_paths" in the report.

What `build` does, in order: read the onboard image, rename the CD folder if --folder asks,
point "game.dat" and "/CARD.DAT" at IN/5G and IN/5C (cdpaths.name_images), reseal checksum.dat,
write the installer menu into PSX.EXE (installer.write_menu), repoint its default image
(0x80300454, /cdrom/IN/8G -> /cdrom/IN/5G), add the graphical menu unless --text-menu, store the
EXE under four boot names, write the ISO (identical files stored once), then the CHD (chdman
createcd) and a .json report next to the ISO.

Outputs for --out X.iso: X.iso, X.chd (unless --no-chd), X.json. (The .cue comes from
build5thfix.py.) Console output ends like:
     0 DDR 5thMIX FIX               /cdrom/IN/5G /cdrom/IN/5C
       5th: folders {'DAT': 251}; game.dat -> IN/5G x1, /CARD.DAT -> IN/5C x3; checksum.dat resealed; ...
    wrote ...DDR5thMixFix.iso (261.8 MB) and ...DDR5thMixFix.chd
    fits: CD-R 74 min (650 MB), ...

Environment: DDRFIX_MAME (folder with chdman.exe, default H:\\Github\\mame), DDRFIX_SUPERDISC (the
SuperDisc DVD image or a PSX.EXE; else Source/superdisc/PSX.EXE, else DDRShine's DVD image).
Pillow and numpy are needed for the graphical menu only.

The builder itself is the shared library's (lib/k573tools/k573/discbuild.py, a git submodule:
`git submodule update --init`); this file holds 5thMIX's entry (GAMES, PRESETS, BANNER_RGB) and
where the SuperDisc PSX.EXE may be (DVD_CANDIDATES). Based on DDRShine's disc builder
(H:/Github/DDRShine/tools/builds.py make_disc, docs/superdisc.md).
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lib", "k573tools", "k573"))   # the shared library

import discbuild  # noqa: E402
from discbuild import *  # noqa: E402,F401,F403  source_path, read_image, plan, build, ...

SOURCE = os.path.join(REPO, "Source")
# PSX.EXE comes from the user's SuperDisc DVD: a copy in this repo's Source/ if there is one,
# else DDRShine's (read only).
DVD_CANDIDATES = [os.environ.get("DDRFIX_SUPERDISC", ""), os.path.join(SOURCE, "superdisc", "PSX.EXE"),
                  r"H:\Github\DDRShine\Source\clarity-with-stage2-dvd.iso"]

FIFTH_BIN = "573 - DDR 5th Mix/DDR5thMix.bin"

# Each game: its images (source, disc path), its CD folders (source iso, folder on that disc,
# folder on our disc), and the program folder renames that go with them.
GAMES = {
    "5th": dict(title="DDR 5thMIX", engine="5thMIX", version="JAA",
                onboard=(FIFTH_BIN, "GAME.DAT"), card=(FIFTH_BIN, "CARD.DAT"),
                images=("IN/5G", "IN/5C"), cd=[(FIFTH_BIN, "DAT", "DAT")]),
}
PRESETS = {"5th": dict(games=["5th"], volume="DDR5FIX", header="DDR 5TH FIX")}
BANNER_RGB = {"5th": (40, 120, 70)}

discbuild.configure(SOURCE, GAMES, PRESETS, BANNER_RGB, DVD_CANDIDATES)
WORK = discbuild.WORK


if __name__ == "__main__":
    discbuild.main(description=__doc__)
