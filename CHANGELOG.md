# Changelog

All notable changes, newest first. Dates are commit dates. There are no tagged releases; the
disc is always built from your own CD with the current tools.

## Unreleased

### Style and character select timers (optional)

- `tools/wheeltimer.py`: `--style-seconds N` and `--character-seconds N` change the 15 s timers
  of SELECT STYLE (`FUN_8009051c`, 7 sites) and SELECT CHARACTER (`FUN_80091fec`, 6 sites). A
  screen without its option keeps the input image's value; `--stock` now resets all three timers.
  `check` prints a second line with the two screens. `tools/disc/build5thfix.py` passes both
  options through. **The shipped disc is unchanged** (60 s wheel, 15 s style and character).
- Checked in MAME with a 30 s / 45 s test disc (install, boot, both screens time out and move on);
  that run also confirmed which function is which screen.
- [faq.md](docs/faq.md): the seventh character slot is one hidden character per player.

### Character research notes

- New [characters.md](docs/characters.md): research only, no tool changes. The roster (14
  characters, 7 per player), the per-character `.cmd` model and `.cmt` texture, the shared
  skeleton and motion files, the program tables, and a four-level plan from reskin to a 15th
  character.

### Documentation pass

No change to what the tools do.

- New docs: [getting-started.md](docs/getting-started.md) (from an empty clone to a burned disc),
  [architecture.md](docs/architecture.md) (pipeline, modules, formats),
  [address-reference.md](docs/address-reference.md) (every address and constant),
  [troubleshooting.md](docs/troubleshooting.md), [faq.md](docs/faq.md),
  [glossary.md](docs/glossary.md), and this changelog.
- Docstrings for every public function, usage examples in every tool's module docstring, and
  comments on the non-obvious logic (checksum rebalancing, EDC/ECC, the instruction checks).
- Corrected stale statements: `checksum.dat` is enforced by 5thMIX's flash boot shell at every
  boot (some docstrings still said nothing enforces it, and `wheel-timer.md` guessed that the
  CD installer probably checks it); the freeze test's `L` press
  didn't move the wheel; `tools/mame/wheeltimer.lua`'s `DDRS_PATCH` format and the `lua`
  subcommand name; `/CARD.DAT` has three copies in the onboard image (not all in the program);
  5thMIX's image does hold two literal paths (`/MOV/4THMOV*.SBS`); the last 3rd-mix mention.
- `wheel-timer.md`'s "not verified" list updated now that the installer disc boots the patched
  program in MAME.

## 2026-12-26: `0eb6d4d` Disc builder: 5thMIX only

- `tools/disc/makedisc.py`, `cdpaths.py`, `mametest.py`: removed the 3rd-mix games, their
  presets and `selftest`, which belong to DDR3rdMixFix. `--preset 5th` is the only preset.
- A rebuild gives the same disc as before (only the ISO timestamps differ).

## 2026-12-26: `b8742fe` 60 s song wheel, 1st PASS unlocked, SuperDisc-style installer disc

The first working version.

- `tools/wheeltimer.py`: the Select Music timer (15 immediates in `FUN_8008c208`), `--seconds`,
  `--freeze` (event-mode style), `--stock`, `check`, and `lua` for the MAME RAM patch. Works on
  the `.bin`, an `.iso`, `GAME.DAT` or the bare program; a `.bin` gets fresh EDC/ECC
  (`tools/cdimage.py`).
- `tools/unlock.py`: the 1st PASS getter returns `0x1ff`, opening the nine songs and the hidden
  character from the first boot.
- `tools/flashsum.py`: `checksum.dat` reseal, after MAME showed ERROR 177 on an unsealed image.
- `tools/disc/`: the installer disc builder, adapted from DDRShine: one menu entry, the
  graphical menu, image path patches, reseal, ISO, CHD, `.cue`, size report;
  `build5thfix.py` for the whole build in one command.
- MAME tests: `tools/mametest.py` + `tools/mame/wheeltimer.lua` (timer in RAM on the SuperDisc's
  5thMIX: stock 20 s, 60 s, freeze) and `tools/disc/mametest.py` + `lua/` (install the disc,
  boot, play).
- Docs: `README.md`, `docs/installer.md`, `docs/wheel-timer.md`, `docs/unlocks.md`, and three
  MAME screenshots in `docs/images/`.

## 2026-12-26: `f58b2cd` Initial commit

- README stub and `.gitignore` (`Source/` is ignored).
