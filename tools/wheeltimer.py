"""DDR 5thMIX: change the Select Music (song wheel) timer, or freeze it.

How the timer works (docs/wheel-timer.md has the full story):

  0x800d8c7c (u32) counts frames since the current screen opened; the main loop FUN_8001c8bc adds 1
  every frame and Select Music's enter function (FUN_80026748) sets it to 0. Select Music's update,
  FUN_8008c208, treats it as elapsed time against a limit of 0x4b0 = 1200 frames = 20 s:
    shown seconds = min(99, ceil((limit - counter) / 60))   (FUN_800834d8, also the 5-second beeps)
    counter == limit + 1 -> time is up: the highlighted song is chosen (once the wheel stops)
    Start on a song      -> counter := limit (same path)
  The limit is an immediate in 15 instructions of FUN_8008c208 (12 x limit, 3 x limit + 1); nothing
  else reads it. Changing all 15 changes the timer. The immediates are signed 16 bits, so the limit
  can be up to 546 s; the display stops at 99 (it shows 99 until fewer than 99 s are left).

  Freeze: the game already freezes this timer in event mode (operator setting, flag 0x800d8c9b):
  FUN_800267d0 (the Select Music session state) takes 1 back off the counter every frame the screen
  is still open, and FUN_8008c208 skips its own intro hold. --freeze makes both paths act as in
  event mode without turning event mode on (two `lb v0, 0x800d8c9b` become `li v0, 1`). The
  number on screen then stays at the limit (99 by default with --freeze).

Addresses are for the GAME.DAT on the user's 5thMIX CD (G*A27 JA) and are the same in the
SuperDisc's 5thMIX; the tool checks every word before changing it.

Usage:
  python tools/wheeltimer.py check IMAGE
  python tools/wheeltimer.py apply IN OUT --seconds 60
  python tools/wheeltimer.py apply IN OUT --freeze [--seconds 99]
  python tools/wheeltimer.py apply IN OUT --stock          (undo)
  python tools/wheeltimer.py lua --seconds 60 [--freeze]    (DDRS_PATCH string for tools/mame/wheeltimer.lua)

IMAGE / IN may be the CD image (.bin from the .cue, raw MODE1/2352, or a 2048-byte .iso), GAME.DAT
(the 16 MB onboard flash image; SuperDisc builds call it 5G), or the bare PS-X EXE program.
A disc is patched in place in a copy: GAME.DAT keeps its sectors, and every changed sector gets new
EDC/ECC. GAME.DAT's flash checksums (boot/checksum.dat) are resealed (tools/flashsum.py).
"""
import argparse
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdimage   # noqa: E402
import flashsum  # noqa: E402

BASE = 0x80010000
FLASH_PROGRAM = 0x60000          # PS-X EXE header in GAME.DAT; code at +0x800
STOCK_LIMIT = 0x4B0              # 1200 frames = 20 s
FPS = 60
MAX_LIMIT = 0x7FFE               # limit + 1 must fit a signed 16-bit immediate

