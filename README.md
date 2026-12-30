# DDR5thMixFix

I fixed things that annoyed me about DDR 5thMIX.

> This has been tested on a real machine, and we found no issues. For any bugs or graphical inconsistencies, or feature requests, please use Github's Issues Tracker

5thMIX is a great mix. Its new circular song wheel and some great KONAMI originals are a big part of
that. But two things always bugged me:

1. **The song wheel gives you 20 seconds.** 122 songs on a slow-scrolling wheel, and the timer
   picks a song for you before you're halfway around. Now it's **60 seconds**.
2. **Nine songs are locked away behind an operator password.** The "1st PASS" songs (ABSOLUTE,
   THE CUBE, Abyss, Radical Faith and friends) only show up if someone goes into the test menu,
   finds a hidden screen with a button combo, and types `FQEOVXT-KCURWWJ`. Most machines never
   had it entered. Now they're **open from the first boot**, along with the hidden character.

![Select Music: 60 second timer, all nine 1st PASS songs at the top of the wheel](docs/images/select-music-60s-all-1st-pass-songs.png)

*The fixed game in MAME: the timer started at 60 (this frame is 16 seconds in) and the nine
1st PASS songs sit at the top of the wheel.*

Both fixes go on one bootable installer CD, built from **your own** 5thMIX CD with the SuperDisc
installer. Install it like any 573 mix, leave the disc in, play.

## What's here (and what isn't)

This repo has **tools and documentation only**. No Konami data is in it and none ever will be.
Every game file, extracted image and built disc lives in `Source/`, which is git-ignored. You bring
your own 5thMIX CD and your own SuperDisc DVD (for its installer program). I don't host the disc
image anywhere, so please don't ask.

## Quick start

```
# 1. Put your files in place
#    Source/573 - DDR 5th Mix/DDR5thMix.bin + .cue   (your 5thMIX CD, one MODE1/2352 track)
#    Source/superdisc/PSX.EXE                         (from your DDR SuperDisc DVD)

# 2. Build the disc: 60 s timer + 1st PASS unlocked
python tools/disc/build5thfix.py

# 3. Burn Source/out/DDR5thMixFix.iso to a CD-R (or use the .cue), then install it on the cabinet
```

The disc is about 262 MB, so it fits on any CD-R. Want a different timer? Use
`--seconds 90`, or `--no-unlock` to keep the 1st PASS locked. Everything is in
[docs/installer.md](docs/installer.md), including burning and the cabinet install
(DIP 4 off to install, on to play, hold TEST on the first boot).

First time? [docs/getting-started.md](docs/getting-started.md) goes from an empty clone to a
burned disc, with what each command should print. If something breaks, try
[docs/troubleshooting.md](docs/troubleshooting.md).

## The fixes

| Fix | What it changes | Tool | Docs |
|---|---|---|---|
| **60 second song wheel** | Select Music's 20 s limit (1,200 frames) is a number written into the program 15 times; all 15 become 3,600. `--freeze` instead holds the timer at 99 until you press Start | `tools/wheeltimer.py` | [docs/wheel-timer.md](docs/wheel-timer.md) |
| **1st PASS unlocked** | Every "is the pass registered?" check goes through one tiny function. It now answers "yes, all nine". Two instructions, nothing written to the backup memory | `tools/unlock.py` | [docs/unlocks.md](docs/unlocks.md) |
| **Installer disc** | Your 5thMIX CD plus the SuperDisc installer menu, with the file names and flash checksums fixed up so the installed game boots and runs from the same disc | `tools/disc/build5thfix.py` | [docs/installer.md](docs/installer.md) |

### The unlocked songs

| Title | Artist | BPM |
|---|---|---|
| ABSOLUTE | dj TAKA | 144 |
| DXY! | TaQ | 148 |
| Mr.T.(take me higher) | Risky Men feat.Asuka M | 128 |
| I Was The One | good-cool | 125 |
| Electro Tuned(the SubS mix) | TaQ | 125 |
| Abyss | dj TAKA | 142 |
| THE CUBE | DJ SUWAMI | 178 |
| Radical Faith | TaQ | 114 |
| サナ・モレッテ・ネ・エンテ | Togo Project feat.Sana | 90 |

They sort ahead of everything else with the 1st PASS icon, exactly as if an operator had entered
the password. The pass also opens hidden characters: character select gets a seventh slot
(NAOKI for player 1, N.M.R. for player 2; [docs/characters.md](docs/characters.md) has the details).

![Character select, stock (left) and fixed (right)](docs/images/character-select-stock-vs-fixed.png)

*Character select in MAME: stock on the left, fixed on the right, with a seventh character (top
row, fourth). I haven't confirmed which one it is yet.*

## How I know it works

All in MAME, on the System 573 machine from my DDRShine project, with an empty flash every time:

- **Install:** the disc boots to the installer menu, writes the onboard flash and the PC card, and
  ends with INSTALLATION COMPLETE.
- **Boot:** the CHECKSUM screen shows every chip OK and the game loads from the disc.
- **Timer:** Select Music opens at **60** and counts all the way down to **00** with nobody
  touching it. Then it picks the highlighted song, which plays.
