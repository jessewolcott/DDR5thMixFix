"""One command for the shipped 5thMIX installer disc: 60 s Select Music timer + 1st PASS unlocked.

    python tools/disc/build5thfix.py                      # -> Source/out/DDR5thMixFix.iso/.cue/.chd
    python tools/disc/build5thfix.py --seconds 99 --out Source/out/test/x.iso   # other settings
    python tools/disc/build5thfix.py --no-unlock --no-chd

Steps (each is its own tool; docs/installer.md walks through them by hand):
  1. GAME.DAT out of the user's CD (Source/573 - DDR 5th Mix/DDR5thMix.bin, MODE1/2352)
     -> Source/out/fix/GAME_stock.DAT
  2. tools/wheeltimer.py apply ... --seconds 60     -> GAME_60.DAT (reseals checksum.dat)
  3. tools/unlock.py apply ...                      -> GAME.DAT    (reseals checksum.dat)
  4. tools/disc/makedisc.py build --preset 5th --onboard 5th=GAME.DAT
     -> the ISO (2048-byte sectors), a .cue for burning tools that want one, and a CHD for MAME
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import makedisc  # noqa: E402
from iso9660 import Iso  # noqa: E402


def run(*args):
    print(">", " ".join(args))
    subprocess.run([sys.executable] + list(args), check=True, cwd=REPO)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(REPO, "Source", "out", "DDR5thMixFix.iso"))
    ap.add_argument("--seconds", default="60", help="Select Music timer (stock 20)")
    ap.add_argument("--no-unlock", action="store_true", help="leave the 1st PASS songs locked")
    ap.add_argument("--title", default="DDR 5thMIX FIX", help="installer menu title")
    ap.add_argument("--text-menu", action="store_true")
    ap.add_argument("--no-chd", action="store_true")
    a = ap.parse_args()
    work = os.path.join(REPO, "Source", "out", "fix")
    os.makedirs(work, exist_ok=True)
    iso = makedisc.source_path(makedisc.FIFTH_BIN)            # the .bin as a 2048-byte .iso
    stock = os.path.join(work, "GAME_stock.DAT")
    I = Iso(iso)
    open(stock, "wb").write(I.read_file("GAME.DAT"))
    I.close()
    timed = os.path.join(work, f"GAME_{a.seconds}.DAT")
    run("tools/wheeltimer.py", "apply", stock, timed, "--seconds", str(a.seconds))
    final = os.path.join(work, "GAME.DAT")
    if a.no_unlock:
        open(final, "wb").write(open(timed, "rb").read())
    else:
        run("tools/unlock.py", "apply", timed, final)
    cmd = ["tools/disc/makedisc.py", "build", "--preset", "5th", "--onboard", f"5th={final}",
           "--title", f"5th={a.title}", "--out", a.out]
    if a.text_menu:
        cmd.append("--text-menu")
    if a.no_chd:
        cmd.append("--no-chd")
    run(*cmd)
    cue = os.path.splitext(a.out)[0] + ".cue"
    with open(cue, "w", newline="\r\n") as f:
        f.write(f'FILE "{os.path.basename(a.out)}" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n')
    print("wrote", a.out, "and", cue)


if __name__ == "__main__":
    main()
