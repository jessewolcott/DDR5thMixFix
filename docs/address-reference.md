# Address reference

Every address, offset and constant the tools patch, check or read, in one place. The stories
behind them are in [wheel-timer.md](wheel-timer.md), [unlocks.md](unlocks.md) and
[installer.md](installer.md); the formats are in [architecture.md](architecture.md#formats).

All program addresses are RAM addresses in the 5thMIX program (GCA27 JAA, the user's CD), which
loads at `0x80010000`. **GAME.DAT offset = `0x60800` + (address − `0x80010000`).** Instruction
words are little-endian MIPS R3000. The tools refuse to patch any word that isn't the stock
value (or their own patched value).

## Contents

- [Select Music timer (`tools/wheeltimer.py`)](#select-music-timer-toolswheeltimerpy)
- [Style and character select timers](#style-and-character-select-timers)
- [1st PASS unlock (`tools/unlock.py`)](#1st-pass-unlock-toolsunlockpy)
- [Other program addresses (read, not patched)](#other-program-addresses-read-not-patched)
- [GAME.DAT offsets (`cdpaths.py`, `flashsum.py`)](#gamedat-offsets-cdpathspy-flashsumpy)
- [The installer, PSX.EXE (`makedisc.py`, `installer.py`, `fancymenu.py`)](#the-installer-psxexe-makediscpy-installerpy-fancymenupy)
- [CD layout](#cd-layout)
- [RAM read by the MAME test scripts](#ram-read-by-the-mame-test-scripts)

## Select Music timer (`tools/wheeltimer.py`)

The limit is 0x4b0 = 1,200 frames = 20 s at 60 frames per second. It's an immediate in 15
instructions of `FUN_8008c208` (Select Music's update). For a limit *L* frames, the tool writes
*L* into the low 16 bits at the twelve "limit" sites and *L* + 1 at the three "limit + 1" sites.
*L* = round(seconds × 60), 1 to `0x7FFE` (546 s). 60 s is `0xE10`.

| Address | GAME.DAT | Stock word | Instruction | Kind | 60 s word | What it does |
|---|---|---|---|---|---|---|
| `0x8008c320` | `0xDCB20` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | timer digits (arg 5 of `FUN_80084d74`), intro slide |
| `0x8008c380` | `0xDCB80` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | timer digits |
| `0x8008c3cc` | `0xDCBCC` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | timer digits, outro slide |
| `0x8008c664` | `0xDCE64` | `240204b1` | `li v0, 0x4b1` | limit + 1 | `24020e11` | time up while the wheel still moves? |
| `0x8008c66c` | `0xDCE6C` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | ... counter := limit, wait |
| `0x8008c698` | `0xDCE98` | `240204b1` | `li v0, 0x4b1` | limit + 1 | `24020e11` | time up, wheel stopped? |
| `0x8008c6b8` | `0xDCEB8` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | ... counter := limit, choose the song |
| `0x8008c6d4` | `0xDCED4` | `284204b1` | `slti v0, v0, 0x4b1` | limit + 1 | `28420e11` | counter > limit: return |
| `0x8008c70c` | `0xDCF0C` | `240704b0` | `li a3, 0x4b0` | limit | `24070e10` | limit argument of `FUN_800834d8` (intro hold check) |
| `0x8008c744` | `0xDCF44` | `240704b0` | `li a3, 0x4b0` | limit | `24070e10` | `FUN_800834d8` (intro hold check) |
| `0x8008c7b0` | `0xDCFB0` | `240704b0` | `li a3, 0x4b0` | limit | `24070e10` | `FUN_800834d8` (last 5 seconds, beeps) |
| `0x8008ca28` | `0xDD228` | `240704b0` | `li a3, 0x4b0` | limit | `24070e10` | `FUN_800834d8` |
| `0x8008d4b0` | `0xDDCB0` | `240704b0` | `li a3, 0x4b0` | limit | `24070e10` | `FUN_800834d8` |
| `0x8008dde4` | `0xDE5E4` | `240304b0` | `li v1, 0x4b0` | limit | `24030e10` | Start pressed: counter := limit |
| `0x8008de04` | `0xDE604` | `240204b0` | `li v0, 0x4b0` | limit | `24020e10` | counter == limit: song chosen (return 2) |

**Freeze** (`--freeze`): the two reads of the event-mode flag become "always on".

| Address | GAME.DAT | Stock word | Instruction | Frozen word | What it does |
|---|---|---|---|---|---|
| `0x80026810` | `0x77010` | `80428c9b` | `lb v0, -0x7365(v0)` (reads `0x800d8c9b`) | `24020001` `li v0, 1` | in `FUN_800267d0` (session state 3): if event mode, counter −= 1 while Select Music stays open |
| `0x8008c6e8` | `0xDCEE8` | `80428c9b` | `lb v0, -0x7365(v0)` | `24020001` `li v0, 1` | in `FUN_8008c208`: if event mode, skip the intro hold |

`--freeze` without `--seconds` sets the limit to 99 s (`0x1734` frames) so the display shows 99.

All 17 sites are in flash block 6 (`0xC0000..0xDFFFF`) except `0x80026810` (block 3,
`0x60000..0x7FFFF`); a non-freeze patch changes block 6 only.

## Style and character select timers

`--style-seconds` / `--character-seconds` (optional; the shipped disc leaves both stock). The
limit is 0x384 = 900 frames = 15 s; the same counter `0x800d8c7c`. Same rule: *L* at "limit"
sites, *L* + 1 at "limit + 1" sites. 30 s is `0x708`. All in flash block 7 (`0xE0000..0xFFFFF`).

| Address | GAME.DAT | Stock word | Instruction | Kind | What it does |
|---|---|---|---|---|---|
| `0x800905ec` | `0xE0DEC` | `24020384` | `li v0, 0x384` | limit | STYLE: timer digits (arg 5 of `FUN_80084d74`), intro slide |
| `0x800906b0` | `0xE0EB0` | `24020384` | `li v0, 0x384` | limit | STYLE: timer digits |
| `0x8009075c` | `0xE0F5C` | `24020384` | `li v0, 0x384` | limit | STYLE: timer digits, outro slide |
| `0x8009097c` | `0xE117C` | `28420385` | `slti v0, v0, 0x385` | limit + 1 | STYLE: counter > limit: leave (return 3) |
| `0x80090a98` | `0xE1298` | `24020384` | `li v0, 0x384` | limit | STYLE: a style was chosen: counter := limit |
| `0x80090ab0` | `0xE12B0` | `28420384` | `slti v0, v0, 0x384` | limit | STYLE: time up: take the highlighted style |
| `0x80090adc` | `0xE12DC` | `24030384` | `li v1, 0x384` | limit | STYLE: counter == limit: done (return 2) |
| `0x800920bc` | `0xE28BC` | `24020384` | `li v0, 0x384` | limit | CHARACTER: timer digits, intro slide |
| `0x800921f8` | `0xE29F8` | `24020384` | `li v0, 0x384` | limit | CHARACTER: timer digits |
| `0x8009231c` | `0xE2B1C` | `24020384` | `li v0, 0x384` | limit | CHARACTER: timer digits, outro slide |
| `0x80092594` | `0xE2D94` | `28420385` | `slti v0, v0, 0x385` | limit + 1 | CHARACTER: counter > limit: leave (return 3) |
| `0x800927c0` | `0xE2FC0` | `24020384` | `li v0, 0x384` | limit | CHARACTER: both players chose: counter := limit |
| `0x80092824` | `0xE3024` | `24020384` | `li v0, 0x384` | limit | CHARACTER: counter == limit: done |

## 1st PASS unlock (`tools/unlock.py`)

| Address | GAME.DAT | Stock word | Stock instruction | Unlocked word | Unlocked instruction |
|---|---|---|---|---|---|
| `0x8009bea0` | `0xEC6A0` | `3c028012` | `lui v0, 0x8012` | `240201ff` | `addiu v0, zero, 0x1ff` |
| `0x8009bea4` | `0xEC6A4` | `8c4213ac` | `lw v0, 0x13ac(v0)` | `00000000` | `nop` |

`FUN_8009bea0` returns the unlock mask; it now returns `0x1ff` (bits 0-8 = the nine songs).
Block 7 of the flash.

| Constant | Value | Meaning |
|---|---|---|
| Unlock mask | u32 at `0x801213ac` (`0x80121360 + 0x4c`) | Bit *n*−1 opens the song with unlock index *n*. Kept in the backup memory. Read only by `FUN_8009bea0` |
| Unlock index | u16 at offset `0x1c` of each 48-byte record in `data/mdb/mdb.bin` (word `+0x1c` of the RAM song entry) | 1-9 for the nine 1st PASS songs, 0 for all others |
| Full pass | `0x1ff` | What a registered 1st PASS sets |

## Other program addresses (read, not patched)

| Address | What |
|---|---|
| `0x80010000` | Program load address |
| `0x80017d84` | Program entry point |
| `0x800d8c7c` | u32 frame counter: frames since the current screen opened (Select Music's timer counts this) |
| `0x800d8c9b` | u8 event-mode flag (from operator config bit `0x1000`) |
| `0x800d8ca0` | u16 highlighted song id; `0xffff` outside Select Music (used by the MAME script) |
| `0x800ebb60` | u32 game-session state (logged by the MAME script) |
| `0x80121360` | Operator settings block (saved in the backup) |
| `0x80121370` | Operator setting the SuperDisc's 5thMIX forces to 1 in ~35 places (coin handling) |
| `FUN_8001c8bc` | Main loop: counter += 1 each frame, then runs the session state |
| `FUN_80026748` | Select Music's enter function: counter := 0 |
| `FUN_800267d0` | Session state 3 (Select Music) |
| `FUN_8008c208` | Select Music's update (all 15 timer sites) |
| `FUN_800834d8` | Draws the timer (`min(99, ceil((limit − counter) / 60))`) and plays the last-5-seconds beeps |
| `FUN_80084d74` | Timer draw helper (the limit is its 5th argument) |
| `FUN_8009051c` | SELECT STYLE's update (7 timer sites, 900 frames; patched only with `--style-seconds`) |
| `FUN_80091fec` | SELECT CHARACTER's update, session state 2 (6 timer sites; patched only with `--character-seconds`) |
| `FUN_80094d34` | A later screen with its own counter against `0x4b0` (`0x80094da0`, `0x800950d0`, `0x80095228`; not patched) |
| `FUN_80025d90`, `FUN_80024bf4` | Other session states comparing the shared counter with `0x4b0` (`0x80025e30`, `0x80025e3c`, `0x80024ca0`; not patched) |
| `FUN_8009b4c8` | "Is this song locked?": `index != 0 && !(mask & (1 << (index − 1)))`; called through `FUN_8009b424` |
| `FUN_80091e40` | Character select: offers the hidden characters if the mask isn't 0 (`FUN_80083a98` / `FUN_800a0a4c`) |
| `FUN_800ac938` | Test menu SECRET > APPEND: decodes the password (`FUN_800aca64`) and ORs it in (`FUN_8009bec0`) |
| `FUN_8009beb0` | SECRET > INITIALIZE: clears the mask |
| `0x8001381c` | The SECRET menu's entry (test menu GAME OPTIONS, hold 1P down + SERVICE, press 1P START) |
| `0x80040988` | APPEND's result state: 3 = REGISTRATION, 4 = PASSWORD ERROR |
| `0x80016fe4` | `/DAT/` string (the SuperDisc renames it `/5TH/`) |
| `0x80012df0` | `/CARD.DAT` string (the SuperDisc renames it `/IN/5C`) |

## GAME.DAT offsets (`cdpaths.py`, `flashsum.py`)

| Offset | Size | What | Changed by |
|---|---|---|---|
| `0x000C3C` | 16 | `/cdrom/game.dat` → `/cdrom/IN/5G` (NUL-padded) | `makedisc` (`cdpaths.name_images`) |
| `0x05C7D4`, `0x05C7E4` | | `/MOV/4THMOV.SBS`, `/MOV/4THMOVB.SBS` | nothing (reported as `unplaced_paths`) |
| `0x05F874`, `0x0635F0`, `0x153518` | 10 | `/CARD.DAT` → `/IN/5C` (NUL-padded) | `makedisc` |
| `0x0677E4`, `0x157318` | 5 | `/DAT/` | nothing (this disc keeps `DAT`) |
| `0x060000` | `0x800` | PS-X EXE header of the program | nothing |
| `0x060800` | `0xC7800` | Program text (`0x80010000..0x800d77ff`) | the patch tools |
| `0xFE0000` | `0x2000` | `boot/checksum.dat` | every tool (reseal) |
| `0xFE0010 + 4n` | 4 | entry for block *n* | reseal |
| `0xFE1C00..0xFE1FFF` | `0x400` | spare bytes balancing the file's self check | reseal |
| `0xFEF000..0xFEFFFF` | `0x1000` | `0xFF` padding, rebalanced to keep block `0x7f`'s stored sum | reseal |

Checksum constants: block size `0x20000`; 128 onboard blocks (`0x00..0x7f`); block 0 skips its
first `0x20` bytes; each lane's sum is folded to 16 bits (end-around carry); the file's even and
odd folded sums must be 1.

## The installer, PSX.EXE (`makedisc.py`, `installer.py`, `fancymenu.py`)

The SuperDisc DVD's `PSX.EXE` loads at `0x80300000`; file offset = `0x800` + (address −
`0x80300000`).

| Address | What | Change |
|---|---|---|
| `0x80300454` | Default image path, 16 bytes: `/cdrom/IN/8G` | → `/cdrom/IN/5G` (ERROR 113 if the file is missing) |
| `0x80300ce8..0x80300ef0` | Menu string block | rewritten |
| `0x80300d88` | `DREA` (compared by `0x80302274` to spot the DREAMS COME TRUE entry) | kept; the new table follows it |
| `0x803011ec..0x80301288` | The DVD's menu table (13 × 12 bytes) | reused for strings |
| `0x80318128..0x803182a0` | Dead leftover of an older menu table | reused for strings |
| `0x80317c80` / `0x80317c84` | `lui v0` / `ori v0` = table address (stock `3c028030` / `344211ec`) | → new table |
| `0x80317efc` | `slti v0, v0, 13` = entry count (stock `2842000d`) | → `slti ..., 1` |
| `0x80317fcc`, `0x80318024` | `li v0, 12` = wrap value (stock `2402000c`) | → `li v0, 0` |
| `0x80317c08` | The text menu routine | not changed |
| `0x8030baec` | `jal 0x80317c08` (call to the text menu) | → `jal 0x80300a18` (the stub) with the graphical menu |
| `0x80300a18`-`0x80300bfc` | Dead jump table of the printf the text menu was written over | the graphical menu's loader stub (`fancymenu/stub.bin`, 456 bytes) |
| `0x80306ac4`, `0x80306c84`, `0x80306be4` | The installer's `open(path, 0)`, `read(fd, buf, n)` (blocking; kicks the watchdog while waiting), `close(fd)` (called by the stub) | not changed |
| `0x80302010` | Copies the chosen entry: title → `0x80300f78`, onboard path → `0x80300454`, card path → `0x80341440` (16 bytes each) | not changed |
| `0x80220000` | Graphical menu program (`fancymenu/menu.bin`), read from `MENU.BIN` by the stub | added at run time |
| `0x80230000` | Graphical menu data block, magic `FMN1`, at most `0xD0000` bytes (832 KB) | added |
| `0x80319254`, `0x80315898`, `0x80323210` | VSync, watchdog kick, pad read (called by `menu.c`) | not changed |

Menu limits: 1-16 entries, title 1-28 printable ASCII, paths `/cdrom/...` at most 15 characters.

## CD layout

| Disc | File | LBA | Size (bytes) |
|---|---|---|---|
| Your 5thMIX CD | `CARD.DAT` | 27 | 33,554,432 |
| | `PSX.EXE` | 118,968 | 376,832 |
| | `GAME.DAT` | 119,152 | 16,777,216 |
| | `DAT/` (251 files) | | 209,762,562 |
| The fixed disc | `PSX.EXE`, `QSY.DXD`, `SSW.BXF`, `TSV.AXG` | 28 (one extent) | 1,247,232 |
| | `IN/5C` | 103,194 | 33,554,432 |
| | `IN/5G` | 119,578 | 16,777,216 |
| | total | | 127,834 sectors = 261,804,032 |

## RAM read by the MAME test scripts

`tools/mame/wheeltimer.lua` reads `0x800d8ca0` (song id; Select Music is open when it isn't
`0xffff` or 0), `0x800d8c7c` (counter) and `0x800ebb60` (session state), and writes the
`DDRS_PATCH` words once each site holds its stock word. The input ports it uses are MAME's
`:IN1` "Start Up Device" (0 = flash, i.e. DIP 4 ON), `:IN1` "Coin 1", `:IN2` "1 Player Start",
"P1 Button 1"/"P1 Button 2", and `:IN3` "Service Mode" (TEST). `lib/k573tools/mame/lua/boot.lua` also uses
`:STAGE` "P1 Left/Down/Up/Right" and "P1 Button 3".