# FUN_8008c208 (Select Music update): (address, stock word, 0 = limit / 1 = limit + 1)
SITES = [
    (0x8008C320, 0x240204B0, 0),   # li v0, limit      timer draw (FUN_80084d74 arg 5), intro slide
    (0x8008C380, 0x240204B0, 0),   # li v0, limit      timer draw
    (0x8008C3CC, 0x240204B0, 0),   # li v0, limit      timer draw, outro slide
    (0x8008C664, 0x240204B1, 1),   # li v0, limit+1    time up while the wheel still moves ...
    (0x8008C66C, 0x240204B0, 0),   # li v0, limit      ... counter := limit, wait
    (0x8008C698, 0x240204B1, 1),   # li v0, limit+1    time up, wheel stopped ...
    (0x8008C6B8, 0x240204B0, 0),   # li v0, limit      ... counter := limit, choose the song
    (0x8008C6D4, 0x284204B1, 1),   # slti v0, v0, limit+1   counter > limit: return
    (0x8008C70C, 0x240704B0, 0),   # li a3, limit      FUN_800834d8 (intro hold check)
    (0x8008C744, 0x240704B0, 0),   # li a3, limit      FUN_800834d8 (intro hold check)
    (0x8008C7B0, 0x240704B0, 0),   # li a3, limit      FUN_800834d8 (last 5 s)
    (0x8008CA28, 0x240704B0, 0),   # li a3, limit      FUN_800834d8
    (0x8008D4B0, 0x240704B0, 0),   # li a3, limit      FUN_800834d8
    (0x8008DDE4, 0x240304B0, 0),   # li v1, limit      Start pressed: counter := limit
    (0x8008DE04, 0x240204B0, 0),   # li v0, limit      counter == limit: song chosen (return 2)
]
# event-mode flag reads that freeze the timer: lb v0, -0x7365(v0) (0x800d8c9b) -> addiu v0, zero, 1
LB_EVENT, LI_ONE = 0x80428C9B, 0x24020001
FREEZE = [
    0x80026810,   # FUN_800267d0: if event mode, counter -= 1 while Select Music stays open
    0x8008C6E8,   # FUN_8008c208: if event mode, skip the intro hold (the line above already holds)
]


# ---------------------------------------------------------------- locating the program
class Target:
    """The program bytes inside whatever file was given, and how to write them back."""

    def __init__(self, path):
        self.path = path
        self.disc = None
        with open(path, "rb") as f:
            head = f.read(16)
        if head[:8] == b"PS-X EXE":
            self.kind, self.flash, self.prog = "exe", None, 0x800
            self.data = bytearray(open(path, "rb").read())
        else:
            try:
                im = cdimage.Image(path)
                im.find("/GAME.DAT")
                self.disc = im
            except (ValueError, AssertionError, FileNotFoundError):
                self.disc = None
            if self.disc:
                self.kind = "disc (raw 2352)" if self.disc.raw else "disc (iso 2048)"
                self.data = bytearray(self.disc.read_file("/GAME.DAT"))
            else:
                self.kind = "flash"
                self.data = bytearray(open(path, "rb").read())
            if self.data[FLASH_PROGRAM:FLASH_PROGRAM + 8] != b"PS-X EXE":
                raise SystemExit(f"{path}: no PS-X EXE at GAME.DAT 0x{FLASH_PROGRAM:x}; not a 5thMIX image?")
            self.flash, self.prog = FLASH_PROGRAM, FLASH_PROGRAM + 0x800
        hdr = self.prog - 0x800
        t_addr, t_size = struct.unpack_from("<II", self.data, hdr + 0x18)
        if t_addr != BASE:
            raise SystemExit(f"{path}: program loads at {t_addr:#x}, expected {BASE:#x}")
        self.end = BASE + t_size

    def off(self, a):
        return self.prog + (a - BASE)

    def word(self, a):
        return struct.unpack_from("<I", self.data, self.off(a))[0]

    def set_word(self, a, w):
        struct.pack_into("<I", self.data, self.off(a), w)


# ---------------------------------------------------------------- state
def state(t: Target):
    """(limit_frames, frozen) or raises SystemExit with what doesn't match."""
    limits = set()
    for a, stock, plus in SITES:
        w = t.word(a)
        if w >> 16 != stock >> 16:
            raise SystemExit(f"{a:08x}: {w:08x} is not the expected instruction ({stock:08x}); "
                             "not 5thMIX, or patched by something else")
        limits.add((w & 0xFFFF) - plus)
    if len(limits) != 1:
        raise SystemExit(f"timer sites disagree (limits {sorted(limits)}); partly patched image")
    fr = [t.word(a) for a in FREEZE]
    if fr == [LB_EVENT] * len(FREEZE):
        frozen = False
    elif fr == [LI_ONE] * len(FREEZE):
        frozen = True
    else:
        raise SystemExit(f"freeze sites hold {[hex(w) for w in fr]}; unexpected")
    return limits.pop(), frozen


