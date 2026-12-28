# The installer disc

`Source/out/DDR5thMixFix.iso` is a bootable System 573 disc that installs 5thMIX with this
repo's fixes (60-second Select Music timer, the nine "1st PASS" songs and the hidden character open
from the start) and then stays in the drive as the game's CD. It's built from your own 5thMIX CD
and the installer program (`PSX.EXE`) from your own DDR SuperDisc DVD. Neither is in git:
everything Konami lives under `Source/`, which is git-ignored.

![Select Music with the 60 s timer and all nine 1st PASS songs](images/select-music-60s-all-1st-pass-songs.png)

*The fixed disc in MAME, 16 seconds into Select Music (the timer reads 44): the nine 1st PASS
songs head the wheel with their green-and-yellow 1st PASS icon.*

New here? [getting-started.md](getting-started.md) is the step-by-step version of this page,
with expected output. [architecture.md](architecture.md) explains the formats,
[address-reference.md](address-reference.md) lists every patched address, and
[troubleshooting.md](troubleshooting.md) covers the errors.

## Contents

- [Build it](#build-it): one command, or step by step
- [What's on the disc](#whats-on-the-disc)
- [How it works](#how-it-works): the installer, and why the game can run from the same disc
- [Size budget](#size-budget)
- [Burn it and install it on a cabinet](#burn-it-and-install-it-on-a-cabinet)
- [What was checked in MAME](#what-was-checked-in-mame)
- [Tools](#tools)
- [Not verified, open questions](#not-verified-open-questions)

## Build it

You need:

| What | Where it goes |
|---|---|
| Your 5thMIX CD as `.bin`/`.cue` (one MODE1/2352 track) | `Source/573 - DDR 5th Mix/DDR5thMix.bin` |
| `PSX.EXE` from your DDR SuperDisc DVD | `Source/superdisc/PSX.EXE`, or set `DDRFIX_SUPERDISC` to the DVD image or to a `PSX.EXE` (the builder also finds `H:\Github\DDRShine\Source\clarity-with-stage2-dvd.iso`) |
| Python 3 with Pillow and numpy | for the graphical menu (`--text-menu` needs neither) |
| `chdman` (from MAME), optional | for the `.chd` used by the MAME test. `DDRFIX_MAME` points at the MAME folder (default `H:\Github\mame`) |

### One command

```
python tools/disc/build5thfix.py
```

That writes:

| File | What it is |
|---|---|
| `Source/out/DDR5thMixFix.iso` | The disc, 2048-byte sectors, ISO 9660 (about 262 MB) |
| `Source/out/DDR5thMixFix.cue` | A one-line cue sheet (`MODE1/2048`) for burning programs that want one |
| `Source/out/DDR5thMixFix.chd` | The same disc for MAME |
| `Source/out/DDR5thMixFix.json` | The installer menu and what the builder patched |
| `Source/out/fix/GAME.DAT` | The fixed onboard flash image, before the disc's path patches |

Options: `--seconds N` for another timer length, `--no-unlock` to leave the 1st PASS locked,
`--title "TEXT"` for the menu entry, `--text-menu` for Konami's plain text menu instead of the
graphical one, `--no-chd`.

### Step by step

This is what `build5thfix.py` runs, if you want to do it by hand or swap a step:

```
# 1. GAME.DAT (the 16 MB onboard flash image) out of the CD. makedisc converts the .bin to a
#    2048-byte .iso in Source/work/ the first time it needs it.
python -c "import sys; sys.path.insert(0,'tools/disc'); import makedisc; from iso9660 import Iso; \
  open('Source/out/fix/GAME_stock.DAT','wb').write(Iso(makedisc.source_path(makedisc.FIFTH_BIN)).read_file('GAME.DAT'))"

# 2. The Select Music timer (docs/wheel-timer.md)
python tools/wheeltimer.py apply Source/out/fix/GAME_stock.DAT Source/out/fix/GAME_60.DAT --seconds 60

# 3. The 1st PASS unlock (docs/unlocks.md)
python tools/unlock.py apply Source/out/fix/GAME_60.DAT Source/out/fix/GAME.DAT

# 4. The disc
python tools/disc/makedisc.py build --preset 5th --onboard 5th=Source/out/fix/GAME.DAT \
    --title "5th=DDR 5thMIX FIX" --out Source/out/DDR5thMixFix.iso

# 5. Check it (optional, about 3 minutes): install in MAME, boot, play to Select Music
python tools/disc/mametest.py --chd Source/out/DDR5thMixFix.chd --entry 0 --out Source/runs/final \
    --stop 240 --every 4 --seq "120:C,121:C,130:S,140:S,150:S,185:X,187:X,189:X"
```

Steps 2 and 3 each reseal the flash checksums, and each one's `check` command confirms it:
`python tools/wheeltimer.py check Source/out/fix/GAME.DAT` and
`python tools/unlock.py check Source/out/fix/GAME.DAT` should say 60 s, unlocked, and
"all blocks match".

To see how big a disc will be before building it: `python tools/disc/makedisc.py size --preset 5th`.
It's an estimate (it says "total about 262.4 MB (128146 sectors)"; the real disc is 261.8 MB,
127,834 sectors).

## What's on the disc

| Path | Size | What |
|---|---|---|
| `PSX.EXE`, `QSY.DXD`, `SSW.BXF`, `TSV.AXG` | 1.2 MB, stored once | The SuperDisc installer with our menu. The four names are the boot-file names different boot ROMs and mod boards look for; all four directory entries point at the same sectors |
| `DAT/` | 251 files, 209.8 MB | 5thMIX's CD data (its encrypted audio), byte for byte from your CD |
| `IN/5G` | 16 MB | The onboard flash image: the fixed `GAME.DAT`, plus the two path patches below |
| `IN/5C` | 32 MB | The PC card image: `CARD.DAT` from your CD, unchanged |

Order on the disc: the boot files, then `DAT/`, then the images. The volume name is `DDR5FIX`.

## How it works

### The installer

A 573 with DIP switch 4 OFF boots the CD. The SuperDisc's `PSX.EXE` is Konami's flash installer
shell with a mix menu written into it (DDRShine worked it out: `H:\Github\DDRShine\docs\superdisc.md`).
Each menu entry names an onboard image and a PC card image on the disc. On START the installer
writes the onboard flash and the PC card in slot 2, verifies them, and tells you to flip DIP 4 ON,
restart and hold TEST.

The builder (`tools/disc/makedisc.py`, with `installer.py` and `fancymenu.py` copied from
DDRShine) changes three things in `PSX.EXE`:

1. **The menu table:** one entry, "DDR 5thMIX FIX", `/cdrom/IN/5G` + `/cdrom/IN/5C`.
2. **The default image:** the installer opens `/cdrom/IN/8G` (EXTREME's image on the DVD) at
   start-up and stops with ERROR 113 "Disc device initialization failed" if it isn't there. The
   string at `0x80300454` now says `/cdrom/IN/5G` instead, so the disc doesn't need a dummy file.
3. **The graphical menu** (DDRShine's): PSX.EXE keeps the SuperDisc's exact size and load
   address (`0x80300000`). A 456-byte stub inside it reads `MENU.BIN` (the menu program and its
   pictures) from the disc into `0x80220000` and runs it; if that file is missing or damaged
   the stub runs Konami's text menu instead. The header reads "DDR 5TH FIX INSTALLER".
   `--text-menu` leaves Konami's text menu and writes no `MENU.BIN`.

Konami's install, flash and verify code is untouched.

### Why the game can run from this disc

After installing, the game runs from flash, but 5thMIX still reads its songs from the CD at run
time. It finds them by **ISO 9660 path, not by sector number**: the program builds names from the
string `/DAT/` (two copies in the onboard image) and opens them through the BIOS's CD file system. So any
disc that has a `DAT` folder with the same 251 files works, wherever the files sit. This disc keeps
the folder name `DAT`, so the game's folder string isn't changed. (The SuperDisc DVD renames it
`5TH` because other mixes on the DVD also use `DAT`. Only one game is on this disc, so it doesn't
need to.)

Two strings in the onboard image name the images, as on the SuperDisc:

| String | Where | Was | Now | Used for |
|---|---|---|---|---|
| `/cdrom/game.dat` | the flash boot shell | `game.dat` | `IN/5G` | the shell's own CD-to-flash install path |
| `/CARD.DAT` | the onboard image (3 copies, one of them in the game program) | `CARD.DAT` | `IN/5C` | the test menu's rewrite of the PC card from CD |

Neither is used for a normal boot, but they keep those paths working on this disc. The image
also holds two literal paths in a `MOV` folder (`/MOV/4THMOV.SBS`, `/MOV/4THMOVB.SBS`) that isn't
on the stock CD or on this disc; the builder lists them as `unplaced_paths` in the `.json`
([architecture.md](architecture.md#the-cd-paths)).

### Flash checksums matter on 5thMIX

`GAME.DAT` holds `boot/checksum.dat` (onboard `0xFE0000`), one sum per 128 KB block. On the
SuperDisc's mixes nothing enforces those sums at boot. **5thMIX from its own CD does:** the flash
boot shell checks every block and stops with **ERROR 177 "Checksum error ... reinstall CD-ROM"** if
one is wrong. MAME showed exactly that with chips 31M and 27M marked BAD (block 0, where the
`game.dat` patch is) before the builder learned to reseal. So every tool here reseals after it
patches: `wheeltimer.py` and `unlock.py` through `tools/flashsum.py`, and `makedisc.py` through
`cdpaths.reseal_onboard`. `makedisc.py` reseals any image with a valid `checksum.dat` after its
patches. The boot screen of every test
since then shows ONBOARD and PCCARD2 all OK.

## Size budget

| | Bytes | Sectors (2048) |
|---|---|---|
| `DAT/` | 209.8 MB (210.0 MB in whole sectors) | 102,557 |
| `IN/5G` + `IN/5C` | 50.3 MB | 24,576 |
| Installer (one copy, four names), directories, padding | 1.4 MB | 701 |
| **Disc** | **261.8 MB** | **127,834** |

| Media | Capacity | Room left |
|---|---|---|
| CD-R 74 min (650 MB) | 333,000 sectors | +420 MB |
| CD-R 80 min (700 MB) | 360,000 sectors | +475 MB |
| CD-R 90 min (800 MB) | 405,000 sectors | +567 MB |
| CD-R 99 min (870 MB) | 445,500 sectors | +651 MB |
| DVD-R | 2,295,104 sectors | +4.4 GB |

There's nothing to strip. The original `.bin` is 299.5 MB only because it stores 2352-byte raw
sectors; the data is the same 260.8 MB. All 251 `DAT` files differ from each other (no duplicates or
dummy padding files), and the disc adds only the installer.

## Burn it and install it on a cabinet

You need a System 573 with the digital I/O board, the 32 MB PC card in slot 2 (5thMIX uses one), a
CD drive that reads CD-R, and whatever security cassette your 5thMIX setup already uses (the
installer doesn't check one; see the open questions).

1. **Burn** `Source/out/DDR5thMixFix.iso` to a CD-R as a plain data disc (ISO 9660, single
   session, Mode 1). If your burning program wants a cue sheet, open `DDR5thMixFix.cue`. Burn
   slowly (4x-8x) for an old drive.
2. **Boot from the disc:** set **DIP switch 4 OFF**, put the disc in, and power on. The
   installer menu appears with one entry, DDR 5thMIX FIX.
3. **Install:** press **1P START**, then **1P START** again on "INSTALL MIX?" (1P left/right goes
   back). The screen lists the flash chips (31M ... 27H) and PCCARD2, each marked OK as it's
   written, then INSTALLATION COMPLETE.
4. **Boot the game:** flip **DIP switch 4 ON**, restart the cabinet, and **hold the TEST button
   while it boots**. That resets the RTC/backup memory, so the old settings and scores are gone.
   The CHECKSUM screen should show every chip OK.
5. **Leave the disc in the drive.** 5thMIX loads its songs from the `DAT` folder on it every time it
   boots ("NOW LOADING ... (n)") and while you play.

To go back to the stock game, install from your original 5thMIX CD the usual way.

## What was checked in MAME

On DDRShine's `ddrshine` machine (System 573, digital I/O, 32 MB card in slot 2, no cassette;
`H:\Github\DDRShine\tools\mame\README.md`), with a fresh, empty flash each time:

| Run | What happened | Pictures |
|---|---|---|
| Stock 5thMIX disc (`makedisc.py build --preset 5th`), before the reseal | Installs; boot stops at ERROR 177, 31M/27M BAD | (described above; overwritten by the next run) |
| Stock 5thMIX disc, resealed | Installs (onboard OK, PCCARD2 OK, INSTALLATION COMPLETE); boots: CHECKSUM all OK, NOW LOADING from `DAT`, warning, title, coins, style, character, Select Music (20), a song plays to FAILED/GAME OVER, rankings, attract loop | `Source/runs/disc-5th/install_sheet.png`, `boot_sheet.png` |
| **Fixed disc** (`Source/out/DDR5thMixFix.chd`) | Installs and boots the same way. Select Music opens at **60** and counts down to **00** with no input (frames at 60, 50, 34, 14, 02, 00), then picks the highlighted song (Abyss), which plays | `Source/runs/fix60/install_sheet.png`, `Source/runs/fix60/boot_countdown/` |
| Fixed disc, wheel scrolled | The nine 1st PASS songs head the list with the 1st PASS icon: Abyss, SANA MORETTE NE ENTE, I Was The One, Mr.T.(take me higher), ABSOLUTE, THE CUBE, DXY!, Radical Faith, Electro Tuned(the SubS mix). Timer at 44 | `Source/shots/select60_all9_t44.png` (copied to `docs/images/`) |
| Fixed vs stock, character select | The fixed game shows a seventh character slot that the stock game doesn't | `Source/shots/character_select_stock_vs_fix.png` |
| The final ISO from `build5thfix.py` | Fresh install (onboard OK, PCCARD2 OK); boot CHECKSUM all OK; Select Music counts 58 ... 02 while the wheel is moved forward onto Mr.T.(take me higher), which is picked when time runs out and plays | `Source/runs/final/install_sheet.png`, `boot_sheet.png` |

Inputs in the test: P1 Start, the coin, and the cabinet's select buttons. On 5thMIX's wheel, P1
button 3 (`X` in `lua/boot.lua`) moves forward, P1 button 2 (`B`) moves back, and the dance-pad
arrows don't scroll the wheel.

Timing of the final run on the author's PC: the install run (900 emulated seconds) at about
880 % speed, so about 100 s; the boot run (240 emulated seconds) at about 690 %, about 35 s.
Every MAME log has the warnings about `hd6473644h.18e` and `digital-id.bin`; they're expected
([troubleshooting.md](troubleshooting.md#warnings-in-every-mame-log)).

## Tools

In this repo, and in the shared library `lib/k573tools` (a git submodule, also used by DDRShine and
DDR3rdMixFix; `git submodule update --init` after cloning):

| File | What it does |
|---|---|
| `tools/disc/build5thfix.py` | The one-command build above |
| `tools/disc/makedisc.py` | The disc builder: 5thMIX's entry and preset; the builder itself (menu, image path patches, checksum reseal, ISO, CHD, and size report) is `lib/k573tools/k573/discbuild.py` |
| `lib/k573tools/k573/cdpaths.py` | The CD path patches and the onboard checksum reseal |
| `lib/k573tools/k573/installer.py` | The SuperDisc menu table writer |
| `lib/k573tools/k573/fancymenu.py`, `mdecvid.py`, `fancymenu/`, `fonts/` | The graphical menu (`set_header` names the disc in the header). Font: Press Start 2P, SIL Open Font License (`fonts/OFL.txt`) |
| `lib/k573tools/k573/isowrite.py`, `iso9660.py` | ISO 9660 writer and reader (the writer can store identical files once, `dedup=True`) |
| `lib/k573tools/k573/checksum.py` | The checksum.dat code, used by `cdpaths.py` |
| `tools/disc/mametest.py` (runs `lib/k573tools/k573/disctest.py`), `lib/k573tools/mame/lua/install.lua`, `boot.lua` | The MAME test: install an entry on a fresh machine, power-cycle with DIP 4 ON and TEST held, run a timed input sequence, take snapshots and contact sheets |
| `tools/unlock.py` | The 1st PASS unlock (docs/unlocks.md) |
| `tools/wheeltimer.py` | The timer patch (docs/wheel-timer.md) |

The patch tools are `tools/wheeltimer.py`, `tools/unlock.py`, `tools/cdimage.py` and
`tools/flashsum.py`; [architecture.md](architecture.md#modules) describes every module.

## Not verified, open questions

- **Real hardware.** All of this ran in MAME only: the burned CD-R in a real 573 drive, read
  speed, and the graphical menu on a real GPU/MDEC. DDRShine's graphical menu has also only run
  in MAME. If a cabinet ever shows a black or frozen menu, rebuild with `--text-menu`.
- **Security cassette.** The SuperDisc installer doesn't check one, and the MAME machine has none.
  Whether your cabinet's cassette matters for this 5thMIX install is unknown. The stock 5thMIX
  CD's own installer mentions an installation cassette.
- **Coins.** The test inserted two coins (stock coin settings). Set free play or event mode in the
  operator menu as usual.
- **Backup chip without a clock.** Some cabinets (including the author's) have a DS1225AB NVSRAM
  in place of the M48T58 timekeeper. How 5thMIX behaves with a clock that doesn't tick is
  untested ([faq.md](faq.md#my-cabinet-has-a-ds1225ab-instead-of-the-m48t58-does-that-matter)).
