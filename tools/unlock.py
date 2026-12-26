"""DDR 5thMIX: open the "1st PASS" hidden songs and characters without the operator password.

How the stock game hides them (docs/unlocks.md has the full story and the evidence):

  Nine songs carry an unlock index 1..9 in their mdb record (u16 at record offset 0x1c; every
  other record has 0): ABSOLUTE 1, DXY! 2, Mr.T.(take me higher) 3, I Was The One 4,
  Electro Tuned(the SubS mix) 5, Abyss 6, THE CUBE 7, Radical Faith 8, SANA MORETTE NE ENTE 9.
  The unlock mask is a u32 at 0x801213ac (the operator-settings block 0x80121360 + 0x4c, kept
  in the backup). One getter reads it, FUN_8009bea0:
      8009bea0  lui  v0, 0x8012          3c028012
      8009bea4  lw   v0, 0x13ac(v0)      8c4213ac
  - FUN_8009b4c8 (is this song locked?) = index != 0 and !(mask & (1 << (index - 1)))
  - FUN_80091e40 (character select) offers the 2 hidden characters (NAOKI, N.M.R) if mask != 0
  - The test menu's GAME OPTIONS > SECRET > APPEND decodes the password (FUN_800ac938) and ORs its
    bits into the mask (FUN_8009bec0); INITIALIZE clears it (FUN_8009beb0).

The patch makes the getter return 0x1ff (bits 0-8: all nine songs; non-zero: the characters):
      8009bea0  addiu v0, zero, 0x1ff    240201ff
      8009bea4  nop                      00000000
The stored mask is never written by this patch, so the password menu and INITIALIZE still run,
they just no longer change what is shown.

    python tools/unlock.py check IMAGE
    python tools/unlock.py apply IN OUT [--stock]

IMAGE / IN / OUT: GAME.DAT (16 MB onboard flash image) or the bare PS-X EXE program. The flash
checksums (boot/checksum.dat) are resealed with tools/flashsum.py; 5thMIX's boot shell refuses
a mismatch with ERROR 177 (seen in MAME).
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flashsum  # noqa: E402

LOAD = 0x80010000
PROG_IN_GAMEDAT = 0x60000      # PS-X EXE header in GAME.DAT; code from +0x800
SITES = [  # address, stock word, unlocked word
    (0x8009BEA0, 0x3C028012, 0x240201FF),
    (0x8009BEA4, 0x8C4213AC, 0x00000000),
]
SONGS = [  # unlock index, mdb code, title / artist (BPM)
    (1, "abso", "ABSOLUTE / dj TAKA (144)"),
    (2, "dxyy", "DXY! / TaQ (148)"),
    (3, "mrtt", "Mr.T.(take me higher) / Risky Men feat.Asuka M (128)"),
    (4, "iwas", "I Was The One / good-cool (125)"),
    (5, "elec", "Electro Tuned(the SubS mix) / TaQ (125)"),
    (6, "abys", "Abyss / dj TAKA (142)"),
    (7, "cube", "THE CUBE / DJ SUWAMI (178)"),
    (8, "radi", "Radical Faith / TaQ (114)"),
    (9, "sana", "SANA MORETTE NE ENTE / Togo Project feat.Sana (90)"),
]


def base_of(img) -> int:
    """File offset of the program's load address 0x80010000."""
    if img[:8] == b"PS-X EXE":
        return 0x800
    if len(img) == 16 << 20 and img[PROG_IN_GAMEDAT:PROG_IN_GAMEDAT + 8] == b"PS-X EXE":
        return PROG_IN_GAMEDAT + 0x800
    raise SystemExit("not GAME.DAT or a PS-X EXE")


def state(img) -> str:
    b = base_of(img)
    words = [struct.unpack_from("<I", img, b + a - LOAD)[0] for a, _, _ in SITES]
    if words == [s for _, s, _ in SITES]:
        return "stock"
    if words == [u for _, _, u in SITES]:
        return "unlocked"
    return "unknown: " + " ".join(f"{w:08x}" for w in words)


def apply(img: bytearray, unlocked=True):
    st = state(img)
    if st.startswith("unknown"):
        raise SystemExit(f"unexpected words at the unlock getter ({st}); not 5thMIX GCA27JAA?")
    b = base_of(img)
    for a, s, u in SITES:
        struct.pack_into("<I", img, b + a - LOAD, u if unlocked else s)
    if b != 0x800 and flashsum.present(img):
        flashsum.reseal_onboard(img)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("image")
    a = sub.add_parser("apply")
    a.add_argument("src")
    a.add_argument("dst")
    a.add_argument("--stock", action="store_true", help="put the stock getter back")
    x = ap.parse_args()
    img = bytearray(open(x.image if x.cmd == "check" else x.src, "rb").read())
    if x.cmd == "check":
        print("1st PASS getter:", state(img))
        if base_of(img) != 0x800 and flashsum.present(img):
            bad = flashsum.bad_blocks(img)
            print("flash checksums:", "all blocks match" if not bad else f"bad blocks {bad}")
        return
    apply(img, not x.stock)
    os.makedirs(os.path.dirname(os.path.abspath(x.dst)), exist_ok=True)
    open(x.dst, "wb").write(img)
    print(x.dst, "->", state(img))
    for i, code, t in SONGS:
        print(f"  {i} {code:5} {t}")


if __name__ == "__main__":
    main()