def describe(limit, frozen):
    s = f"limit {limit} frames = {limit / FPS:g} s"
    if limit == STOCK_LIMIT and not frozen:
        return "stock (" + s + ")"
    return s + (", frozen (counts like event mode: never runs out)" if frozen else "")


def words_for(limit, frozen):
    out = [(a, stock, (stock & 0xFFFF0000) | (limit + plus)) for a, stock, plus in SITES]
    out += [(a, LB_EVENT, LI_ONE if frozen else LB_EVENT) for a in FREEZE]
    return out


def limit_from(args):
    if args.stock:
        return STOCK_LIMIT, False
    secs = args.seconds if args.seconds is not None else (99 if args.freeze else None)
    if secs is None:
        raise SystemExit("give --seconds N, --freeze or --stock")
    limit = int(round(secs * FPS))
    if not 1 <= limit <= MAX_LIMIT:
        raise SystemExit(f"--seconds must be 1/60 .. {MAX_LIMIT / FPS:.0f}")
    if secs > 99:
        print(f"note: the display stops at 99; it shows 99 until fewer than 99 s are left", file=sys.stderr)
    return limit, bool(args.freeze)


# ---------------------------------------------------------------- commands
def cmd_check(args):
    t = Target(args.image)
    limit, frozen = state(t)
    print(f"{args.image}: {t.kind}; Select Music timer: {describe(limit, frozen)}")
    if t.flash is not None and flashsum.present(t.data):
        bad = flashsum.bad_blocks(t.data)
        print("flash checksums: " + ("all blocks match" if not bad else f"blocks {bad} don't match"))


def cmd_apply(args):
    limit, frozen = limit_from(args)
    src = Target(args.src)
    state(src)                                      # refuse unknown images before copying anything
    if os.path.abspath(args.src) != os.path.abspath(args.dst):
        shutil.copyfile(args.src, args.dst)
    t = Target(args.dst)
    changed = 0
    for a, _stock, new in words_for(limit, frozen):
        if t.word(a) != new:
            t.set_word(a, new)
            changed += 1
    assert state(t) == (limit, frozen)
    note = ""
    if t.flash is not None and flashsum.present(t.data):
        blocks = flashsum.reseal_onboard(t.data)
        note = f"; flash checksums resealed (blocks {blocks} + 0x7f)"
    if t.disc:
        t.disc.close()
        im = cdimage.Image(args.dst, write=True)
        im.replace_file("/GAME.DAT", bytes(t.data))
        im.close()
        if im.raw and args.dst.lower().endswith(".bin"):
            cue = os.path.splitext(args.dst)[0] + ".cue"
            open(cue, "w").write(f'FILE "{os.path.basename(args.dst)}" BINARY\n  TRACK 01 MODE1/2352\n'
                                 "    INDEX 01 00:00:00\n")
            note += f"; wrote {cue}"
    else:
        open(args.dst, "wb").write(t.data)
    print(f"{args.dst}: {changed} words changed; Select Music timer: {describe(limit, frozen)}{note}")
    print("check:", end=" ")
    a2 = argparse.Namespace(image=args.dst)
    cmd_check(a2)


def cmd_lua(args):
    limit, frozen = limit_from(args)
    print(",".join(f"{a:08x}={s:08x}>{n:08x}" for a, s, n in words_for(limit, frozen) if s != n))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("image")
    for name in ("apply", "lua"):
        s = sub.add_parser(name)
        if name == "apply":
            s.add_argument("src")
            s.add_argument("dst")
        s.add_argument("--seconds", type=float, help="timer length (stock 20)")
        s.add_argument("--freeze", action="store_true", help="never run out (event-mode style)")
        s.add_argument("--stock", action="store_true", help="put the stock 20 s back")
    args = p.parse_args()
    {"check": cmd_check, "apply": cmd_apply, "lua": cmd_lua}[args.cmd](args)


if __name__ == "__main__":
    main()
