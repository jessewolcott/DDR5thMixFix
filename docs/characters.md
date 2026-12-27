# Characters (research notes, work paused)

What we know about 5thMIX's dancers, and what adding or changing one would take. **Nothing here is
implemented yet.** This is the starting point for picking the work back up: findings first, then
the plan, then the open questions.

Research date: 2026-12-27. Program addresses are for GCA27 JAA (`GAME.DAT` offset = `0x60800` +
(address − `0x80010000`)). File reads used DDR3rdMixFix's `tools/lib/ddrfs.py` (the flash file
system reader, which works on 5thMIX unchanged) on `Source/work/GAME.DAT` + `Source/work/CARD.DAT`.
Scratch output (rendered textures, an extracted `.cmd`) is in `Source/work/chara/`.

## Contents

- [The roster](#the-roster)
- [Files per character](#files-per-character)
- [Shared files: skeleton and dance moves](#shared-files-skeleton-and-dance-moves)
- [Program tables](#program-tables)
- [Character select](#character-select)
- [What adding a character would take](#what-adding-a-character-would-take)
- [Open questions](#open-questions)
- [How to reproduce the findings](#how-to-reproduce-the-findings)

## The roster

14 characters, two rosters of 7. Each player picks only from their own side. The 7th slot on each
side is the hidden 1st PASS character, offered only when the unlock mask isn't 0
([unlocks.md](unlocks.md)): **NAOKI for player 1, N.M.R. for player 2**. That is why the unlock
adds a single seventh slot rather than two.

| ID | File name | Display name | Height value | Side, slot |
|---|---|---|---|---|
| 0 | `afro5` | AFRO | 1000 | P1, 1 |
| 1 | `janet5` | JANET | 950 | P2, 1 |
| 2 | `rage5` | RAGE | 950 | P1, 2 |
| 3 | `emi5` | EMI | 850 | P2, 2 |
| 4 | `john5` | JOHNNY | 1000 | P1, 3 |
| 5 | `charm5` | CHARMY | 930 | P2, 3 |
| 6 | `robo5` | ROBO | 900 | P1, 4 |
| 7 | `zukin5a` | ZUKIN | 800 | P2, 4 |
| 8 | `uk` | UK | 1000 | P1, 5 |
| 9 | `girl` | GIRL | 950 | P2, 5 |
| 10 | `qp` | QP | 400 | P1, 6 |
| 11 | `hongkong` | HONG | 880 | P2, 6 |
| 12 | `naoki5` | NAOKI | 950 | P1, 7 (hidden) |
| 13 | `nmr2` | NMR | 950 | P2, 7 (hidden) |

The "height value" is a guess at its meaning: QP, the small one, is 400 while the rest are 800 to
1000. It could be a scale or a camera height; not traced.

## Files per character

Each character is two files on the **onboard** flash (device 0), both Konami-LZ compressed
(flags 1), named `data/chara/<name>/<name>.<ext>`. The program builds the paths from
`data/chara/` (`0x80013be8`), `/` and `.cmd` (`0x80013bf8`), and from `data/` + `.cmt`
(`0x800109b0`, `0x800109b8`).

| File | Unpacked | What it is |
|---|---|---|
| `<name>.cmd` | 44,312 to 47,080 bytes | The 3D model. **Format not decoded.** Starts `00000000 00000000 0000001c 0000001c..1f`: 28 (`0x1c`) matches the skeleton below; the second count is 28 to 31 and may include extra parts (accessories?) |
| `<name>.cmt` | 49,696 bytes, all 14 the same | One PlayStation **TIM**, 8 bpp with a 256-colour CLUT, 192 × 256 pixels. The texture atlas: four face expressions (normal, blink, smile, shout), skin and outfit pieces. Some atlases have unused cells marked 未使用 ("unused") |

A contact sheet of all 14 rendered textures is at `Source/work/chara/all_cmt.png` (local only:
it's game data, so it isn't in git; rerun the decoder described at the end to make it again).

The program also has the suffixes `_nm.cmt`, `_ta.cmt`, `_bk.cmt` (`0x800166e0`) next to
`para` and `/all.csq` (`0x800166c8`). None of `<name>_nm.cmt` etc. exist for the 14 characters,
so these belong to something else (maybe background or "para" movie data). Not traced.

## Shared files: skeleton and dance moves

| File | Size (packed) | What it seems to be |
|---|---|---|
| `data/chara/chara.lst` | 57 bytes | `0x1c` (28), then 28 byte pairs. Very likely the shared **28-part skeleton** (a parent index and one more byte per part) |
| `data/chara/chara.pos` | 102 bytes | Signed 16-bit values: probably part offsets or rest positions. Not decoded |
| `data/motion/<set>/<set>.cmm` | 40 to 65 KB | Dance motion sets, **shared by all characters**: `jazz1`, `hopping1`, `hiphop1`, `hiphop2`, `capoera1`, `normal` (names at `0x80013a84`..`0x80013ab4`) |
| `data/motion/inst/inst.cmm`, `data/chara/inst*/inst*.{tmd,lst,pos,cmt}` | | The "instructor" model for the how-to-play screens (`inst`, `inst_s`, `inst_d` = single, double?). Note these use real `.tmd` files |

**Why this matters:** if every character is a 28-part body on one skeleton and the dance moves
are separate shared files, then a new character needs only a model and a texture, with no
animation work, as long as the model fits that 28-part skeleton. This is still an inference from
the file shapes. Confirm it by decoding `chara.lst` and one `.cmd`.

## Program tables

All are fixed size, 14 entries, indexed by character ID.

| Address | GAME.DAT | Format | Content |
|---|---|---|---|
| `0x80010758` | `0x60F58` | 14 bytes | `0, 1, ..., 13` (an ID remap, identity in stock) |
| `0x80010768`..`0x800107d0` | `0x60F68` | strings | File names (`afro5` ... `nmr2`) |
| `0x800107dc` | `0x60FDC` | 14 × u32 | Pointers to the file names |
| `0x80010818` | `0x61018` | 14 × u16 | Height value (see the roster) |
| `0x80010834`..`0x800108a0` | `0x61034` | strings | Display names (`AFRO ` ... `NMR `) |
| `0x800108a4` | `0x610A4` | 14 × u32 | Pointers to the display names |
| `0x80016194` | `0x66994` | 7 × u32 | Player 1's slots: `0, 2, 4, 6, 8, 10, 12` |
| `0x800161b0` | `0x669B0` | 7 × u32 | Player 2's slots: `1, 3, 5, 7, 9, 11, 13` |
| `0x800161cc` | `0x669CC` | 2 × u32 | Each player's hidden character: `12`, `13` |
| `0x800161d4` | `0x669D4` | 14 × u32 | `0x47` .. `0x54`, one per character. Probably sprite or sound IDs (select-screen portraits? voices?). Not traced |

The chosen character is stored per player as a byte at `0x800d8c88 + 0x21` (the per-player
block is `0x9250` bytes long), written by SELECT CHARACTER from the slot tables.

## Character select

- `FUN_80091e40`, SELECT CHARACTER's enter function: sets 7 slots per player (`sh 7` at `+4`) and
  a "hidden allowed" flag at `+6`. The flag is 1 if `FUN_8009bea0` (the 1st PASS mask) is
  non-zero, or if a per-player check passes (`FUN_80083a98(player)`, then `FUN_800a0a4c` on its
  result; meaning not traced). When the flag is 0, the cursor skips the slot holding the
  player's hidden value (`0x800161cc`).
- `FUN_80091fec`, SELECT CHARACTER's update: the 15 s timer ([wheel-timer.md](wheel-timer.md#the-style-and-character-timers-optional)),
  and on exit copies each player's slot → character ID into the per-player byte above.
- The screen shows one big portrait and a grid of small faces. Where those portraits and the
  name graphics come from (a texture bank, maybe `data/tex/subbind.bin` / `rembind.bin`, or the
  `0x47`.. IDs) is **not found yet**.

## What adding a character would take

Four levels, easiest first. Each one builds on the one before.

| Level | Result | Work | Program changes |
|---|---|---|---|
| **1. Reskin** | An existing body with a new texture (new face, new outfit) | Small: PNG → 8 bpp TIM (192 × 256, ≤ 256 colours, same cell layout), Konami-LZ compress, replace `<name>.cmt` in the onboard flash and reseal the checksums | None |
| **2. Roster shuffle** | Any of the 14 characters on either side, e.g. NAOKI for player 2, or no hidden slots | Trivial: words in the slot tables (`0x80016194`, `0x800161b0`, `0x800161cc`) | A few words |
| **3. New model in an existing slot** | A genuinely new 3D character | Medium-large: decode `.cmd`, write an exporter (e.g. Blender → `.cmd`) that fits the 28-part skeleton, plus level 1 for its texture | None, if the new files fit |
| **4. A 15th character** | A new roster entry and an 8th slot | Large: level 3, plus relocating and growing every 14-entry table, a portrait and name graphic, and reworking the select screen's grid, cursor and layout for 8 slots | Many; same kind of relocation as DDR3rdMixFix's song merge |

**Suggested first step: level 1 as a proof of concept.** Retexture one character (an obvious
recolour is enough) and check it in MAME. It needs no code, and it proves the onboard flash file
replacement on 5thMIX, which levels 3 and 4 both depend on.

Tooling already available for level 1, in DDR3rdMixFix `tools/lib/` (copied from DDRShine):

- `ddrfs.py`: read the flash file table and files (`FlashFS(G, C).read(name)`); `khash()` for
  name hashes.
- `konami_lz.py`: decompress. Check whether it has a compressor; if not, storing the file
  uncompressed (flags 0) may work, size permitting.
- `flashw.py`: writes files into the flash file system and the table.
- `checksum.py` / `reseal.py`, and this repo's `tools/flashsum.py`: reseal `checksum.dat`
  (5thMIX's boot shell checks it at every boot; ERROR 177 otherwise).
- `tools/disc/build5thfix.py` + `tools/disc/mametest.py`: build and test the disc.

Things to check while doing level 1:

- The `.cmt` is the same size for every character, so a replacement of the same dimensions
  keeps the decompressed size (VRAM placement is decided by the program; the TIM's own
  coordinates are 0,0).
- If the compressed file grows, it may not fit where the old one was: see how `flashw.py`
  places files.

## Open questions

- The `.cmd` model format. Start from the header counts (`0x1c`, then 28 to 31) and compare with
  the `inst` model's real `.tmd`: the two may share primitive layouts.
- `chara.lst` (skeleton?) and `chara.pos` layouts.
- The meaning of the height value (`0x80010818`) and the `0x47`..`0x54` table (`0x800161d4`).
- Where the select-screen portraits and name graphics live.
- Whether any code assumes 14 characters beyond the tables above (random pick, versus, demo
  play, background dancers, the 2-player double character): search for `slti ..., 14` / `0xe`
  and for reads of the tables.
- What `_nm.cmt`, `_ta.cmt`, `_bk.cmt`, `para` and `/all.csq` are.

## How to reproduce the findings

```
# from the repo root; Source/work/ holds GAME.DAT and CARD.DAT from the user's CD
python -I - <<'EOF'
import sys, struct
sys.path.insert(0, r"H:/Github/DDR3rdMixFix/tools/lib")
from ddrfs import FlashFS
fs = FlashFS(open("Source/work/GAME.DAT", "rb").read(), open("Source/work/CARD.DAT", "rb").read())
for n in ["afro5", "naoki5", "nmr2"]:
    for ext in ("cmd", "cmt"):
        print(n, ext, fs.entry(f"data/chara/{n}/{n}.{ext}"), len(fs.read(f"data/chara/{n}/{n}.{ext}")))
print(fs.read("data/chara/chara.lst").hex(" "))
EOF
python Source/work/unlock/mdis.py 80091e40:110        # character select enter function
```

`fs.entry()` returns (sector, device, flags, packed size). The TIM decoder used to render the
textures is a dozen lines of Pillow: CLUT block, then 8 bpp pixels, 15-bit BGR colours.
