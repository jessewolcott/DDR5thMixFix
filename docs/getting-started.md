# Getting started: from an empty clone to a burned disc

This walks through a first build of the installer disc: what you need, where each file goes,
the commands, what they print, and how long they take. For what the disc does and how it works,
see [installer.md](installer.md). For the bigger picture, see [architecture.md](architecture.md).
If something goes wrong, see [troubleshooting.md](troubleshooting.md).

## Contents

- [What you need](#what-you-need)
- [The Source/ folder](#the-source-folder)
- [Step 1: clone and install the Python packages](#step-1-clone-and-install-the-python-packages)
- [Step 2: put your files in Source/](#step-2-put-your-files-in-source)
- [Step 3: check your CD image](#step-3-check-your-cd-image)
- [Step 4: build the disc](#step-4-build-the-disc)
- [Step 5: check the result](#step-5-check-the-result)
- [Step 6 (optional): test it in MAME](#step-6-optional-test-it-in-mame)
- [Step 7: burn and install](#step-7-burn-and-install)
- [Variations](#variations)

## What you need

| What | Why | Notes |
|---|---|---|
| Your DDR 5thMIX CD as a `.bin`/`.cue` | Everything the game needs: `GAME.DAT` (the onboard flash image), `CARD.DAT` (the PC card image) and the `DAT/` folder (songs) | One track, MODE1/2352 (raw sectors). The tools were written against GCA27 JAA (the Japanese release). Its `.bin` is 299,513,088 bytes |
| `PSX.EXE` from your DDR SuperDisc DVD | The installer program and its menu | Only this one file. Either copy it out of the DVD image, or point `DDRFIX_SUPERDISC` at the DVD image itself |
| Python 3 | Runs every tool | Developed with Python 3.10 on Windows. Only the standard library is needed for the patch tools |
| Pillow and numpy | The graphical installer menu and the MAME contact sheets | `pip install pillow numpy`. Not needed with `--text-menu` |
| MAME with DDRShine's `ddrshine` machine (optional) | `chdman` for the `.chd`, and `ksys573.exe` for the MAME tests | See DDRShine's `tools/mame/README.md` for the build. Not needed with `--no-chd` if you don't test in MAME |
| A CD-R and a burner | The cabinet | Any CD-R: the disc is 262 MB |

Not in this repo, and never will be: any Konami data. You bring the CD and the DVD.

## The Source/ folder

`Source/` is git-ignored. The tools read your files from it and write everything they make into
it. This is the layout, with the files you supply marked **(you)**:

```
Source/
  573 - DDR 5th Mix/
    DDR5thMix.bin                  (you) the 5thMIX CD, MODE1/2352, one track
    DDR5thMix.cue                  (you) its cue sheet (not read by the tools)
  superdisc/
    PSX.EXE                        (you) the SuperDisc DVD's installer, 329,728 bytes
  work/                            made by the builder
    DDR5thMix.iso                  the .bin converted to 2048-byte sectors (made once, 260.8 MB)
    menu-video-614400.bin          the menu's background video, encoded once and cached
  out/                             made by build5thfix.py
    DDR5thMixFix.iso               the disc (261.8 MB)
    DDR5thMixFix.cue               cue sheet for burning programs (MODE1/2048)
    DDR5thMixFix.chd               the same disc for MAME
    DDR5thMixFix.json              build report: menu, patches, sizes
    fix/
      GAME_stock.DAT               GAME.DAT as it is on your CD
      GAME_60.DAT                  + 60 s timer
      GAME.DAT                     + 1st PASS unlock (what goes on the disc, before the path patches)
  runs/                            made by tools/disc/mametest.py (one folder per --out)
  mame/                            made by tools/mametest.py (the RAM-patch timer tests)
```

The folder name `573 - DDR 5th Mix` and the file name `DDR5thMix.bin` are fixed in the code
(`FIFTH_BIN` in `tools/disc/makedisc.py`). Everything else is created as needed.

## Step 1: clone and install the Python packages

```
git clone --recurse-submodules <this repo> DDR5thMixFix
cd DDR5thMixFix
pip install pillow numpy
```

The disc builder's shared code is the k573tools library in `lib/k573tools`, a git submodule; in a
clone made without `--recurse-submodules`, run `git submodule update --init`.

Run every command below from the repo root.

## Step 2: put your files in Source/

```
Source/573 - DDR 5th Mix/DDR5thMix.bin
Source/573 - DDR 5th Mix/DDR5thMix.cue
Source/superdisc/PSX.EXE
```

If your CD rip has a different file name, rename it (and edit the `FILE` line in its `.cue` to
match, if you want to keep using the cue). If your SuperDisc is a DVD image you'd rather not copy from,
set `DDRFIX_SUPERDISC` to the image (or to a `PSX.EXE` anywhere):

```
set DDRFIX_SUPERDISC=D:\images\superdisc.iso          (Windows cmd)
$env:DDRFIX_SUPERDISC = "D:\images\superdisc.iso"    (PowerShell)
export DDRFIX_SUPERDISC=/d/images/superdisc.iso      (Git Bash)
```

Use the SuperDisc DVD's `PSX.EXE`, not the one on your 5thMIX CD. They are different programs
(the 5thMIX CD's is 376,832 bytes); the builder refuses the wrong one.

## Step 3: check your CD image

```
python tools/wheeltimer.py check "Source/573 - DDR 5th Mix/DDR5thMix.bin"
```

Expected output (under a second):

```
Source/573 - DDR 5th Mix/DDR5thMix.bin: disc (raw 2352); Select Music timer: stock (limit 1200 frames = 20 s)
flash checksums: all blocks match
```

If it says anything else, see [troubleshooting.md](troubleshooting.md#patch-tools). This
confirms the tools recognise your program: every word the timer patch touches is checked.

## Step 4: build the disc

```
python tools/disc/build5thfix.py
```

What it prints (paths shortened):

```
> tools/wheeltimer.py apply ...\Source\out\fix\GAME_stock.DAT ...\Source\out\fix\GAME_60.DAT --seconds 60
...GAME_60.DAT: 15 words changed; Select Music timer: limit 3600 frames = 60 s; flash checksums resealed (blocks [6] + 0x7f)
check: ...GAME_60.DAT: flash; Select Music timer: limit 3600 frames = 60 s
flash checksums: all blocks match
> tools/unlock.py apply ...GAME_60.DAT ...GAME.DAT
...GAME.DAT -> unlocked
  1 abso  ABSOLUTE / dj TAKA (144)
  ... (nine songs)
> tools/disc/makedisc.py build --preset 5th --onboard 5th=...GAME.DAT --title 5th=DDR 5thMIX FIX --out ...DDR5thMixFix.iso
 0 DDR 5thMIX FIX               /cdrom/IN/5G /cdrom/IN/5C
   5th: folders {'DAT': 251}; game.dat -> IN/5G x1, /CARD.DAT -> IN/5C x3; checksum.dat resealed; 2 literal CD paths, all on the disc
wrote ...DDR5thMixFix.iso (261.8 MB) and ...DDR5thMixFix.chd
fits: CD-R 74 min (650 MB), CD-R 80 min (700 MB), CD-R 90 min (800 MB), CD-R 99 min (870 MB), DVD-R single layer (4.7 GB)
wrote ...DDR5thMixFix.iso and ...DDR5thMixFix.cue
```

"2 literal CD paths, all on the disc" is slightly misleading: the two paths are
`/MOV/4THMOV.SBS` and `/MOV/4THMOVB.SBS`, in a `MOV` folder that isn't on the stock CD either.
The `.json` lists them as `unplaced_paths`. See [architecture.md](architecture.md#the-cd-paths).

**Timings.** The two patch steps take well under a second each. The disc step's time is
mostly disk I/O and wasn't measured precisely. Two parts happen only on the first build and are
cached afterwards: converting the 300 MB `.bin` to `Source/work/DDR5thMix.iso`, and encoding the
menu's background video into `Source/work/menu-video-614400.bin` (pure Python and numpy, so
it is the slowest part of a first build). `chdman` then compresses the 262 MB ISO into the CHD.

The `.json` report (`Source/out/DDR5thMixFix.json`) records the same: 127,834 sectors,
261,804,032 bytes, one menu entry, `"menu_style": "graphical"`, the patches, and which media
it fits.

## Step 5: check the result

```
python tools/wheeltimer.py check Source/out/fix/GAME.DAT
python tools/unlock.py check Source/out/fix/GAME.DAT
```

Expected:

```
Source/out/fix/GAME.DAT: flash; Select Music timer: limit 3600 frames = 60 s
style select timer: stock (900 frames = 15 s); character select timer: stock (900 frames = 15 s)
flash checksums: all blocks match
1st PASS getter: unlocked
flash checksums: all blocks match
```

The disc itself can be checked too. `wheeltimer.py check` finds `GAME.DAT` only in the original
CD's layout (on the fixed ISO it stops with "no PS-X EXE at GAME.DAT 0x60000"), so extract the
image the installer will write (`IN/5G`) and check that:

```
python -c "import sys; sys.path.insert(0,'tools/disc'); from iso9660 import Iso; i=Iso('Source/out/DDR5thMixFix.iso'); open('Source/out/fix/IN_5G_from_iso.DAT','wb').write(i.read_file('IN/5G')); i.close()"
python tools/wheeltimer.py check Source/out/fix/IN_5G_from_iso.DAT
python tools/unlock.py check Source/out/fix/IN_5G_from_iso.DAT
```

Both should report 60 s, unlocked, and all blocks match. (`Iso` opens the file read/write; it
doesn't change it.) `IN/5G` differs from `fix/GAME.DAT` only in the `game.dat` path string and
the resealed checksums.

## Step 6 (optional): test it in MAME

This needs MAME built with DDRShine's `ddrshine` machine (System 573, digital I/O, 32 MB card in
slot 2, no security cassette). Point `DDRFIX_MAME` at the MAME folder if it isn't
`H:\Github\mame`.

```
python tools/disc/mametest.py --chd Source/out/DDR5thMixFix.chd --entry 0 --out Source/runs/final \
    --stop 240 --every 4 --seq "120:C,121:C,130:S,140:S,150:S,185:X,187:X,189:X"
```

It installs the disc on an empty machine (about 100 s of wall time: 900 emulated seconds at about
880 % speed), then boots the installed game with TEST held, inserts two coins, presses Start
through to Select Music, and moves the wheel forward three times (about 35 s: 240 emulated
seconds at about 690 %). It prints:

```
install DDR 5thMIX FIX rc 0 ...\Source\runs\final\install_sheet.png
boot rc 0 ...\Source\runs\final\boot_sheet.png
```

Look at the two contact sheets: the install sheet should end at INSTALLATION COMPLETE, and the
boot sheet should show the CHECKSUM screen all OK, NOW LOADING, and Select Music counting down
from 60. `rc 0` only means MAME exited normally; the pictures are the test. The MAME logs
always contain two warnings about `hd6473644h.18e` and `digital-id.bin`; they are expected
([troubleshooting.md](troubleshooting.md#mame)).

## Step 7: burn and install

1. Burn `Source/out/DDR5thMixFix.iso` as a data disc (ISO 9660, Mode 1, single session), or open
   `DDR5thMixFix.cue` in a burning program that wants a cue. Slow speeds (4x to 8x) are kinder to
   old 573 drives.
2. On the cabinet: **DIP switch 4 OFF**, disc in, power on. The installer menu shows one entry,
   DDR 5thMIX FIX.
3. **1P START**, then **1P START** again on "INSTALL MIX?". Wait for INSTALLATION COMPLETE.
4. **DIP switch 4 ON**, restart, and **hold TEST** while it boots (this clears the backup
   memory, including old settings and scores).
5. **Leave the disc in.** 5thMIX loads its songs from the CD.

[installer.md](installer.md#burn-it-and-install-it-on-a-cabinet) has the details. Nothing here
has been tried on a real cabinet yet ([faq.md](faq.md)).

## Variations

| You want | Command |
|---|---|
| A different timer, e.g. 90 s | `python tools/disc/build5thfix.py --seconds 90` |
| Keep the 1st PASS locked | `python tools/disc/build5thfix.py --no-unlock` |
| Konami's plain text menu (no Pillow/numpy needed) | `python tools/disc/build5thfix.py --text-menu` |
| No MAME / no CHD | `python tools/disc/build5thfix.py --no-chd` |
| A test build somewhere else | `python tools/disc/build5thfix.py --out Source/out/test/x.iso` |
| A frozen timer | by hand: [faq.md](faq.md#can-i-turn-the-timer-off) |
| A stock disc (no fixes) | `python tools/disc/makedisc.py build --preset 5th --out Source/discs/5th-stock/5th-stock.iso` |
| Just the size, without building | `python tools/disc/makedisc.py size --preset 5th` |

`--out` moves the ISO, `.cue`, `.chd` and `.json`, but the intermediate `GAME*.DAT` files always
go to `Source/out/fix/`.
