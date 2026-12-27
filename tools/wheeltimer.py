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

Addresses are for the GAME.DAT on the user's 5thMIX CD (GCA27 JAA) and are the same in the
SuperDisc's 5thMIX; the tool checks every word before changing it. docs/address-reference.md
lists every address in one table.

Usage:
  python tools/wheeltimer.py check IMAGE
  python tools/wheeltimer.py apply IN OUT --seconds 60
  python tools/wheeltimer.py apply IN OUT --freeze [--seconds 99]
  python tools/wheeltimer.py apply IN OUT --style-seconds 30 --character-seconds 30
  python tools/wheeltimer.py apply IN OUT --stock          (undo: all three timers back to stock)
  python tools/wheeltimer.py lua --seconds 60 [--freeze]    (DDRS_PATCH string for tools/mame/wheeltimer.lua)

Examples:
  python tools/wheeltimer.py check Source/out/fix/GAME.DAT
      Source/out/fix/GAME.DAT: flash; Select Music timer: limit 3600 frames = 60 s
      flash checksums: all blocks match
  python tools/wheeltimer.py apply Source/out/fix/GAME_stock.DAT Source/out/fix/GAME_90.DAT --seconds 90
  python tools/wheeltimer.py apply "Source/573 - DDR 5th Mix/DDR5thMix.bin" Source/out/DDR5thMix-wheel60.bin --seconds 60
      (also writes Source/out/DDR5thMix-wheel60.cue)

The two screens before Select Music, SELECT STYLE and SELECT CHARACTER, have their own 15 s
timers (900 frames) on the same counter. --style-seconds and --character-seconds change them the
same way (7 and 6 instruction immediates); a screen whose option is left out keeps whatever the
input image has, so the shipped disc leaves both at stock. They have no freeze.

--seconds accepts 1/60 .. 546 (fractions are rounded to whole frames). Errors stop with a message
and change nothing: an unrecognised word at any site, sites that disagree (a partly patched
image), or no PS-X EXE at GAME.DAT 0x60000. docs/troubleshooting.md lists them.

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
# The two 15 s screens before Select Music (docs/wheel-timer.md, "The style and character timers").
# Same shared counter (0x800d8c7c), same pattern as the wheel: three timer draws (FUN_80084d74
# arg 5), a "limit + 1 = time up" test, "counter := limit" and a final "counter == limit" return.
# Neither has a freeze path or 5-second beeps. Stock limit 0x384 = 900 frames = 15 s. Which
# function is which screen was checked in MAME (Source/runs/scr-*, 2026-12-27).
STOCK_SCREEN_LIMIT = 0x384
STYLE_SITES = [                    # FUN_8009051c, SELECT STYLE
    (0x800905EC, 0x24020384, 0),   # li v0, limit      timer draw, intro slide
    (0x800906B0, 0x24020384, 0),   # li v0, limit      timer draw
    (0x8009075C, 0x24020384, 0),   # li v0, limit      timer draw, outro slide
    (0x8009097C, 0x28420385, 1),   # slti v0, v0, limit+1   counter > limit: leave (return 3)
    (0x80090A98, 0x24020384, 0),   # li v0, limit      a choice was made: counter := limit
    (0x80090AB0, 0x28420384, 0),   # slti v0, v0, limit     time up: take the highlighted style
    (0x80090ADC, 0x24030384, 0),   # li v1, limit      counter == limit: done (return 2)
]
CHARACTER_SITES = [                # FUN_80091fec, SELECT CHARACTER (loops over both players)
    (0x800920BC, 0x24020384, 0),   # li v0, limit      timer draw, intro slide
    (0x800921F8, 0x24020384, 0),   # li v0, limit      timer draw
    (0x8009231C, 0x24020384, 0),   # li v0, limit      timer draw, outro slide
    (0x80092594, 0x28420385, 1),   # slti v0, v0, limit+1   counter > limit: leave (return 3)
    (0x800927C0, 0x24020384, 0),   # li v0, limit      both players chose: counter := limit
    (0x80092824, 0x24020384, 0),   # li v0, limit      counter == limit: done
]
# name -> (sites, stock limit); "wheel" is Select Music
SCREENS = {
    "wheel": (SITES, STOCK_LIMIT),
    "style": (STYLE_SITES, STOCK_SCREEN_LIMIT),
    "character": (CHARACTER_SITES, STOCK_SCREEN_LIMIT),
}
# event-mode flag reads that freeze the timer: lb v0, -0x7365(v0) (0x800d8c9b) -> addiu v0, zero, 1
LB_EVENT, LI_ONE = 0x80428C9B, 0x24020001
FREEZE = [
    0x80026810,   # FUN_800267d0: if event mode, counter -= 1 while Select Music stays open
    0x8008C6E8,   # FUN_8008c208: if event mode, skip the intro hold (the line above already holds)
]


