# FAQ

Short answers, with links to the long ones. See also [troubleshooting.md](troubleshooting.md)
for errors and [getting-started.md](getting-started.md) for the build.

## Contents

- [Has this been tested on a real cabinet?](#has-this-been-tested-on-a-real-cabinet)
- [Can I have a different timer length?](#can-i-have-a-different-timer-length)
- [Can I turn the timer off?](#can-i-turn-the-timer-off)
- [Can I keep the 1st PASS songs locked?](#can-i-keep-the-1st-pass-songs-locked)
- [How do I go back to stock?](#how-do-i-go-back-to-stock)
- [Which hidden character is the seventh slot?](#which-hidden-character-is-the-seventh-slot)
- [My cabinet has a DS1225AB instead of the M48T58. Does that matter?](#my-cabinet-has-a-ds1225ab-instead-of-the-m48t58-does-that-matter)
- [Does my security cassette matter?](#does-my-security-cassette-matter)
- [Can you send me the disc image?](#can-you-send-me-the-disc-image)
- [Do I need the SuperDisc?](#do-i-need-the-superdisc)
- [Can I patch my 5thMIX CD directly instead of making an installer disc?](#can-i-patch-my-5thmix-cd-directly-instead-of-making-an-installer-disc)
- [Does the timer change affect other screens, courses or event mode?](#does-the-timer-change-affect-other-screens-courses-or-event-mode)
- [Will the 1st PASS password still work?](#will-the-1st-pass-password-still-work)
- [Why does the disc have to stay in the drive?](#why-does-the-disc-have-to-stay-in-the-drive)
- [Will it work on other 5thMIX versions?](#will-it-work-on-other-5thmix-versions)
- [Why a CD-R? Will a DVD-R work?](#why-a-cd-r-will-a-dvd-r-work)

## Has this been tested on a real cabinet?

No. Everything was tested in MAME, on DDRShine's `ddrshine` machine (System 573, digital I/O,
32 MB PC card in slot 2, no security cassette), with an empty flash each time: install, boot,
the CHECKSUM screen, the 60 s countdown to 00, all nine songs on the wheel, a song playing. Real
CD drives, CD-R media, the graphical menu on real hardware and the cassette question are open
([installer.md](installer.md#not-verified-open-questions)). Reports are welcome.

## Can I have a different timer length?

Yes, 1 to 546 seconds:

```
python tools/disc/build5thfix.py --seconds 90
```

The display only has two digits, so above 99 it shows 99 until fewer than 99 seconds are left.
The value is rounded to whole frames (1/60 s). Stock is 20. Details:
[wheel-timer.md](wheel-timer.md).

The 15 s SELECT STYLE and SELECT CHARACTER screens before it can be changed the same way, and are
left at stock unless you ask:

```
python tools/disc/build5thfix.py --style-seconds 30 --character-seconds 30
```

## Can I turn the timer off?

`tools/wheeltimer.py --freeze` holds the timer the way event mode does: it never runs out, and
Start still picks a song. `build5thfix.py` has no `--freeze` option, so run the steps by hand
(from [installer.md](installer.md#step-by-step)):

```
python tools/wheeltimer.py apply Source/out/fix/GAME_stock.DAT Source/out/fix/GAME_frozen.DAT --freeze
python tools/unlock.py apply Source/out/fix/GAME_frozen.DAT Source/out/fix/GAME.DAT
python tools/disc/makedisc.py build --preset 5th --onboard 5th=Source/out/fix/GAME.DAT \
    --title "5th=DDR 5thMIX FIX" --out Source/out/DDR5thMixFix.iso
```

(`GAME_stock.DAT` is written by any `build5thfix.py` run; step 1 of the by-hand build also makes
it.) The screen then shows 99 all the time; `--freeze --seconds 20` shows 20 instead (that
variant wasn't run in MAME). The frozen timer was tested in MAME with the RAM patch (four
minutes at 99), not as a built disc. Event mode in the operator menu does the same on a stock
game, along with its other effects.

## Can I keep the 1st PASS songs locked?

Yes: `python tools/disc/build5thfix.py --no-unlock`. You get the 60 s timer only, and the songs
can still be unlocked the stock way with the operator password ([unlocks.md](unlocks.md#how-the-stock-game-does-it-for-the-record)).

## How do I go back to stock?

Install from your original 5thMIX CD the way you normally would. On a cabinet the game lives in
the flash and the PC card, so reinstalling replaces this one completely. Hold TEST on the first
boot afterwards.

If you'd rather use the same installer disc style, build a disc without the fixes:

```
python tools/disc/makedisc.py build --preset 5th --out Source/discs/5th-stock/5th-stock.iso
```

It holds your CD's `GAME.DAT` with only the two image path patches (and the checksum reseal);
it was tested in MAME (installs, boots, Select Music shows 20). Each patch can also be
reversed on a file: `wheeltimer.py apply IN OUT --stock` and `unlock.py apply IN OUT --stock`
(the `--stock` timer gives back a byte-identical program).

## Which hidden character is the seventh slot?

With the unlock, character select shows a seventh slot that the stock game doesn't
([picture](images/character-select-stock-vs-fixed.png)). RemyWiki says the 1st PASS opens two
hidden characters, NAOKI and N.M.R. There is one per player: the seventh slot holds one of them on
player 1's side and the other on player 2's, which is why only one extra slot appears. The program
offers them from `FUN_80091e40` when the unlock mask isn't 0 (`FUN_80083a98` / `FUN_800a0a4c`).
The slot tables say NAOKI is player 1's and N.M.R. player 2's
([characters.md](characters.md#the-roster)); the MAME test didn't move the cursor onto the slot.

## My cabinet has a DS1225AB instead of the M48T58. Does that matter?

**Untested; it's an open question.** The 573 normally has an M48T58 timekeeper: 8 KB of
battery-backed RAM plus a real-time clock. Some cabinets, including the author's, have a Dallas
DS1225AB in that socket instead: an 8 KB nonvolatile SRAM with no clock, so whatever the game
reads as the clock won't tick. Nothing in this repo touches the clock or the backup format:
the unlock is a program patch and writes nothing to the backup. But how 5thMIX itself behaves
with a clock that doesn't run (at install, at the TEST-held first boot, in play, in any
time-based feature) was not investigated. Reports from such a cabinet are welcome.

## Does my security cassette matter?

Unknown. The SuperDisc installer doesn't check one, and the MAME machine has none, so the
install and the game ran without a cassette. On a cabinet, use whatever cassette your 5thMIX
setup already uses. (This repo doesn't and won't contain anything that bypasses a cassette.)

## Can you send me the disc image?

No. The disc is made from Konami's data, so it isn't hosted or sent anywhere. The repo has the tools;
you bring your own 5thMIX CD and SuperDisc DVD.

## Do I need the SuperDisc?

Only its installer program, `PSX.EXE` (329,728 bytes). The menu, the install-from-CD and the
run-from-the-same-disc trick all build on it. Without it, there's no installer disc; the patch
tools still work on `GAME.DAT` and on your `.bin`.

## Can I patch my 5thMIX CD directly instead of making an installer disc?

The tool can: `python tools/wheeltimer.py apply "Source/573 - DDR 5th Mix/DDR5thMix.bin"
Source/out/DDR5thMix-wheel60.bin --seconds 60` gives a `.bin` + `.cue` with the timer changed
(EDC/ECC and checksums fixed). `unlock.py` doesn't take a `.bin`, so that route gives the timer
only. **That patched CD has never been booted**: its own installer needs the security cassette
in MAME, and it hasn't been tried on a cabinet. The installer disc is the tested route.

## Does the timer change affect other screens, courses or event mode?

Only Select Music, unless you ask. The 15 s screens before it (style and character select) have
their own timers, which `--style-seconds` and `--character-seconds` change; the shipped disc
leaves them at 15 ([wheel-timer.md](wheel-timer.md#the-style-and-character-timers-optional)).
Other screens with 20 s timers use different code and aren't changed
([wheel-timer.md](wheel-timer.md#other-timers-not-changed)).
Event mode still freezes Select Music as before. Only the first stage of a one-player credit was
run in MAME; every Select Music visit uses the same function.

## Will the 1st PASS password still work?

The password screen still runs and still stores the pass, and INITIALIZE still clears it. They
just don't change anything any more, because the patched getter always answers "all nine".

## Why does the disc have to stay in the drive?

5thMIX runs from flash, but it loads its songs and other data from the CD's `DAT` folder at boot
("NOW LOADING") and while you play. That's how the stock game works too.

## Will it work on other 5thMIX versions?

The addresses come from GCA27 JAA (the user's CD) and match the SuperDisc's 5thMIX at every
patched site. Every tool checks every word before changing it, so on a different program it
stops with an error instead of patching the wrong place. No other version has been tried.

## Why a CD-R? Will a DVD-R work?

The disc is 262 MB, so any CD-R holds it, and 573 cabinets have CD drives. The image also fits
a DVD-R, which is how the SuperDisc ships, but whether your cabinet's drive reads DVD-R is a
question about the drive.