- **Unlocks:** all nine 1st PASS songs are at the top of the wheel on a fresh install.
- **Stock comparison:** the stock disc built the same way opens at 20 and shows none of them.

**Not tested yet:** a real cabinet. Everything above is MAME. If you burn it and try it, I'd love to
hear how it goes. [docs/installer.md](docs/installer.md#not-verified-open-questions) lists what's
still unconfirmed: real CD drives, the graphical menu on real hardware, and whether your security
cassette matters. One more for my own cabinet: it has a Dallas DS1225AB (8 KB of NVSRAM, no
clock) where the M48T58 timekeeper should be, and I haven't tested how 5thMIX copes with a clock
that doesn't tick.

## Questions

The short versions; [docs/faq.md](docs/faq.md) has the rest.

- **Real cabinet?** Not yet. MAME only so far.
- **Another timer length?** `python tools/disc/build5thfix.py --seconds 90` (1 to 546; the
  display tops out at 99). No timer at all is `wheeltimer.py --freeze`, by hand.
- **Keep the 1st PASS locked?** `--no-unlock`.
- **Back to stock?** Install from your original 5thMIX CD like always.
- **Which character is the seventh slot?** RemyWiki says the pass opens NAOKI and N.M.R; I haven't
  checked which one shows up.
- **Can I have the disc image?** No. Bring your own CD.

## Docs

| Doc | What's in it |
|---|---|
| [docs/getting-started.md](docs/getting-started.md) | Start here: what you need, the `Source/` layout, every step from an empty clone to a burned disc, with expected output and timings |
| [docs/installer.md](docs/installer.md) | Building the disc (one command or step by step), what's on it, how the installer and the run-from-disc trick work, size budget, burning, cabinet install, every MAME run |
| [docs/wheel-timer.md](docs/wheel-timer.md) | How Select Music counts down: the frame counter, the 15 places the limit lives, event mode's freeze, the other screens' timers (15 s style and character select), what the tool patches |
| [docs/characters.md](docs/characters.md) | Research notes (work paused): the 14 characters and their files, the shared skeleton and dance moves, the character tables and select screen, and what reskinning or adding a character would take |
| [docs/unlocks.md](docs/unlocks.md) | The 1st PASS: the songs, how the stock game unlocks them (password and all), the unlock mask, the two-word patch and why it's done that way, what the SuperDisc's 5thMIX changed |
| [docs/architecture.md](docs/architecture.md) | How the pieces fit: the pipeline from CD to tested disc, every module, and the formats (CD sectors and EDC/ECC, `GAME.DAT`, PS-X EXE, `checksum.dat`, the installer menu, the CD paths) |
| [docs/address-reference.md](docs/address-reference.md) | Every patched address, word and constant in one place, with what it does |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Every error and pitfall seen: ERROR 177/113/151, tool messages, build problems, MAME warnings, the test harnesses' button quirks |
| [docs/faq.md](docs/faq.md) | Real cabinet, other timer lengths, freezing, keeping songs locked, going back to stock, the seventh character, the DS1225AB question |
| [docs/glossary.md](docs/glossary.md) | 573 and DDR terms used in the docs and code |
| [CHANGELOG.md](CHANGELOG.md) | What changed, commit by commit |

## Tools

| Tool | What it does |
|---|---|
| `tools/disc/build5thfix.py` | Builds the whole disc in one go: ISO, cue, CHD for MAME, JSON report |
| `tools/wheeltimer.py` | `apply IN OUT --seconds N` / `--freeze` / `--stock`, `check IMAGE`. Optional `--style-seconds` / `--character-seconds` for the 15 s screens before the wheel (left stock on the disc). Takes the `.bin`, an `.iso`, `GAME.DAT` or the bare program; checks every word before changing it |
| `tools/unlock.py` | `apply` opens the 1st PASS in a `GAME.DAT`; `check` reports whether an image has it |
| `tools/cdimage.py` | Replaces a file in place in a MODE1/2352 `.bin` or `.iso`, recomputing each sector's EDC/ECC |
| `tools/flashsum.py` | Recomputes `checksum.dat`, so the boot CHECKSUM screen stays all OK |
| `tools/disc/` | The installer disc builder (`makedisc.py`, `cdpaths.py`), ISO reader and writer, the SuperDisc menu (`installer.py`, `fancymenu.py`, `mdecvid.py`), the MAME install-and-boot test (`mametest.py`, `lua/`) |
| `tools/mametest.py`, `tools/mame/` | The MAME timer test that patches the SuperDisc's 5thMIX in RAM (`wheeltimer.py lua` makes the patch string) |

The command-line tools take `--help` (`installer.py`, `fancymenu.py` and `mdecvid.py` print
their usage when run without arguments), and every module starts with a docstring that explains
it, with examples. [docs/architecture.md](docs/architecture.md#modules) has the full list.

## Thanks

This builds on the reverse engineering in my DDRShine project (the 573 flash format, the
checksums, the SuperDisc installer and the MAME test harness). The tools copied from it keep their
attribution. The unlock list and password come from [RemyWiki](https://remywiki.com/AC_DDR_5th#Unlockable_Songs).

DanceDanceRevolution is a trademark of Konami. This is a fan project and isn't affiliated with or
endorsed by Konami.
