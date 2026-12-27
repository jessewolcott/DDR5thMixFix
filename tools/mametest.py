"""Run the Select Music timer test in MAME (DDRShine's `ddrshine` machine; MAME build per
DDRShine's tools/mame/README.md).

The user's 5thMIX CD can't boot in MAME: its own driver (ddr5m) needs the security cassette dump,
which isn't here. The test therefore runs the SuperDisc's 5thMIX, whose Select Music code is the
same at every timer site (docs/wheel-timer.md), and applies the patch to RAM with
tools/mame/wheeltimer.lua (`DDRS_PATCH`, from `wheeltimer.py lua`).

  python tools/mametest.py install --chd DVD.chd            # once: install 5thMIX (10 menu presses)
  python tools/mametest.py run --chd DVD.chd --name sec60 --patch "<wheeltimer.py lua output>"
  python tools/mametest.py run --chd DVD.chd --name freeze --patch "..." --moves "10:R,12:R,150:S" --stop 400

Output: Source/mame/<name>/ (log.txt, snap/*.png, sheet.png). Nothing here touches the disc image.

Options of `run`: --patch (the DDRS_PATCH string), --moves "SECONDS:KEY,..." (keys after Select
Music opens: R = P1 Button 2, L = P1 Button 1, S = Start; in the freeze run R moved the wheel and L
did not), --stop (emulated seconds, default 240), --shot-every (default 5), -v (print every
"wt:" log line).

Environment: DDR_MAME, the MAME folder holding ksys573.exe (default H:\\Github\\mame). Note the
name: the installer-disc tools in tools/disc/ use DDRFIX_MAME instead.

For testing a whole installer disc (install, boot from flash, play), use tools/disc/mametest.py.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "Source", "mame")
MAME_DIR = os.environ.get("DDR_MAME", r"H:\Github\mame")
LUA = os.path.join(HERE, "mame")


def mame(chd, nvram, snaps, script, env, timeout=3600):
    """Run ksys573.exe's `ddrshine` machine headless with `chd` in the CD drive and `script`
    as the autoboot Lua script. `env` is added to the environment. Returns the CompletedProcess
    (stdout/stderr captured as text). MAME_DIR comes from the DDR_MAME environment variable.
    """
    cmd = [os.path.join(MAME_DIR, "ksys573.exe"), "ddrshine", "-cdrom", chd, "-nvram_directory", nvram,
           "-snapshot_directory", snaps, "-video", "none", "-nothrottle", "-sound", "none",
           "-skip_gameinfo", "-snapname", "%i", "-autoboot_script", script]
    e = dict(os.environ)
    e.update(env)
    return subprocess.run(cmd, cwd=MAME_DIR, env=e, capture_output=True, text=True, timeout=timeout)


def cmd_install(args):
    """`install --chd DVD.chd`: install the SuperDisc DVD's 5thMIX (10 presses of menu-right)
    on a fresh machine and keep the resulting NVRAM in Source/mame/nvram-installed/.
    """
    nv = os.path.join(OUT, "nvram-installed")
    shutil.rmtree(nv, ignore_errors=True)
    # install.lua is DDRShine's tools/mame/lua/install.lua (SuperDisc installer driver)
    script = args.install_lua or r"H:\Github\DDRShine\tools\mame\lua\install.lua"
    r = mame(args.chd, nv, os.path.join(OUT, "snap-install"), script,
             {"DDRS_STOP": "900", "DDRS_MIX_PRESSES": "10"})
    print(r.stdout[-400:], r.stderr[-400:])
    print("installed into", nv)


def cmd_run(args):
    """`run --chd ... --name NAME`: copy the installed NVRAM, boot with TEST held 8 s, apply the
    RAM patch (--patch), coin up, reach Select Music, follow --moves, log every second.
    Writes Source/mame/NAME/log.txt, snap/*.png and (with Pillow) sheet.png, and prints the
    "wt:" lines that matter.
    """
    out = os.path.join(OUT, args.name)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    nv = os.path.join(out, "nvram")
    shutil.copytree(os.path.join(OUT, "nvram-installed"), nv)
    env = {"DDRS_TEST_HOLD": "8", "DDRS_STOP": str(args.stop), "DDRS_SHOT_EVERY": str(args.shot_every),
           "DDRS_PATCH": args.patch or "", "DDRS_MOVES": args.moves or ""}
    snaps = os.path.join(out, "snap")
    r = mame(args.chd, nv, snaps, os.path.join(LUA, "wheeltimer.lua"), env)
    log = r.stdout + r.stderr
    open(os.path.join(out, "log.txt"), "w").write(log)
    for line in log.splitlines():
        if line.startswith("wt:") and ("open at" in line or "closed" in line or "press" in line
                                       or "stop" in line or "patched" in line or args.verbose):
            print(line)
    shutil.rmtree(nv, ignore_errors=True)
    try:
        from PIL import Image
    except ImportError:
        return
    files = sorted(os.listdir(os.path.join(snaps, "ddrshine")) if os.path.isdir(os.path.join(snaps, "ddrshine"))
                   else [])
    base = os.path.join(snaps, "ddrshine")
    if not files:
        base, files = snaps, sorted(f for f in os.listdir(snaps) if f.endswith(".png"))
    ims = [Image.open(os.path.join(base, f)).convert("RGB") for f in files]
    if ims:
        w, h = 320, 240
        cols = 4
        sheet = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)))
        for i, im in enumerate(ims):
            sheet.paste(im.resize((w, h)), ((i % cols) * w, (i // cols) * h))
        sheet.save(os.path.join(out, "sheet.png"))
        print("sheet:", os.path.join(out, "sheet.png"))


def main():
    """Command-line entry point: `install` or `run`."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("install")
    i.add_argument("--chd", required=True)
    i.add_argument("--install-lua")
    r = sub.add_parser("run")
    r.add_argument("--chd", required=True)
    r.add_argument("--name", required=True)
    r.add_argument("--patch")
    r.add_argument("--moves")
    r.add_argument("--stop", type=int, default=240)
    r.add_argument("--shot-every", type=float, default=5)
    r.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    {"install": cmd_install, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
