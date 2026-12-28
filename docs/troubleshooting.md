# Troubleshooting

Every error and pitfall seen while building and testing this, and what to do about it. Grouped by
where it shows up. If yours isn't here, the [FAQ](faq.md) may help.

## Contents

- [On the cabinet or in MAME: game errors](#on-the-cabinet-or-in-mame-game-errors)
- [Patch tools](#patch-tools)
- [Building the disc](#building-the-disc)
- [MAME](#mame)
- [The MAME test harnesses](#the-mame-test-harnesses)

## On the cabinet or in MAME: game errors

### ERROR 177 "Checksum error ... reinstall CD-ROM" at boot

**Seen:** in MAME, booting a disc built before the builder learned to reseal. The CHECKSUM screen
showed chips 31M and 27M as BAD (block 0, where the `game.dat` path patch is) and the boot stopped.

**Why:** `GAME.DAT` carries `boot/checksum.dat`, one sum per 128 KB block. 5thMIX's flash boot
shell checks every block at power-on and refuses a mismatch. (On the SuperDisc's EXTREME-engine
mixes nothing enforces them, so tools that come from there didn't reseal at first.)

**Fix:** every tool here now reseals after patching. If you see it:

- Check the image you installed: `python tools/wheeltimer.py check FILE` and
  `python tools/unlock.py check FILE` must both say "all blocks match". For the disc, extract
  `IN/5G` first ([getting-started.md](getting-started.md#step-5-check-the-result)).
- If you patched `GAME.DAT` with anything else (a hex editor, another tool), run it through
  `tools/wheeltimer.py apply` or `tools/unlock.py apply` afterwards: both reseal, even when the
  words they own are already in place. Or rebuild with `build5thfix.py`.
- If the image checks clean but a real cabinet still says 177, the flash write itself may have
  failed: reinstall, and look at the installer's OK marks per chip.

### ERROR 113 "Disc device initialization failed" right after the installer starts

**Why:** the SuperDisc installer opens a default image at start-up, `/cdrom/IN/8G` (EXTREME's
image on the DVD). This disc doesn't have it. `makedisc.py` repoints the string at `0x80300454`
to `/cdrom/IN/5G`.

**Fix:** you shouldn't see it with a disc from `makedisc.py`. If you do, the EXE on the disc
isn't the patched one (for example you replaced `PSX.EXE` by hand). Rebuild.

### ERROR 151 "File not found" during install

**Why:** an installer entry without a PC card image makes the installer fall back to
`/cdrom/CARD.DAT`. `makedisc.py` adds an empty `CARD.DAT` when any entry has no card image
(`--card 5th=none`), as the DVD does. With the normal build (card image `IN/5C`) this doesn't
apply. If you see it, a path in the menu doesn't match a file on the disc: check the `.json`'s
`menu` against the disc.

### The installer menu is black or frozen (real hardware)

**Not seen yet**, but the graphical menu has only ever run in MAME. Rebuild with
`python tools/disc/build5thfix.py --text-menu`, which leaves Konami's plain text menu in place.

### "NOW LOADING" hangs, or songs fail to load

5thMIX reads its songs from the disc at every boot and while you play. **Leave the disc in the
drive.** The disc must have the `DAT` folder: any disc made by `makedisc.py` does.

### Old settings, scores or a wrong clock after installing

Hold **TEST** while the game boots the first time after the install (DIP 4 ON). That clears the
RTC/backup memory. On cabinets with a non-clock NVSRAM in place of the timekeeper, see the
[FAQ](faq.md#my-cabinet-has-a-ds1225ab-instead-of-the-m48t58-does-that-matter) (untested).

## Patch tools

### `wheeltimer.py`

| Message | Meaning | What to do |
|---|---|---|
| `XXXXXXXX: YYYYYYYY is not the expected instruction (ZZZZZZZZ); not 5thMIX, or patched by something else` | A timer site doesn't hold the stock instruction (any immediate is accepted, the opcode and registers must match) | Use GCA27 JAA's `GAME.DAT`, unpatched or patched only by this tool. The SuperDisc's `5G` also works |
| `wheel timer sites disagree (limits [...]); partly patched image` (or `style`, `character`) | Some sites have one limit, some another | Start again from the stock image |
| `freeze sites hold [...]; unexpected` | A freeze site is neither `lb` (stock) nor `li v0, 1` | Same |
| `no PS-X EXE at GAME.DAT 0x60000; not a 5thMIX image?` | The file isn't a 5thMIX `.bin`/`.iso` with `/GAME.DAT`, a `GAME.DAT`, or a PS-X EXE. **Also what you get on the fixed installer ISO**, which has `IN/5G` instead of `GAME.DAT` | For the installer ISO, extract `IN/5G` and check that |
| `program loads at ..., expected 0x80010000` | A PS-X EXE that isn't the 5thMIX game program (for example a `PSX.EXE` installer) | Point it at `GAME.DAT` |
| `give --seconds, --freeze, --style-seconds, --character-seconds or --stock` | `apply` or `lua` without a timer option | Add one |
| `--stock puts every timer back; don't combine it with other options` | `--stock` with a length or `--freeze` | Use `--stock` alone, then apply the lengths you want |
| `--seconds must be 1/60 .. 546` (or `--style-seconds`, `--character-seconds`) | Out of range (the immediates are signed 16-bit) | Pick 1 to 546 |
| `note: the display stops at 99 ...` (warning) | More than 99 s: it shows 99 until fewer than 99 s remain | Nothing; it works |

### `unlock.py`

| Message | Meaning | What to do |
|---|---|---|
| `not GAME.DAT or a PS-X EXE` | The file isn't 16 MB with a PS-X EXE at `0x60000`, nor a bare EXE. **`unlock.py` doesn't read `.bin`/`.iso`** | Extract `GAME.DAT` first |
| `unexpected words at the unlock getter (unknown: ...); not 5thMIX GCA27JAA?` | The two words aren't stock or unlocked | Use an unmodified 5thMIX `GAME.DAT` |
| `check` prints `bad blocks [...]` | The image's checksums don't match | See ERROR 177 above |

### `cdimage.py` (through `wheeltimer.py` on a disc)

| Message | Meaning |
|---|---|
| `...: size is not a whole number of 2352-byte sectors` (or 2048) | Not a plain single-track image (a multi-track `.bin`, a truncated rip, or a different format) |
| `in-place replacement needs the same size` | Internal: `GAME.DAT` can only be replaced by 16 MB |
| `no ISO 9660 volume` | The image has no file system at sector 16 |

## Building the disc

| Message or symptom | Cause | Fix |
|---|---|---|
| `no SuperDisc PSX.EXE: set DDRFIX_SUPERDISC to the DVD image or a PSX.EXE, or put PSX.EXE in Source/superdisc/` | None of the candidates exists | Put the DVD's `PSX.EXE` in `Source/superdisc/` or set `DDRFIX_SUPERDISC` |
| `installer: not the SuperDisc DVD installer ({...})` or `installer: menu code not recognised` | The `PSX.EXE` isn't the SuperDisc DVD's (often: the 5thMIX CD's own `PSX.EXE`, 376,832 bytes, was used) | Use the DVD's (329,728 bytes; `python lib/k573tools/k573/installer.py list Source/superdisc/PSX.EXE` lists its 13 mixes) |
| `unexpected default image path in PSX.EXE: ...` | The EXE's `0x80300454` doesn't hold `/cdrom/IN/8G` | Same: use the unmodified DVD `PSX.EXE` |
| `PSX.EXE loads at ..., not 0x80300000 (already has a graphical menu?)` | The EXE was taken from a disc this builder made | Use the DVD's original |
| `FileNotFoundError` for `...573 - DDR 5th Mix/DDR5thMix.bin` | The CD image isn't where the code expects it | Use exactly that folder and file name ([getting-started.md](getting-started.md#the-source-folder)) |
| `...: sector N isn't MODE1` | The `.bin` isn't a MODE1/2352 rip (MODE2, or audio tracks in the same file) | Re-rip as one MODE1/2352 track |
| `FileNotFoundError: ...chdman.exe` at the end | No MAME at `DDRFIX_MAME` (default `H:\Github\mame`) | Set `DDRFIX_MAME`, or add `--no-chd`. The ISO is already written when this happens; the `.json` report and (with `build5thfix.py`) the `.cue` are not |
| `ModuleNotFoundError: No module named 'PIL'` or `'numpy'` | Pillow/numpy missing for the graphical menu | `pip install pillow numpy`, or `--text-menu` |
| `ffmpeg` not found | `makedisc.py --video FILE` with a video file | Install ffmpeg, give a folder of PNGs instead, or leave `--video` out |
| `the program reads N files that aren't on the disc: [...]` | A patched program names files in `DAT/` that the disc doesn't have | Supply them with `--cd-add 5th=DIR` |
| `installer: titles are 1-28 printable ASCII characters` | `--title` too long or non-ASCII | Shorten it |
| `the menu strings don't fit` | Too many or too long titles (multi-entry use only) | Shorter titles |
| The first build is slow | The `.bin` → `.iso` conversion and the menu video encoding run once, then are cached in `Source/work/` | Wait; later builds reuse them |
| A changed `.bin` isn't picked up | `Source/work/DDR5thMix.iso` is rebuilt only when the `.bin` is newer | Delete `Source/work/DDR5thMix.iso` |
| "2 literal CD paths, all on the disc" but the `.json` lists `unplaced_paths` | The two `/MOV/4THMOV*.SBS` strings are in a folder that isn't on the disc (nor on the stock CD); the console line counts them anyway | Nothing; see [architecture.md](architecture.md#the-cd-paths) |
| `GAME_<N>.DAT` files pile up in `Source/out/fix/` | One per `--seconds` value you built | Delete the ones you don't need |

## MAME

### The stock 5thMIX CD won't boot in MAME

MAME's 5thMIX driver (`ddr5m`) needs the security cassette's dump, which this project doesn't
have. That's why the tests use DDRShine's `ddrshine` machine (System 573, digital I/O, 32 MB card
in slot 2, no cassette) and install through the SuperDisc installer, which doesn't check a
cassette. The patched `.bin` (`wheeltimer.py apply` on your CD) can't be booted in MAME for the
same reason. This repo has no cassette bypass and won't have one.

### Warnings in every MAME log

```
Warning: -video none doesn't make much sense without -seconds_to_run
hd6473644h.18e NOT FOUND (NO GOOD DUMP KNOWN) (tried in ddrshine sys573)
digital-id.bin WRONG CHECKSUMS:
    EXPECTED: CRC(2b977f4d) SHA1(2b108a56653f91cb3351718c45dfcf979bc35ef1)
       FOUND: CRC(b5166d51) SHA1(20df678f33e9aefffc8a11aa4d1792b7cd3c26fe)
WARNING: the machine might not run correctly.
```

All expected on the `ddrshine` machine, and every passing test had them. The first is because
the scripts end the run themselves. The `hd6473644h.18e` and `digital-id.bin` lines are about
the machine's ROM set (an undumped microcontroller and the digital I/O board's ID), not about
your disc. They don't stop the installer or the game.

### `rc 0` but the pictures are wrong

`tools/disc/mametest.py` reports MAME's exit code; MAME exits normally whenever the script stops
it. The contact sheets are the test: look at them.

## The MAME test harnesses

### The wheel doesn't move when the harness presses the pad arrows

5thMIX's Select Music wheel is moved by the **cabinet's select buttons**, not the dance-pad
arrows. In MAME: **P1 Button 3 moves forward, P1 Button 2 moves back**. In
`tools/disc/mametest.py --seq` that's `X` (forward) and `B` (back); `L D U R` are the pad. In
`tools/mametest.py --moves`, `R` is P1 Button 2 and `L` is P1 Button 1: in the freeze run the
`R` presses moved the wheel (song 97 → 93 → 92) and the `L` press didn't move it. The letters are
names, not directions.

### The installer test picks the wrong menu entry

`lua/install.lua` presses P1 Button 2 (which steps the cursor back) `DDRS_MIX_PRESSES` times
and then Start; `mametest.py` computes the count from the disc's `.json` with
`installer.presses_for`. On the graphical menu it also presses Start on "INSTALL MIX?"
(`DDRS_CONFIRM=1`, set when the `.json` says `"menu_style": "graphical"`). Keep the `.json` next
to the `.chd`; if you rebuild one, rebuild both.

### Timer tests: `tools/mametest.py run` fails at once

`run` copies `Source/mame/nvram-installed/`, made by `tools/mametest.py install --chd DVD.chd`.
Run `install` first. It also looks for MAME in `DDR_MAME` (not `DDRFIX_MAME`, which the disc
tools use), default `H:\Github\mame`, and by default uses DDRShine's
`tools/mame/lua/install.lua` (`--install-lua` to use another copy, such as
`lib/k573tools/mame/lua/install.lua`).

### The first boot after install shows the old game state

Both harnesses hold TEST for the first 8 emulated seconds (`DDRFIX_TEST_HOLD` /
`DDRS_TEST_HOLD`), which resets the backup memory as on a cabinet. `tools/disc/mametest.py
--skip-install` boots the flash already in `OUT/nvram`; without it, `OUT` is wiped and the
install runs again on an empty machine.

### Runs take long

The install run is 900 emulated seconds (about 100 s at ~880 % speed on the author's PC); the
boot run is `--stop` emulated seconds (240 s took about 35 s). `DDRFIX_MAME_TIMEOUT` (default
3600 s) kills a run that hangs.