# ---------------------------------------------------------------- locating the program
class Target:
    """The program bytes inside whatever file was given, and how to write them back.

    Opening a Target sniffs the file: a bare PS-X EXE ("exe"), a CD image holding /GAME.DAT
    ("disc (raw 2352)" or "disc (iso 2048)"), or anything else, treated as a 16 MB onboard flash
    image ("flash"). Attributes: kind; data (bytearray: the EXE, or GAME.DAT's 16 MB); prog (file
    offset in data of load address 0x80010000); flash (0x60000 for flash and disc, None for an
    EXE); disc (an open cdimage.Image, or None); end (first address past the program text).
    Raises SystemExit if there is no PS-X EXE loading at 0x80010000 where one is expected.
    """

    def __init__(self, path):
        """Open `path` and locate the program in it (see the class docstring for the attributes)."""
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
        """Offset in self.data of RAM address `a` (0x80010000-based)."""
        return self.prog + (a - BASE)

    def word(self, a):
        """The little-endian u32 at RAM address `a`."""
        return struct.unpack_from("<I", self.data, self.off(a))[0]

    def set_word(self, a, w):
        """Store the little-endian u32 `w` at RAM address `a` (in memory only; nothing is written to disk)."""
        struct.pack_into("<I", self.data, self.off(a), w)


# ---------------------------------------------------------------- state
def screen_limit(t: Target, name):
    """The limit (frames) of one screen's timer, or raises SystemExit with what doesn't match."""
    sites, _stock = SCREENS[name]
    limits = set()
    for a, stock, plus in sites:
        w = t.word(a)
        # The upper half (opcode + registers) must match the stock instruction; only the 16-bit
        # immediate may differ. That accepts any earlier timer length and rejects anything else.
        if w >> 16 != stock >> 16:
            raise SystemExit(f"{a:08x}: {w:08x} is not the expected instruction ({stock:08x}); "
                             "not 5thMIX, or patched by something else")
        limits.add((w & 0xFFFF) - plus)            # the "+1" sites hold limit + 1
    if len(limits) != 1:
        raise SystemExit(f"{name} timer sites disagree (limits {sorted(limits)}); partly patched image")
    return limits.pop()


def state(t: Target):
    """(limit_frames, frozen) of Select Music, or raises SystemExit with what doesn't match."""
    limit = screen_limit(t, "wheel")
    fr = [t.word(a) for a in FREEZE]
    if fr == [LB_EVENT] * len(FREEZE):
        frozen = False
    elif fr == [LI_ONE] * len(FREEZE):
        frozen = True
    else:
        raise SystemExit(f"freeze sites hold {[hex(w) for w in fr]}; unexpected")
    return limit, frozen


def full_state(t: Target):
    """{"wheel": (limit, frozen), "style": limit, "character": limit}."""
    return {"wheel": state(t), "style": screen_limit(t, "style"), "character": screen_limit(t, "character")}


def describe(limit, frozen):
    """Human-readable timer state, e.g. 'stock (limit 1200 frames = 20 s)' or
    'limit 3600 frames = 60 s'. Inputs: limit in frames, frozen flag. Output: a string.
    """
    s = f"limit {limit} frames = {limit / FPS:g} s"
    if limit == STOCK_LIMIT and not frozen:
        return "stock (" + s + ")"
    return s + (", frozen (counts like event mode: never runs out)" if frozen else "")


def describe_screen(limit, stock):
    """'stock (900 frames = 15 s)' or '1800 frames = 30 s'."""
    s = f"{limit} frames = {limit / FPS:g} s"
    return f"stock ({s})" if limit == stock else s


def describe_all(st):
    """One line for all three timers from full_state()."""
    return (f"Select Music {describe(*st['wheel'])}; "
            f"style {describe_screen(st['style'], STOCK_SCREEN_LIMIT)}; "
            f"character {describe_screen(st['character'], STOCK_SCREEN_LIMIT)}")


def words_for(limit, frozen, style=STOCK_SCREEN_LIMIT, character=STOCK_SCREEN_LIMIT):
    """Every (address, stock word, new word) for these settings.

    The 15 Select Music SITES get the new immediate (limit, or limit + 1 where marked); the two
    FREEZE sites get `li v0, 1` when frozen, else their stock `lb`; the style and character
    sites get theirs the same way. Entries whose new word equals the stock word are included
    too (callers skip them).
    """
    out = []
    for name, lim in (("wheel", limit), ("style", style), ("character", character)):
        out += [(a, stock, (stock & 0xFFFF0000) | (lim + plus)) for a, stock, plus in SCREENS[name][0]]
    out += [(a, LB_EVENT, LI_ONE if frozen else LB_EVENT) for a in FREEZE]
    return out


def frames(secs, option):
    """Seconds -> frames, 1 .. 0x7FFE (546 s), or SystemExit naming `option`."""
    limit = int(round(secs * FPS))
    if not 1 <= limit <= MAX_LIMIT:
        raise SystemExit(f"{option} must be 1/60 .. {MAX_LIMIT / FPS:.0f}")
    if secs > 99:
        print(f"note: {option}: the display stops at 99; it shows 99 until fewer than 99 s are left",
              file=sys.stderr)
    return limit


