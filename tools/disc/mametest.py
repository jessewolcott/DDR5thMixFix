"""Test an installer disc in MAME: install menu entry N on a fresh machine, power-cycle with
DIP 4 on and TEST held, boot the game from flash with the disc still in, drive it, take
screenshots and make contact sheets.

    python tools/disc/mametest.py --chd Source/out/DDR5thMixFix.chd --entry 0 \\
        --out Source/runs/disc-5th [--seq "60:C,62:S,70:S"] [--stop 200] [--every 10]

Needs DDRShine's `ddrshine` MAME machine (H:/Github/DDRShine/tools/mame/README.md: System 573,
digital I/O, 32 MB card in slot 2, no cassette) at DDRFIX_MAME (default H:/Github/mame).
OUT/install/  snapshots of the menu and the install (inst_*.png), install_sheet.png
OUT/boot/     snapshots of the boot (*.png), boot_sheet.png
OUT/install.log, boot.log  MAME's console output; OUT/run.json  what was run; OUT/nvram/  the flash
Based on DDRShine's `ddrshine.py test` (H:/Github/DDRShine/tools/ddrshine.py cmd_test).

Options: --entry N (menu entry, 0 on this disc), --seq "T:KEYS,..." (emulated seconds from
power-on and keys pressed together for 0.2 s: S Start, C coin, L D U R pad, A B X P1 buttons
1/2/3, s snapshot only; on 5thMIX's wheel X = forward and B = back, the pad arrows don't
scroll), --stop (emulated seconds, default 200), --every (snapshot interval, default 10),
--test-hold (seconds TEST is held at power-on, default 8), --skip-install (boot the flash
already in OUT/nvram; otherwise OUT is wiped first).

Environment: DDRFIX_MAME (MAME folder), DDRFIX_MAME_TIMEOUT (seconds per MAME run, default 3600).
The disc's .json report must sit next to the .chd (build5thfix.py/makedisc.py write it).

The shipped check, about 2.5 minutes of wall time on the author's PC (install: 900 emulated s at
~880 % speed; boot: 240 emulated s at ~690 %):
    python tools/disc/mametest.py --chd Source/out/DDR5thMixFix.chd --entry 0 --out Source/runs/final \\
        --stop 240 --every 4 --seq "120:C,121:C,130:S,140:S,150:S,185:X,187:X,189:X"
MAME prints "hd6473644h.18e NOT FOUND" and "digital-id.bin WRONG CHECKSUMS" in both logs; both
are expected on the ddrshine machine (docs/troubleshooting.md).

The runner is the shared library's (lib/k573tools/k573/disctest.py, a git submodule:
`git submodule update --init`), with its Lua scripts in lib/k573tools/mame/lua/.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lib", "k573tools", "k573"))   # the shared library

import disctest  # noqa: E402
from disctest import *  # noqa: E402,F401,F403  run, sheet, MAME_DIR, LUA, TIMEOUT

if __name__ == "__main__":
    disctest.main(description=__doc__)
