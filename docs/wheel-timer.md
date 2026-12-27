# Select Music timer (song wheel)

5thMIX gives you 20 seconds on Select Music. When the time runs out, the highlighted song is picked.
The timer is a hard-coded constant in the program. It is not an operator setting, and nothing on the
disc outside the program changes it. `tools/wheeltimer.py` changes it to any length up to 546 s, or
freezes it. The installer disc ([installer.md](installer.md)) ships with 60 s.

The two screens before it, SELECT STYLE and SELECT CHARACTER, have 15 s timers of their own. The
same tool can change those too (`--style-seconds`, `--character-seconds`), but the shipped disc
leaves them at stock: see [The style and character timers](#the-style-and-character-timers-optional).

![Select Music in MAME on the fixed disc, timer at 60](images/select-music-60s.png)

*The fixed disc in MAME: Select Music has just opened and the timer reads 60. The highlighted
song, Abyss, is one of the nine 1st PASS songs ([unlocks.md](unlocks.md)).*

See also: [address-reference.md](address-reference.md#select-music-timer-toolswheeltimerpy) for
every site in one table, [faq.md](faq.md#can-i-turn-the-timer-off) for using `--freeze` on the
disc, and [troubleshooting.md](troubleshooting.md#wheeltimerpy) for the tool's errors.

```
python tools/wheeltimer.py check "Source/573 - DDR 5th Mix/DDR5thMix.bin"
python tools/wheeltimer.py apply "Source/573 - DDR 5th Mix/DDR5thMix.bin" Source/out/DDR5thMix-wheel60.bin --seconds 60
python tools/wheeltimer.py apply IN.bin OUT.bin --freeze                # never runs out, shows 99
python tools/wheeltimer.py apply IN.bin OUT.bin --freeze --seconds 20   # never runs out, shows 20 (not run in MAME)
python tools/wheeltimer.py apply IN.bin OUT.bin --style-seconds 30 --character-seconds 30
python tools/wheeltimer.py apply IN.bin OUT.bin --stock                 # every timer back to stock
```

The input can be the CD image (`.bin` from the `.cue`, or a 2048-byte `.iso`), `GAME.DAT`, or the
bare PS-X EXE. For a `.bin`, the tool also writes a matching `.cue` next to the output. It can't
read the finished installer ISO, which has `IN/5G` instead of `GAME.DAT`
([getting-started.md](getting-started.md#step-5-check-the-result) shows how to check that).

`check` prints, for example:

```
Source/out/fix/GAME.DAT: flash; Select Music timer: limit 3600 frames = 60 s
style select timer: stock (900 frames = 15 s); character select timer: stock (900 frames = 15 s)
flash checksums: all blocks match
```

and `apply ... --seconds 60` on the stock `GAME.DAT` prints
`15 words changed; Select Music limit 3600 frames = 60 s; style stock (900 frames = 15 s); character stock (900 frames = 15 s); flash checksums resealed (blocks [6] + 0x7f)`,
then runs `check` on the output.

## Where the program is

| What | Where |
|---|---|
| Disc | `Source/573 - DDR 5th Mix/DDR5thMix.bin`, one MODE1/2352 track: `GAME.DAT` (16 MB onboard flash image, LBA 119152), `CARD.DAT` (32 MB PC card image, LBA 27), `PSX.EXE` (the boot/installer, LBA 118968), `DAT/` (audio) |
| Program | `GAME.DAT` 0x60000: PS-X EXE header; code from 0x60800, loaded at 0x80010000, 0xC7800 bytes, entry 0x80017d84. File offset = 0x60800 + (address − 0x80010000) |
| Flash checksums | `GAME.DAT` 0xFE0000, 8 KB `checksum.dat`. On the user's disc every block matches. |

The SuperDisc's 5thMIX (`5G`, which DDRShine has studied) is the same program with 416 bytes
changed: menu strings (UNLOCK CODES and a MAX UNLOCK code), file paths (`/IN/5C`, `/5TH/`), some
forced flags, and a rewritten function at 0x800b400c. None of those bytes is in the Select Music
code, and every timer site below holds the same word in both. That is why the MAME test, which runs the
SuperDisc build, also covers the user's disc.

## How the timer works

- **The counter.** `0x800d8c7c` (u32) counts the frames since the current screen opened. The main
  loop `FUN_8001c8bc` adds 1 every frame and then runs the current session state. Select Music's
  enter function `FUN_80026748` sets the counter to 0. The game runs at 60 frames per second.
- **The limit.** Select Music's update function `FUN_8008c208` compares the counter with the limit
  0x4b0 = 1200 frames, which is 20 s:
  - On screen it shows `min(99, ceil((limit - counter) / 60))` (`FUN_800834d8(.., counter, limit, 99, 60, ..)`).
    The same function plays the countdown beep for the last 5 seconds.
  - When the counter reaches limit + 1, time is up. The game sets the counter back to the limit and,
    once the wheel has stopped, picks the highlighted song.
  - Pressing Start on a song sets the counter to the limit (`0x8008dde4`). When the counter equals
    the limit and a song has been picked, the function returns 2 (`0x8008de04`).
  - While the screen slides in (`param_1[2]` > 0), the counter is held, which is why the stock timer
    really lasts about 22.7 s from when the wheel appears.
- **Where the limit lives.** It is an immediate operand in 15 instructions of `FUN_8008c208`:
  12 hold the limit and 3 hold limit + 1. The tool's `SITES` table lists each address with its stock
  word. Nothing else in the program uses it, and there's no table or setting.

| Address | Stock word | Instruction |
|---|---|---|
| 0x8008c320, 0x8008c380, 0x8008c3cc | 0x240204b0 | `li v0, 0x4b0`: timer digits (arg 5 of the draw call `FUN_80084d74`) |
| 0x8008c664, 0x8008c698 | 0x240204b1 | `li v0, 0x4b1`: time up? |
| 0x8008c66c, 0x8008c6b8 | 0x240204b0 | `li v0, 0x4b0`: counter := limit |
| 0x8008c6d4 | 0x284204b1 | `slti v0, v0, 0x4b1` |
| 0x8008c70c, 0x8008c744, 0x8008c7b0, 0x8008ca28, 0x8008d4b0 | 0x240704b0 | `li a3, 0x4b0`: limit argument of `FUN_800834d8` |
| 0x8008dde4 | 0x240304b0 | `li v1, 0x4b0`: Start pressed |
| 0x8008de04 | 0x240204b0 | `li v0, 0x4b0`: song chosen |

**Changing the length.** Set all 15 immediates to the new limit (limit + 1 at the three marked
sites). The immediates are signed 16-bit numbers, so the limit can go up to 0x7ffe frames, about
546 s. The display stops at 99, so a longer limit shows 99 until fewer than 99 seconds are left.

**Event mode already freezes the timer.** The operator's event-mode flag is `0x800d8c9b`, which the
game sets from config bit 0x1000. When it is on:

- `FUN_800267d0` (session state 3, Select Music) takes 1 back off the counter on every frame the
  screen stays open (`0x80026810`).
- `FUN_8008c208` skips its own intro hold (`0x8008c6e8`).
- `FUN_800834d8` shows 99.

`--freeze` changes the two `lb v0, 0x800d8c9b` reads at `0x80026810` and `0x8008c6e8` (0x80428c9b)
to `li v0, 1` (0x24020001). The counter then behaves exactly as in event mode, but nothing else that
event mode changes is turned on. The display shows the limit, not 99, so `--freeze` alone sets the
limit to 99 s to give the familiar 99. Start still picks a song.

**Flash checksums.** `apply` reseals `checksum.dat` (`tools/flashsum.py`, copied from DDRShine). A
60 s patch changes block 6, and block 0x7f is rebalanced in its 0xFF padding. On the SuperDisc's
EXTREME-engine mixes nothing enforces these sums; only the test menu's FLASH ROM CHECK compares
them. **5thMIX does enforce them:** its flash boot shell checks every block at power-on and stops
with ERROR 177 "Checksum error ... reinstall CD-ROM" on a mismatch (seen in MAME before the
builder resealed; [installer.md](installer.md#flash-checksums-matter-on-5thmix)). The resealed
image passes that check (`check` reports "all blocks match"; the installed disc boots with
CHECKSUM all OK). The format is in [architecture.md](architecture.md#bootchecksumdat).

**Disc.** `GAME.DAT` is rewritten in place, in the same sectors. Every changed raw sector gets new
EDC and ECC (`tools/cdimage.py`; the code reproduces the stock sectors exactly). A 60 s patch
changes 8 sectors (LBAs 119593-119596 around the timer code, and 127280, 127283, 127310 and
127311 in `checksum.dat` and its padding; checked against `Source/out/DDR5thMix-wheel60.bin`).

## The style and character timers (optional)

After Start (and the CAUTION screen) come SELECT STYLE and SELECT CHARACTER, 15 s each, then
Select Music. Both count the same shared counter (`0x800d8c7c`) against their own hard-coded
limit, 0x384 = 900 frames, in the same pattern as Select Music: three timer draws (the limit is
`FUN_80084d74`'s 5th argument), a "counter > limit: leave" test with limit + 1, a
"counter := limit" once a choice is made, and a final "counter == limit: done". When time runs
out, the highlighted style or character is taken. Neither screen has 5-second beeps or an
event-mode freeze.

| Screen | Function | Sites | Notes |
|---|---|---|---|
| SELECT STYLE | `FUN_8009051c` | 7 (6 limit, 1 limit + 1) | one extra `slti counter, limit`: time up, take the highlighted style |
| SELECT CHARACTER | `FUN_80091fec` | 6 (5 limit, 1 limit + 1) | session state 2; loops over both players |

Every address is in [address-reference.md](address-reference.md#style-and-character-select-timers).
`--style-seconds N` and `--character-seconds N` set them (1 to 546 s, like `--seconds`). A screen
whose option is left out keeps whatever the input image has, so `--seconds 90` on the shipped
`GAME.DAT` doesn't touch them, and `--stock` puts all three timers back. All 13 sites are in
flash block 7.

```
python tools/wheeltimer.py apply GAME_stock.DAT GAME_t.DAT --seconds 60 --style-seconds 30 --character-seconds 45
python tools/disc/build5thfix.py --style-seconds 30 --character-seconds 45 --out Source/out/test/x.iso
```

`build5thfix.py` passes both options through; without them the disc is the shipped one.

**Checked in MAME (2026-12-27).** A disc built with `--style-seconds 30 --character-seconds 45` was
installed on a fresh machine and booted, then left alone after one Start
(`tools/disc/mametest.py --seq "120:C,121:C,130:S"`, `Source/runs/scr-30-45/`). SELECT STYLE opened
at 30, counted down to 00 and moved on with SINGLE; SELECT CHARACTER opened at 45, counted down and
moved on; Select Music opened at 60 with the 1st PASS songs on top. That run is also what says
which function is which screen. The same run on the shipped disc (`Source/runs/scr-stock/`) counts
both screens down from 15.

![SELECT STYLE at 27 s left of 30, SELECT CHARACTER at 43 s left of 45](images/style-30s-character-45s.png)

*The test disc in MAME, a few seconds into each screen: style (30 s) and character (45 s).*

Not checked: two players, and a choice made before the time runs out on a changed timer (the
"counter := limit" path; it uses the same immediate as the rest).

## Other timers (not changed)

These were found but not checked on screen:

- `FUN_80094d34` uses its own local counter against 0x4b0 (20 s) at 0x80094da0, 0x800950d0 and
  0x80095228. It is some later screen.
- `FUN_80025d90` (0x80025e30/0x80025e3c) and `FUN_80024bf4` (0x80024ca0) compare the shared
  counter with 0x4b0 on other session states.

There are no course or nonstop screens in this list. `wheeltimer.py` touches only Select Music,
and the style and character screens when asked.

## Verified in MAME (2026-12-26)

There are two kinds of test. The first (below) patched the timer in RAM, before the installer
disc existed. The second installs and boots the finished installer disc with the patch in
flash: see [installer.md](installer.md#what-was-checked-in-mame). In that one, Select Music
opened at 60 and counted down to 00 with no input, then picked the highlighted song (Abyss),
which played.

### The RAM-patch test

The user's own CD can't be booted. Its MAME driver (`ddr5m`) needs the security cassette dump,
which we don't have. The test instead installs the SuperDisc's stock 5thMIX on DDRShine's `ddrshine`
machine, using the stock DVD CHD at `H:\Github\DDRShine\Source\agents\voice\newer\dvd.chd`. It then
applies the same words to RAM after boot (`tools/mame/wheeltimer.lua`, `DDRS_PATCH` from
`wheeltimer.py lua`), lets the timer run with no input, and logs the counter each second.
In every run Select Music opened 126.75 emulated seconds after power-on.

| Run | Result | Pictures (`Source/mame/`) |
|---|---|---|
| stock | opens showing 20; song picked 22.7 s after the wheel appears (2.7 s intro hold + 20 s) | `stock/sheet.png` |
| `--seconds 60` | opens showing 60, counts down to 01; song picked 62.7 s after the wheel appears; the song plays | `sec60/sheet.png` |
| `--freeze` | shows 99 for 4 minutes, counter held at 9; the two R presses (P1 Button 2) move the wheel (song 97 → 93 → 92), the L press (P1 Button 1) doesn't; Start at 240 s picks PARANOIA EVOLUTION, which plays | `freeze/sheet.png` |

All three are summarised in `Source/mame/review-wheel-timer.png`.

```
python tools/mametest.py install --chd <SuperDisc DVD .chd>        # once; MAME folder from DDR_MAME
python tools/mametest.py run --chd <...> --name sec60 --patch "$(python tools/wheeltimer.py lua --seconds 60)"
python tools/mametest.py run --chd <...> --name freeze --stop 420 --shot-every 20 \
    --patch "$(python tools/wheeltimer.py lua --freeze)" --moves "10:R,12:R,14:L,240:S"
```

The file-level patch was checked with tools only, not booted:

- `apply` on the user's `.bin` gives a disc whose `GAME.DAT` reads back with all 15 + 2 words
  patched and all flash checksums matching.
- The 8 changed sectors pass EDC/ECC.
- `--stock` restores a byte-identical program.

## Not verified / open questions

- **The patched 5thMIX CD (`wheeltimer.py apply` on the `.bin`) has not been booted anywhere.**
  It can't run in MAME (its installer needs the security cassette) and hasn't been tried on
  hardware. The same patched program does run: the installer disc installs and boots it in
  MAME. What's untested is 5thMIX's own CD installer with the patched `.bin`.
- **Applying it on a real cabinet.** To use a patched CD there, 5thMIX has to be reinstalled from it,
  because the game runs from onboard flash. Use the cabinet's normal CD install path: the
  installer's messages mention DIP-SW 4 and an installation cassette. The installer disc is the
  tested route ([installer.md](installer.md)). Nothing has been run on a real cabinet yet.
- **Later stages, 2-player and event mode on top of the patch.** Only the first stage of a 1-player
  credit was run. Every Select Music visit uses the same function, so the others should behave the
  same way.
- **The style and character timers** can be changed, but the shipped disc leaves them at 15 s.
  Only a one-player, hands-off run was made with them changed.