def settings_from(args, current=None):
    """Turn the options into the full settings {"wheel": (limit, frozen), "style": limit,
    "character": limit}.

    --stock puts all three back (and refuses the other options). Otherwise each screen without
    its option keeps `current` (the source image's value; stock when None, as for `lua`).
    --freeze without --seconds means 99 s. At least one option must be given.
    """
    cur = current or {"wheel": (STOCK_LIMIT, False), "style": STOCK_SCREEN_LIMIT,
                      "character": STOCK_SCREEN_LIMIT}
    others = (args.seconds, args.style_seconds, args.character_seconds)
    if args.stock:
        if args.freeze or any(v is not None for v in others):
            raise SystemExit("--stock puts every timer back; don't combine it with other options")
        return {"wheel": (STOCK_LIMIT, False), "style": STOCK_SCREEN_LIMIT, "character": STOCK_SCREEN_LIMIT}
    if not args.freeze and all(v is None for v in others):
        raise SystemExit("give --seconds, --freeze, --style-seconds, --character-seconds or --stock")
    out = dict(cur)
    secs = args.seconds if args.seconds is not None else (99 if args.freeze else None)
    if secs is not None:
        out["wheel"] = (frames(secs, "--seconds"), bool(args.freeze))
    if args.style_seconds is not None:
        out["style"] = frames(args.style_seconds, "--style-seconds")
    if args.character_seconds is not None:
        out["character"] = frames(args.character_seconds, "--character-seconds")
    return out


def words_for_settings(st):
    """words_for() of a settings dict."""
    (limit, frozen) = st["wheel"]
    return words_for(limit, frozen, st["style"], st["character"])


# ---------------------------------------------------------------- commands
def cmd_check(args):
    """`check IMAGE`: print the file kind, the timer state and (for flash/disc) whether every
    checksum.dat block matches. Exits with an error if the timer sites are not recognised.
    """
    t = Target(args.image)
    st = full_state(t)
    print(f"{args.image}: {t.kind}; Select Music timer: {describe(*st['wheel'])}")
    print(f"style select timer: {describe_screen(st['style'], STOCK_SCREEN_LIMIT)}; "
          f"character select timer: {describe_screen(st['character'], STOCK_SCREEN_LIMIT)}")
    if t.flash is not None and flashsum.present(t.data):
        bad = flashsum.bad_blocks(t.data)
        print("flash checksums: " + ("all blocks match" if not bad else f"blocks {bad} don't match"))


def cmd_apply(args):
    """`apply SRC DST ...`: copy SRC to DST, patch the timer words, reseal checksum.dat, and
    write GAME.DAT back into the disc image (raw sectors get new EDC/ECC) or write the flash/EXE
    file. For a raw .bin output it also writes a matching .cue. Finishes by running `check` on DST.
    SRC is validated before anything is copied.
    """
    src = Target(args.src)
    # refuse unknown images before copying anything; screens without an option keep their value
    st = settings_from(args, full_state(src))
    if os.path.abspath(args.src) != os.path.abspath(args.dst):
        shutil.copyfile(args.src, args.dst)
    t = Target(args.dst)                            # re-open the copy; patch it in memory
    changed = 0
    for a, _stock, new in words_for_settings(st):
        if t.word(a) != new:
            t.set_word(a, new)
            changed += 1
    assert full_state(t) == st
    note = ""
    if t.flash is not None and flashsum.present(t.data):
        # 5thMIX's flash boot shell checks these sums at every boot (ERROR 177 otherwise)
        blocks = flashsum.reseal_onboard(t.data)
        note = f"; flash checksums resealed (blocks {blocks} + 0x7f)"
    if t.disc:
        # GAME.DAT goes back into the same sectors of the copied image; only sectors whose user
        # data changed are rewritten, each with fresh EDC/ECC (raw .bin) - 8 sectors for 60 s.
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
    print(f"{args.dst}: {changed} words changed; {describe_all(st)}{note}")
    print("check:", end=" ")
    a2 = argparse.Namespace(image=args.dst)
    cmd_check(a2)


def cmd_lua(args):
    """`lua ...`: print the RAM patch string for tools/mame/wheeltimer.lua (DDRS_PATCH):
    comma-separated ADDR=STOCK>NEW hex triples, only for words that change.
    """
    st = settings_from(args)
    print(",".join(f"{a:08x}={s:08x}>{n:08x}" for a, s, n in words_for_settings(st) if s != n))


def main():
    """Command-line entry point: parse arguments and dispatch to cmd_check/cmd_apply/cmd_lua."""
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
        s.add_argument("--style-seconds", type=float, help="SELECT STYLE timer (stock 15; unchanged if omitted)")
        s.add_argument("--character-seconds", type=float,
                       help="SELECT CHARACTER timer (stock 15; unchanged if omitted)")
        s.add_argument("--stock", action="store_true", help="put every timer back to stock (20 / 15 / 15)")
    args = p.parse_args()
    {"check": cmd_check, "apply": cmd_apply, "lua": cmd_lua}[args.cmd](args)


if __name__ == "__main__":
    main()
