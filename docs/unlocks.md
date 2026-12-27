# The 1st PASS: 5thMIX's hidden songs, open from the start

Stock 5thMIX hides nine songs and one or two characters behind the "1st PASS", which the operator
had to type into a secret test-menu screen. `tools/unlock.py` makes the game behave as if the
pass were registered, so they're there from the first boot with no code. The installer disc
(`docs/installer.md`) ships with it.

![Select Music, 60 s timer, all nine 1st PASS songs at the top of the wheel](images/select-music-60s-all-1st-pass-songs.png)

*The fixed disc in MAME on a fresh install: the nine 1st PASS songs head the wheel, each with the
1st PASS icon. The timer reads 44 (60 s timer, 16 s in).*

See also: [address-reference.md](address-reference.md#1st-pass-unlock-toolsunlockpy) for the
words and constants, [faq.md](faq.md#can-i-keep-the-1st-pass-songs-locked) for building without
the unlock, and [troubleshooting.md](troubleshooting.md#unlockpy) for the tool's errors.

## The songs

When unlocked, they sort ahead of every other song and carry the 1st PASS icon (the green and
yellow leaf to the left of the title). The unlock index is the number the game stores in each
song's database record (below).

| Index | Code | Title | Artist | BPM |
|---|---|---|---|---|
| 1 | `abso` | ABSOLUTE | dj TAKA | 144 |
| 2 | `dxyy` | DXY! | TaQ | 148 |
| 3 | `mrtt` | Mr.T.(take me higher) | Risky Men feat.Asuka M | 128 |
| 4 | `iwas` | I Was The One | good-cool | 125 |
| 5 | `elec` | Electro Tuned(the SubS mix) | TaQ | 125 |
| 6 | `abys` | Abyss | dj TAKA | 142 |
| 7 | `cube` | THE CUBE | DJ SUWAMI | 178 |
| 8 | `radi` | Radical Faith | TaQ | 114 |
| 9 | `sana` | SANA MORETTE NE ENTE (サナ・モレッテ・ネ・エンテ) | Togo Project feat.Sana | 90 |

On the wheel they appear in this order: Abyss, SANA MORETTE NE ENTE, I Was The One,
Mr.T.(take me higher), ABSOLUTE, THE CUBE, DXY!, Radical Faith, Electro Tuned(the SubS mix)
(MAME, `Source/shots/select60_all9_t44.png`).

**Characters.** RemyWiki says the pass also opens two hidden characters, NAOKI and N.M.R. With the
patch, character select shows a seventh slot that stock doesn't
(`docs/images/character-select-stock-vs-fixed.png`). The test didn't move the cursor onto it, so
it hasn't been confirmed which character that is, or why only one slot appears.

![Character select, stock (left) and fixed (right)](images/character-select-stock-vs-fixed.png)

*Character select in MAME, stock game (left) and fixed game (right). The fixed game has a
seventh character: the fourth icon in the top row. Which hidden character it is hasn't been
confirmed ([faq.md](faq.md#which-hidden-character-is-the-seventh-slot)).*

## How the stock game does it (for the record)

From RemyWiki (https://remywiki.com/AC_DDR_5th#Unlockable_Songs) and matched against the program:

1. Enter the test menu, then GAME OPTIONS.
2. Hold the 1P down panel and SERVICE, and press 1P START. The SECRET menu appears with APPEND,
   INITIALIZE and EXIT (`0x8001381c` on).
3. APPEND, then INPUT PASSWORD: **`FQEOVXT-KCURWWJ`** (1P left/right moves between places, 1P
   START changes the character; hold START and press left to go backwards).
4. Hold 1P left + 1P right and press 1P START: REGISTRATION (or PASSWORD ERROR).
5. EXIT. Don't choose INITIALIZE, which clears the pass.

The SuperDisc's 5thMIX doesn't unlock anything. It relabels that secret menu ("SECRET" becomes
"UNLOCK CODES") and prints the password on the screen ("MAX UNLOCK = FQEOVXT-KCURWWJ" replaces
"INPUT PASSWORD"), so an operator can copy it. Its other changes force a set of operator-setting
checks of `0x80121370` to 1 (coin handling, not unlocks). See "Compared with the SuperDisc" below.

## How it works inside

All addresses are in the program in `GAME.DAT` (PS-X EXE at file offset `0x60000`, loaded at
`0x80010000`; file offset = `0x60800 + address - 0x80010000`). Read with capstone from the user's
5thMIX CD (GCA27 JAA). The analysis scripts are in `Source/work/unlock/` (not in git; `mdis.py`
disassembles the program).

**Which songs are hidden: the song database.** Each 48-byte record in `data/mdb/mdb.bin` has a
u16 at offset `0x1c`: the unlock index. It's 1-9 for the nine songs above and 0 for every other
record, and nothing else marks them (their flags and icon match other songs). The game copies
the record into a RAM song entry, where the same value is a word at `+0x1c`.

**The unlock mask.** A u32 at `0x801213ac` (`0x80121360 + 0x4c`, the operator-settings block that's
saved in the backup). Bit *n*-1 opens the song with index *n*.

| Function | What it does |
|---|---|
| `FUN_8009bea0` | Returns the mask: `lui v0, 0x8012` / `lw v0, 0x13ac(v0)`. It's the **only reader** of `0x801213ac` in the program |
| `FUN_8009b4c8` | Is this song locked? `index != 0 && !(mask & (1 << (index - 1)))`. The song lists call it through `FUN_8009b424` |
| `FUN_80091e40` (character select) | Calls `FUN_8009bea0`. If the mask isn't 0, the hidden characters are offered (`FUN_80083a98`/`FUN_800a0a4c`, two candidates) |
| `FUN_800ac938` (APPEND) | Decodes the typed password into a mask (`FUN_800aca64`), checks that each set bit belongs to a song in the list (record word `+0x1c` == bit + 1, over 0xa0 entries), then ORs it in: `FUN_8009bec0` (`lw/or/sw 0x4c(0x80121360)`). Success shows REGISTRATION, failure PASSWORD ERROR (the state `4(s2)` = 3 / 4 at `0x80040988`) |
| `FUN_8009beb0` (INITIALIZE) | `sw zero, 0x13ac(0x80120000)`: clears the mask |

## The patch

`FUN_8009bea0` returns `0x1ff` (bits 0-8: all nine songs; non-zero, so the characters too) instead
of reading the stored mask:

| Address | GAME.DAT offset | Stock | Patched |
|---|---|---|---|
| `0x8009bea0` | `0xEC6A0` | `3c028012` `lui v0, 0x8012` | `240201ff` `addiu v0, zero, 0x1ff` |
| `0x8009bea4` | `0xEC6A4` | `8c4213ac` `lw v0, 0x13ac(v0)` | `00000000` `nop` |

Why this way:

- **One getter, two words.** Every place that asks "is the pass registered?" goes through this one
  function, so no song list, sort or character screen needs changing. The songs show up exactly
  as a registered pass shows them, sorted first with the 1st PASS icon.
- **Nothing is written to the backup.** The stored mask, the password screen and INITIALIZE all
  still work; they just stop mattering. A fresh install with TEST held at boot shows the songs
  right away.
- **The alternative,** zeroing the unlock index in the nine mdb records, would also show the songs,
  but as ordinary songs in the normal sort, without the 1st PASS group or the characters. It would
  also mean decrypting, recompressing and re-storing `mdb.bin` in the flash file system. Two words
  in the program are simpler and closer to what the game itself does with the pass.
- `0x1ff` rather than `0xffffffff`: no record uses an index above 9, so the result is the same,
  but `0x1ff` is the value a full pass sets.

The tool checks both stock words first and refuses anything else, then reseals
`boot/checksum.dat` (5thMIX's boot shell checks it: docs/installer.md).

```
python tools/unlock.py check Source/out/fix/GAME.DAT     # "1st PASS getter: unlocked", "all blocks match"
python tools/unlock.py apply IN.DAT OUT.DAT              # unlock (GAME.DAT or the bare PS-X EXE)
python tools/unlock.py apply IN.DAT OUT.DAT --stock      # put the stock getter back
```

`unlock.py` doesn't read a `.bin` or `.iso`; give it `GAME.DAT` (`build5thfix.py` extracts it to
`Source/out/fix/GAME_stock.DAT`). `apply` prints the new state and the nine songs:

```
Source/out/fix/GAME.DAT -> unlocked
  1 abso  ABSOLUTE / dj TAKA (144)
  ...
  9 sana  SANA MORETTE NE ENTE / Togo Project feat.Sana (90)
```

`unlock.py` and `wheeltimer.py` change different words, so they can be applied in either order.
`build5thfix.py` runs the timer first, then the unlock.

## Compared with the SuperDisc

The SuperDisc's 5thMIX program (`IN/5G` on the DVD) is the same program with 416 bytes changed.
None of them touches `FUN_8009bea0` or the mask:

| Change | Addresses |
|---|---|
| Menu text: "COIN OPTIONS" to "UNLOCK CODES"; "PRESS 1P RIGHT = SELECT OPTION" to "MAX UNLOCK = FQEOVXT-KCURWWJ", with the two secret-menu string pointers moved to them | `0x80011324`, `0x80011fe0`, `0x80040b68`-`0x80040d3c` |
| CD paths: `CARD.DAT` to `IN/5C`, `/DAT/` to `/5TH/` | `0x80012df1`, `0x80016fe5` |
| About 35 loads of `0x80121370` or of `+0x10` of an operator struct forced to `li v0, 1` | `0x8001f938` ... `0x8008f5b8` |
| A few calls and a rewritten function at `0x800b400c` | |

## Checked in MAME

The fixed disc (`Source/out/DDR5thMixFix.chd`, fresh flash, TEST held at boot): Select Music opens
with all nine songs at the top of the wheel, the timer at 60, and the 1st PASS icons. Scrolling with
the cabinet's select buttons shows all nine in one frame. A song plays (Abyss, chosen when the timer
ran out). Character select has one more slot than stock. Pictures: `Source/shots/`,
`Source/runs/fix60/`, and the two in `docs/images/`.

Not checked: playing each of the nine songs to the end, the extra character's identity, and
whether the second hidden character appears anywhere.
