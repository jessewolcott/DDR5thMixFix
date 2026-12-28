# Architecture

How the pieces fit together: the pipeline from your CD to a tested disc, what each module does,
and the file formats they read and write. For the step-by-step commands see
[getting-started.md](getting-started.md); for every address in one table see
[address-reference.md](address-reference.md); for terms see [glossary.md](glossary.md).

## Contents

- [The pipeline](#the-pipeline)
- [Modules](#modules)
- [Formats](#formats)
  - [The CD image (.bin, EDC/ECC)](#the-cd-image-bin-edcecc)
  - [GAME.DAT (the onboard flash image)](#gamedat-the-onboard-flash-image)
  - [PS-X EXE headers and address arithmetic](#ps-x-exe-headers-and-address-arithmetic)
  - [boot/checksum.dat](#bootchecksumdat)
  - [The installer and its menu](#the-installer-and-its-menu)
  - [The CD paths](#the-cd-paths)
  - [The output disc](#the-output-disc)
- [How a cabinet uses the disc](#how-a-cabinet-uses-the-disc)
- [Design rules](#design-rules)

## The pipeline

```
 Source/573 - DDR 5th Mix/DDR5thMix.bin   (your CD: MODE1/2352, one track)
        |
        |  makedisc.bin_to_iso: strip each 2352-byte sector to its 2048 user bytes (once)
        v
 Source/work/DDR5thMix.iso  --iso9660.Iso.read_file("GAME.DAT")-->  Source/out/fix/GAME_stock.DAT
        |                                                                   |
        |                         tools/wheeltimer.py apply --seconds 60    |  15 immediates
        |                         + flashsum.reseal_onboard                 v
        |                                                          Source/out/fix/GAME_60.DAT
        |                         tools/unlock.py apply                     |  2 words
        |                         + flashsum.reseal_onboard                 v
        |                                                          Source/out/fix/GAME.DAT
        |                                                                   |
        |   tools/disc/makedisc.py build --preset 5th --onboard 5th=...     |
        |     plan():  DAT/* (251 files, straight from the .iso)  <---------+
        |              CARD.DAT -> IN/5C (unchanged)
        |              GAME.DAT -> cdpaths.name_images (game.dat -> IN/5G, /CARD.DAT -> IN/5C)
        |                       -> cdpaths.reseal_onboard           -> IN/5G
        |     menu_exe(): Source/superdisc/PSX.EXE
        |              -> installer.write_menu (one entry)
        |              -> default image 0x80300454: /cdrom/IN/8G -> /cdrom/IN/5G
        |              -> fancymenu.install (graphical menu + mdecvid background)
        |              -> stored as PSX.EXE, QSY.DXD, SSW.BXF, TSV.AXG (one extent)
        |     isowrite.write(dedup=True)  -> Source/out/DDR5thMixFix.iso  (+ .json report)
        |     chdman createcd             -> Source/out/DDR5thMixFix.chd
        v
 build5thfix.py writes Source/out/DDR5thMixFix.cue  (MODE1/2048)
        |
        |  tools/disc/mametest.py: install entry 0 on an empty ddrshine machine (lua/install.lua),
        |  then boot from flash with TEST held and play (lua/boot.lua); contact sheets
        v
 Source/runs/<name>/install_sheet.png, boot_sheet.png
```

`tools/disc/build5thfix.py` runs the whole chain in one command. Each step is also a separate
command ([installer.md](installer.md#step-by-step)).

A second, older test path checks the timer without building a disc: `tools/mametest.py`
installs the SuperDisc DVD's own 5thMIX in MAME and patches the timer words in RAM after boot
(`tools/mame/wheeltimer.lua`). See [wheel-timer.md](wheel-timer.md#the-ram-patch-test).

## Modules

### Patch tools (`tools/`)

| Module | Role | Reads | Writes |
|---|---|---|---|
| `wheeltimer.py` | Select Music timer (and, optionally, the style/character timers): `check`, `apply --seconds/--freeze/--style-seconds/--character-seconds/--stock`, `lua` | `.bin`, `.iso`, `GAME.DAT` or bare PS-X EXE | the same kind of file; `.cue` for a `.bin` |
| `unlock.py` | 1st PASS getter: `check`, `apply [--stock]` | `GAME.DAT` or bare PS-X EXE | the same |
| `cdimage.py` | Library: read a file from a `.bin`/`.iso`, replace it in place with fresh EDC/ECC | CD image | CD image (in place) |
| `flashsum.py` | Library: `checksum.dat` check and onboard reseal | `GAME.DAT` bytes | `GAME.DAT` bytes |
| `mametest.py` | Timer test in MAME on the SuperDisc DVD's 5thMIX, patched in RAM | the DVD's CHD | `Source/mame/<name>/` |
| `mame/wheeltimer.lua` | MAME autoboot script for `mametest.py`: boot, coin, reach Select Music, patch RAM, log the counter | env `DDRS_*` | stdout `wt:` lines, snapshots |

### Disc builder (`tools/disc/`)

| Module | Role | Origin |
|---|---|---|
| `build5thfix.py` | The one-command build (extract, timer, unlock, makedisc, cue) | this repo |
| `makedisc.py` | The disc builder: plan files, patch image paths, reseal, menu EXE, ISO, CHD, report; `size` estimates | adapted from DDRShine `tools/builds.py make_disc` |
| `cdpaths.py` | The two image-name string patches, folder rename, literal path scan, `checksum.dat` reseal on top of `checksum.py` | this repo |
| `checksum.py` | `checksum.dat` primitives (block sums, entries, balancing) | DDRShine, code unchanged |
| `installer.py` | Reads and rewrites the SuperDisc installer's menu table | DDRShine, code unchanged |
| `fancymenu.py` | Builds the graphical menu's pictures and data block and grafts it in front of `PSX.EXE` | DDRShine; header text made settable |
| `fancymenu/menu.c`, `menu.ld`, `menu.bin` | The graphical menu program (MIPS, prebuilt `menu.bin` in git) | DDRShine |
| `mdecvid.py` | Encodes the menu's background video as MDEC data | DDRShine, code unchanged |
| `fonts/` | Press Start 2P (SIL Open Font License) for the menu pictures | third party |
| `iso9660.py` | Minimal ISO 9660 reader (and in-place patcher) | DDRShine, code unchanged |
| `isowrite.py` | Writes a new ISO 9660 level 1 image from a file list; `tree` lists an image | DDRShine; identical files can share one extent |
| `mametest.py` | Installer-disc test: install an entry, boot, play a key sequence, contact sheets | adapted from DDRShine `ddrshine.py test` |
| `lua/install.lua` | MAME script: drive the installer menu | DDRShine, code unchanged |
| `lua/boot.lua` | MAME script: boot from flash with TEST held, timed key presses, snapshots | adapted from DDRShine `play.lua` |

The copied files say so at the top. Copies are deliberate: this repo doesn't import from DDRShine,
so it works on its own. Two references stay external: the default `PSX.EXE` fallback
(DDRShine's DVD image path) and `tools/mametest.py install`'s default `install.lua` path.

## Formats

### The CD image (.bin, EDC/ECC)

Your CD is one data track of raw MODE1 sectors, 2352 bytes each (a `.bin` with a `.cue`):

| Offset | Size | Content |
|---|---|---|
| `0x000` | 12 | sync: `00 FF FF FF FF FF FF FF FF FF FF 00` |
| `0x00C` | 4 | header: minute, second, frame (BCD), mode `01` |
| `0x010` | 2048 | user data |
| `0x810` | 4 | EDC: a CRC-32 (polynomial `0xD8018001`, reflected) over `0x000..0x80F`, little-endian |
| `0x814` | 8 | zero |
| `0x81C` | 172 | P parity (Reed-Solomon over `0x00C..0x81B`, 86 columns of 24) |
| `0x8C8` | 104 | Q parity (over `0x00C..0x8C7`, 52 diagonals of 43) |

A `.iso` keeps only the 2048 user bytes. `cdimage.py` detects which by the sync pattern.
When `wheeltimer.py` patches a `.bin`, it rewrites `GAME.DAT` in the same sectors and recomputes
EDC and both parities for each sector whose user data changed (8 sectors for the 60 s patch:
four around the timer code, four in `checksum.dat` and its padding). `verify_sector` and
the code reproduce the stock sectors exactly. The builder doesn't need any of this: it converts
the `.bin` to a 2048-byte `.iso` and writes a 2048-byte disc.

The ISO 9660 file system on your CD:

| File | LBA | Size |
|---|---|---|
| `CARD.DAT` | 27 | 33,554,432 (32 MB PC card image) |
| `PSX.EXE` | 118,968 | 376,832 (5thMIX's own CD installer) |
| `GAME.DAT` | 119,152 | 16,777,216 (16 MB onboard flash image) |
| `DAT/` | | 251 files, 209,762,562 bytes (the songs and other run-time data) |

### GAME.DAT (the onboard flash image)

16 MB, the contents of the 573's onboard flash (the chips the boot screen calls 31M ... 27H).
What this repo uses of it:

| Offset | What |
|---|---|
| `0x000000` | Block 0 starts. The flash boot shell lives at the start of the image; `checksum.dat` skips the first `0x20` bytes of block 0 |
| `0x000C3C` | `/cdrom/game.dat` (the boot shell's CD install path; `game.dat` at `0xC43`) |
| `0x05C7D4`, `0x05C7E4` | `/MOV/4THMOV.SBS`, `/MOV/4THMOVB.SBS` (not on the CD; see below) |
| `0x05F874` | `/CARD.DAT`, first of three copies |
| `0x060000` | The game program: PS-X EXE header |
| `0x060800` | Program text, `0xC7800` bytes, loaded at `0x80010000` |
| `0x0635F0` | `/CARD.DAT` (second copy, in the program) |
| `0x0677E4` | `/DAT/` (in the program; RAM `0x80016fe4`) |
| `0x153518` | `/CARD.DAT` (third copy) |
| `0x157318` | `/DAT/` (second copy) |
| `0xFE0000` | `boot/checksum.dat`, 8 KB |
| `0xFEF000..0xFEFFFF` | `0xFF` padding in block `0x7f`, used to rebalance that block's sum |

The flash also holds a compressed file system (for example `data/mdb/mdb.bin`, the song
database, which holds each song's unlock index). This repo doesn't decompress or change it.

The image is divided into 128 blocks of 128 KB (`0x20000`) for the checksums.

### PS-X EXE headers and address arithmetic

Both programs are PlayStation executables: a 2 KB header, then the text.

| Header offset | Field | 5thMIX program (in `GAME.DAT`) | SuperDisc `PSX.EXE` |
|---|---|---|---|
| `0x00` | magic `PS-X EXE` | yes | yes |
| `0x10` | entry point (pc0) | `0x80017d84` | |
| `0x18` | load address (t_addr) | `0x80010000` | `0x80300000` (also with the graphical menu) |
| `0x1C` | text size (t_size) | `0xC7800` | `0x50000` (also with the graphical menu) |

So, for the game program: **file offset in GAME.DAT = `0x60800` + (address − `0x80010000`)**.
For example `0x8009bea0` is at `0xEC6A0`. For a bare PS-X EXE the base is `0x800` instead of
`0x60800`. For `PSX.EXE`: file offset = `0x800` + (address − `0x80300000`).

The `FUN_xxxxxxxx` names in the docs are Ghidra-style function names (the function's start
address).

### boot/checksum.dat

At `GAME.DAT` `0xFE0000`, 8 KB (`0x2000`):

| Offset | Content |
|---|---|
| `0x00` | `C1` |
| `0x02` | u16 onboard block count (`0x0080`) |
| `0x06` | u16 card block count (`0` in 5thMIX's file) |
| `0x10 + 4*n` | entry for onboard block *n*: `[sum_lo lane 0, sum_lo lane 1, sum_hi lane 0, sum_hi lane 1]` |
| `0x1C00..0x1FFF` | spare bytes, used to balance the file's own check |

A block's sum per lane is the 16-bit end-around-carry sum of every other byte of its 128 KB
(lane 0 = even offsets, lane 1 = odd); block 0 skips its first `0x20` bytes. The file checks
itself: the folded sum of all its even bytes, and of all its odd bytes, must each be 1.

**5thMIX checks these at every boot.** Its flash boot shell stops with ERROR 177 "Checksum
error ... reinstall CD-ROM" if a block is wrong. (DDRShine found that the SuperDisc's
EXTREME-engine builds don't enforce them; 5thMIX does.) Resealing works like this
(`flashsum.reseal_onboard` and `cdpaths.reseal_onboard`, the same algorithm):

1. recompute the entries of blocks `0x00..0x7e`;
2. rebalance the spare bytes `0x1C00..0x1FFF` so the file's self check holds;
3. block `0x7f` contains the file, so its stored sum is kept and the block is made to match it
   by rewriting the `0xFF` padding at `0xFEF000..0xFEFFFF`;
4. verify every block.

The 60 s patch changes block 6 (the timer code); the unlock changes block 7 (`0xEC6A0`); the
path patch changes blocks 0, 2 (`0x5F874`), 3 (`0x635F0`) and 0x0A (`0x153518`).

### The installer and its menu

The SuperDisc DVD's `PSX.EXE` is Konami's flash installer with a mix menu written into it
(DDRShine's `docs/superdisc.md`). Loaded at `0x80300000`. The menu walks a table of 12-byte
entries `{title, onboard image path, card image path or 0}`; on START the chosen entry is
copied by the routine at `0x80302010` into fixed 16-byte buffers, so a path is at most 15
characters (`/cdrom/` plus 8). Limits enforced by `installer.write_menu`: 1 to 16 entries,
titles 1 to 28 printable ASCII characters.

`makedisc.menu_exe` changes:

1. **The table**: one entry, `DDR 5thMIX FIX`, `/cdrom/IN/5G`, `/cdrom/IN/5C`. The table and
   strings are rewritten in the DVD's own string/table blocks; the table pointer (lui/ori at
   `0x80317c80`) and the count (`0x80317efc`) and wrap values (`0x80317fcc`, `0x80318024`) follow.
2. **The default image**: the 16 bytes at `0x80300454` from `/cdrom/IN/8G` to `/cdrom/IN/5G`.
   The installer opens this file at start-up and fails with ERROR 113 without it.
3. **The graphical menu** (unless `--text-menu`): PSX.EXE keeps the SuperDisc's exact size and
   load address, the shape known to boot on real cabinets. The menu is `MENU.BIN` in the disc's
   root: the menu program (for `0x80220000`) and its data block (pictures, MDEC video, table
   pointer; magic `FMN1`, for `0x80230000`). A 456-byte stub goes into the EXE's dead printf
   jump table at `0x80300a18`, and the call to the text menu (`jal 0x80317c08` at `0x8030baec`)
   now calls the stub. The stub reads `MENU.BIN` with the installer's own `open`/`read`
   (which kick the watchdog while the drive works), checks its length, word sum and magic, and
   jumps to the menu; on any failure it runs the text menu. The menu ends by calling the
   installer's own `0x80302010` with the chosen entry, like the text menu.

Install, flash and verify are Konami's unchanged code.

### The CD paths

5thMIX keeps reading the CD after install. It names its files by ISO 9660 path through the
BIOS's CD file system, not by sector, so the files can be anywhere on the disc as long as the
names match:

| String | Count | Used for | On this disc |
|---|---|---|---|
| `/DAT/` | 2 | prefix of every run-time file (songs, etc.) | unchanged: the disc has `DAT/` with the same 251 files |
| `/cdrom/game.dat` | 1 | boot shell's CD-to-flash install | patched to `/cdrom/IN/5G` |
| `/CARD.DAT` | 3 | test menu's rewrite of the PC card from CD | patched to `/IN/5C` |
| `/MOV/4THMOV.SBS`, `/MOV/4THMOVB.SBS` | 1 each | unknown (looks like 4thMIX movie names) | not on the disc; not on the stock CD either |

`makedisc` scans the onboard image for literal `DIR/FILE.EXT` paths and stops the build if one
in a folder that *is* on the disc is missing. The two `MOV` paths are in a folder that isn't, so
they are only listed (`unplaced_paths` in the `.json`). No test has shown the game reading them.

### The output disc

ISO 9660 level 1, 2048-byte sectors, volume `DDR5FIX`, system id `PLAYSTATION`, 127,834 sectors
(261,804,032 bytes):

| Path | LBA | Size | |
|---|---|---|---|
| `PSX.EXE`, `QSY.DXD`, `SSW.BXF`, `TSV.AXG` | 28 | 1,247,232 each, stored once | the installer with the menu; the four names are the boot file names different boot ROMs and boards look for |
| `DAT/` | after the boot files | 251 files, 209.8 MB | byte for byte from your CD |
| `IN/5C` | 103,194 | 33,554,432 | `CARD.DAT`, unchanged |
| `IN/5G` | 119,578 | 16,777,216 | the fixed `GAME.DAT` + path patches, resealed |

Order: root files, then `DAT/`, then `IN/`. `isowrite.write(dedup=True)` stores identical
files once and points several directory records at the same extent. The `.cue` is
`FILE "DDR5thMixFix.iso" BINARY / TRACK 01 MODE1/2048 / INDEX 01 00:00:00` (CRLF line ends).
The `.chd` is `chdman createcd` of the ISO.

## How a cabinet uses the disc

1. **DIP 4 OFF**: the 573's BIOS boots the CD and runs the installer (`PSX.EXE` or one of its
   other names).
2. The menu shows one entry. On START the installer writes `IN/5G` to the onboard flash and
   `IN/5C` to the PC card in slot 2, verifies both, and says to set DIP 4 ON.
3. **DIP 4 ON, TEST held**: the BIOS boots the flash. The boot shell checks `checksum.dat`
   (CHECKSUM screen; ERROR 177 if wrong). Holding TEST clears the backup/RTC memory.
4. The game runs from flash and loads `DAT/` files from the disc ("NOW LOADING"), then at run
   time while you play. The disc stays in.
5. Select Music now counts down from 60, and the nine 1st PASS songs are in the list because
   the unlock getter answers `0x1ff`.

## Design rules

- **No Konami data in git.** The repo holds addresses, constants and short instruction words
  only. Everything else is read from your files under `Source/`.
- **Check before patching.** Every patch tool reads the stock (or known patched) word at each
  site first and refuses anything else. Re-applying is safe; a different program is refused.
- **Same size, same place.** Patches change words in place; the `.bin` patch keeps every file
  in its sectors; path strings keep their length.
- **Always reseal.** Any change to `GAME.DAT` is followed by a `checksum.dat` reseal, because
  5thMIX's boot shell enforces it.
- **Change as little as possible.** The timer is 15 immediates (+2 for freeze), the unlock is
  2 words, and the installer's install/flash/verify code is untouched.
