"""Build a SuperDisc-style installer disc for 5thMIX.

    python tools/disc/makedisc.py build --preset 5th --out Source/discs/5th-stock/5th.iso
    python tools/disc/makedisc.py build --preset 5th --out Source/out/x.iso --onboard 5th=Source/out/fix/GAME.DAT
    python tools/disc/makedisc.py size [--preset 5th]      # what the game needs, vs CD/DVD sizes

The disc holds the SuperDisc installer (PSX.EXE from the user's SuperDisc DVD, under its four
boot names) with our menu, each game's flash images under IN/, and each game's CD folder. The
installer copies the chosen images into the onboard flash and the PC card; the game then runs
from flash and reads its folder from this same disc, which stays in the drive. See docs/installer.md.

Game data comes from the stock discs under Source/ unless overridden per game:
  --onboard G=FILE   the 16 MB onboard flash image (GAME.DAT); patched programs go here
  --card G=FILE|none the PC card image (CARD.DAT)
  --cd G=DIR         a folder of CD files that replaces the stock folder (e.g. all songs)
  --cd-add G=DIR     files added to / replacing files in the stock folder
  --title G=TEXT     the menu title
  --folder G=NAME    the disc folder (3 letters, as long as DAT)
Every literal CD path in an onboard image must exist on the disc, or the build stops: that
catches a patched program whose files weren't supplied. Paths in folders that aren't on the disc
at all (5thMIX's two /MOV/4THMOV*.SBS strings) are only listed as "unplaced_paths" in the report.

What `build` does, in order: read the onboard image, rename the CD folder if --folder asks,
point "game.dat" and "/CARD.DAT" at IN/5G and IN/5C (cdpaths.name_images), reseal checksum.dat,
write the installer menu into PSX.EXE (installer.write_menu), repoint its default image
(0x80300454, /cdrom/IN/8G -> /cdrom/IN/5G), add the graphical menu unless --text-menu, store the
EXE under four boot names, write the ISO (identical files stored once), then the CHD (chdman
createcd) and a .json report next to the ISO.

Outputs for --out X.iso: X.iso, X.chd (unless --no-chd), X.json. (The .cue comes from
build5thfix.py.) Console output ends like:
     0 DDR 5thMIX FIX               /cdrom/IN/5G /cdrom/IN/5C
       5th: folders {'DAT': 251}; game.dat -> IN/5G x1, /CARD.DAT -> IN/5C x3; checksum.dat resealed; ...
    wrote ...DDR5thMixFix.iso (261.8 MB) and ...DDR5thMixFix.chd
    fits: CD-R 74 min (650 MB), ...

Environment: DDRFIX_MAME (folder with chdman.exe, default H:\\Github\\mame), DDRFIX_SUPERDISC (the
SuperDisc DVD image or a PSX.EXE; else Source/superdisc/PSX.EXE, else DDRShine's DVD image).
Pillow and numpy are needed for the graphical menu only.

Based on DDRShine's disc builder (H:/Github/DDRShine/tools/builds.py make_disc, docs/superdisc.md).
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cdpaths  # noqa: E402
import installer  # noqa: E402
import isowrite  # noqa: E402
from iso9660 import Iso  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SOURCE = os.path.join(REPO, "Source")
WORK = os.path.join(SOURCE, "work")
MAME_DIR = os.environ.get("DDRFIX_MAME", r"H:\Github\mame")
# PSX.EXE comes from the user's SuperDisc DVD: a copy in this repo's Source/ if there is one,
# else DDRShine's (read only).
DVD_CANDIDATES = [os.environ.get("DDRFIX_SUPERDISC", ""), os.path.join(SOURCE, "superdisc", "PSX.EXE"),
                  r"H:\Github\DDRShine\Source\clarity-with-stage2-dvd.iso"]
BOOT_NAMES = ("PSX.EXE", "QSY.DXD", "SSW.BXF", "TSV.AXG")
DEFAULT_IMAGE = 0x80300454          # the installer's default image path ("/cdrom/IN/8G", 16 bytes);
                                    # opened at start-up, ERROR 113 if missing, so it is repointed

SECTOR = 2048
# capacities in 2048-byte sectors
MEDIA = [("CD-R 74 min (650 MB)", 333000), ("CD-R 80 min (700 MB)", 360000),
         ("CD-R 90 min (800 MB)", 405000), ("CD-R 99 min (870 MB)", 445500),
         ("DVD-R single layer (4.7 GB)", 2295104)]

FIFTH_BIN = "573 - DDR 5th Mix/DDR5thMix.bin"

# Each game: its images (source, disc path), its CD folders (source iso, folder on that disc,
# folder on our disc), and the program folder renames that go with them.
GAMES = {
    "5th": dict(title="DDR 5thMIX", engine="5thMIX", version="JAA",
                onboard=(FIFTH_BIN, "GAME.DAT"), card=(FIFTH_BIN, "CARD.DAT"),
                images=("IN/5G", "IN/5C"), cd=[(FIFTH_BIN, "DAT", "DAT")]),
}
PRESETS = {"5th": dict(games=["5th"], volume="DDR5FIX", header="DDR 5TH FIX")}
BANNER_RGB = {"5th": (40, 120, 70)}


def source_path(rel):
    """Absolute path of `rel` under Source/; a .bin is converted (once) to a 2048-byte .iso in
    Source/work/ and that .iso's path is returned instead.
    """
    p = os.path.join(SOURCE, rel)
    if p.lower().endswith(".bin"):
        return bin_to_iso(p)
    return p


def bin_to_iso(path):
    """A MODE1/2352 .bin -> a 2048-byte-sector .iso in Source/work (made once)."""
    out = os.path.join(WORK, os.path.splitext(os.path.basename(path))[0] + ".iso")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out
    os.makedirs(WORK, exist_ok=True)
    n = os.path.getsize(path) // 2352
    with open(path, "rb") as f, open(out + ".part", "wb") as g:
        for i in range(n):
            s = f.read(2352)
            if s[15] != 1:
                raise SystemExit(f"{path}: sector {i} isn't MODE1")
            g.write(s[16:16 + SECTOR])
    os.replace(out + ".part", out)
    return out


def superdisc_exe():
    """The SuperDisc installer's PSX.EXE bytes, from the first of DVD_CANDIDATES that exists:
    $DDRFIX_SUPERDISC (a DVD image or a PSX.EXE), Source/superdisc/PSX.EXE, then DDRShine's DVD
    image. Raises SystemExit if none is found.
    """
    for c in DVD_CANDIDATES:
        if not c or not os.path.exists(c):
            continue
        if c.upper().endswith(".EXE"):
            return open(c, "rb").read()
        iso = Iso(c)
        try:
            return iso.read_file("PSX.EXE")
        finally:
            iso.close()
    raise SystemExit("no SuperDisc PSX.EXE: set DDRFIX_SUPERDISC to the DVD image or a PSX.EXE, "
                     "or put PSX.EXE in Source/superdisc/")


def _kv(pairs, games):
    """Parse repeated GAME=VALUE options into {game: value}; SystemExit on an unknown game."""
    out = {}
    for p in pairs or []:
        g, _, v = p.partition("=")
        if g not in games or not v:
            raise SystemExit(f"{p!r}: want GAME=VALUE with GAME one of {', '.join(games)}")
        out[g] = v
    return out


def read_image(spec):
    """(iso rel, path) or a file path -> bytes."""
    if isinstance(spec, tuple):
        iso = Iso(source_path(spec[0]))
        try:
            return iso.read_file(spec[1])
        finally:
            iso.close()
    return open(spec, "rb").read()


def dir_files(d):
    """{UPPERCASE NAME: ("file", path)} for the plain files directly in folder `d`."""
    out = {}
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            out[name.upper()] = ("file", os.path.abspath(p))
    return out


def plan(game_ids, over):
    """Work out the disc without writing it.

    Inputs: game ids (["5th"]) and the per-game overrides parsed from the command line
    (over = {"onboard": {...}, "card": {...}, "cd": {...}, "cd_add": {...}, "title": {...},
    "folder": {...}}). Output: (menu, files, report): menu = [(title, onboard path, card path)]
    for installer.write_menu; files = {disc path: isowrite source}; report = one dict per game
    (folders, patches made, literal path counts) for the .json. Raises SystemExit on a missing
    or inconsistent input."""
    menu, files, report = [], {}, []
    used_folders = {}
    for gid in game_ids:
        g = dict(GAMES[gid])
        title = over["title"].get(gid, g["title"])
        onboard_spec = over["onboard"].get(gid, g["onboard"])
        card_spec = over["card"].get(gid, g["card"])
        if card_spec == "none":
            card_spec = None
        img_g, img_c = g["images"]
        cd = list(g["cd"])
        if gid in over["folder"]:
            new = over["folder"][gid].upper()
            cd[0] = (cd[0][0], cd[0][1], new)
        r = {"game": gid, "title": title, "onboard": onboard_spec if isinstance(onboard_spec, str) else
             f"{onboard_spec[0]}:{onboard_spec[1]}", "card": None if card_spec is None else
             card_spec if isinstance(card_spec, str) else f"{card_spec[0]}:{card_spec[1]}", "folders": {}}
        # CD folders
        for k, (iso_rel, src_dir, dst_dir) in enumerate(cd):
            shared_with = used_folders.get(dst_dir)
            used_folders.setdefault(dst_dir, gid)
            fl = {}
            if k == 0 and gid in over["cd"]:
                fl = dir_files(over["cd"][gid])
            else:
                iso_path = source_path(iso_rel)
                for p, (lba, size) in isowrite.tree(iso_path).items():
                    if p.startswith(src_dir + "/"):
                        fl[p[len(src_dir) + 1:]] = ("iso", iso_path, lba, size)
            if k == 0 and gid in over["cd_add"]:
                fl.update(dir_files(over["cd_add"][gid]))
            for name, src in fl.items():
                p = f"{dst_dir}/{name}"
                if shared_with and p in files and not same_bytes(files[p], src):
                    # two games may share a folder only where their files agree
                    raise SystemExit(f"{gid}: {p} differs from {shared_with}'s file of that name; "
                                     f"give {gid} its own folder")
                files[p] = src
            r["folders"][dst_dir] = len(fl)
        # images: folder renames and image names in the onboard program
        G = bytearray(read_image(onboard_spec))
        was_sealed = cdpaths.onboard_sealed(G)
        notes = []
        for iso_rel, src_dir, dst_dir in cd:
            if src_dir != dst_dir:
                n = cdpaths.rename_folder(G, src_dir, dst_dir)
                if n == 0:
                    raise SystemExit(f"{gid}: no '/{src_dir}/' or '/{dst_dir}/' in the onboard image")
                notes.append(f"/{src_dir}/ -> /{dst_dir}/ x{abs(n)}" + (" (already)" if n < 0 else ""))
        for off, old, new, why in g.get("shell_patches", []):
            if G[off:off + len(new)] == new:
                notes.append(why + " (already)")
            elif G[off:off + len(old)] == old:
                G[off:off + len(new)] = new
                notes.append(why)
            else:
                raise SystemExit(f"{gid}: unexpected bytes at 0x{off:x}: {G[off:off + len(old)].hex()}")
        names = cdpaths.name_images(G, img_g, img_c if card_spec else None)
        notes.append(", ".join(f"{k} -> {v} x{n}" for (k, n), v in zip(names.items(), (img_g, img_c)) if n))
        # 5thMIX's flash boot shell checks these sums at every boot (ERROR 177 "Checksum error"
        # otherwise, seen in MAME). Reseal whenever the image has a valid checksum.dat, so the
        # game boots and FLASH ROM CHECK passes.
        if cdpaths.has_checksum(G) and not cdpaths.onboard_sealed(G):
            cdpaths.reseal_onboard(G)
            notes.append("checksum.dat resealed" + ("" if was_sealed else " (it didn't match as it came)"))
        elif not cdpaths.has_checksum(G):
            notes.append("no checksum.dat at 0xFE0000; left alone")
        r["patches"] = notes
        files[img_g] = ("bytes", bytes(G))
        if card_spec:
            files[img_c] = ("bytes", read_image(card_spec)) if isinstance(card_spec, tuple) else \
                ("file", os.path.abspath(card_spec))
        # the program's literal CD paths must be on the disc
        missing = sorted(p for p in cdpaths.literal_paths(bytes(G)) if p not in files
                         and p.split("/")[0] in used_folders)
        foreign = sorted(p for p in cdpaths.literal_paths(bytes(G)) if p.split("/")[0] not in used_folders)
        if missing:
            raise SystemExit(f"{gid}: the program reads {len(missing)} files that aren't on the disc: "
                             f"{missing[:8]}")
        r["literal_paths"] = len(cdpaths.literal_paths(bytes(G)))
        if foreign:
            r["unplaced_paths"] = foreign[:20]
        menu.append((title, "/cdrom/" + img_g, "/cdrom/" + img_c if card_spec else None))
        report.append(r)
    return menu, files, report


def same_bytes(a, b):
    """True if two isowrite sources hold identical bytes (compares size, then MD5)."""
    if a == b:
        return True
    if _size(a) != _size(b):
        return False
    k = isowrite._content_keys({"a": a, "b": b}, {"a": _size(a), "b": _size(b)})
    return k["a"] == k["b"]


def _size(src):
    """Size in bytes of an isowrite source tuple."""
    return src[3] if src[0] == "iso" else os.path.getsize(src[1]) if src[0] == "file" else len(src[1])


def menu_exe(menu, style="graphical", header="DDR FIX", game_ids=(), video=None):
    """The installer EXE for this disc.

    Writes the menu table (installer.write_menu), repoints the installer's default image string at
    0x80300454 from /cdrom/IN/8G to the first entry's onboard image, and, for style
    "graphical", adds the graphical menu (fancymenu.install) with a banner per entry and a
    background video. video=None uses the generated default (cached in Source/work/), "none"
    leaves it out, anything else is a video file or PNG folder. Returns the EXE bytes.
    """
    exe = bytearray(superdisc_exe())
    exe = installer.write_menu(exe, menu)
    # the installer opens its default image (/cdrom/IN/8G) at start-up and stops with ERROR 113
    # if it isn't there; point it at our first entry's image instead
    o = installer._o(DEFAULT_IMAGE)
    if bytes(exe[o:o + 13]) != b"/cdrom/IN/8G\0":
        raise SystemExit(f"unexpected default image path in PSX.EXE: {bytes(exe[o:o + 16])!r}")
    exe[o:o + 16] = menu[0][1].encode().ljust(16, b"\0")
    if style == "graphical":
        import fancymenu
        import mdecvid
        fancymenu.set_header(header, "INSTALLER")
        ents = []
        for (title, _, _), gid in zip(menu, game_ids):
            g = GAMES[gid]
            ents.append({"title": title, "banner": fancymenu.plain_banner(title, BANNER_RGB.get(gid, (40, 60, 140))),
                         "info": [("engine", g["engine"]), ("ver", g["version"])]})
        table = fancymenu.table_address(exe)
        room = fancymenu.DATA_MAX - len(fancymenu.data_block(table, ents)) - 4096
        vid = None
        if video != "none":
            budget = min(room, 600 * 1024)
            cache = os.path.join(WORK, f"menu-video-{budget}.bin")
            if video is None and os.path.exists(cache):
                vid = open(cache, "rb").read()
            else:
                frames = mdecvid.default_frames(32) if video is None else mdecvid.frames_from(video)
                vid = mdecvid.encode_frames(frames, budget)
                if video is None:
                    os.makedirs(WORK, exist_ok=True)
                    open(cache, "wb").write(vid)
        exe = bytearray(fancymenu.install(bytes(exe), fancymenu.data_block(table, ents, vid)))
    return bytes(exe)


def build(out_iso, game_ids, over, style="graphical", chd=True, volume="DDRFIX", header="DDR FIX",
          video=None):
    """Plan the disc, make the installer EXE, write the ISO (and the CHD unless chd=False) and
    the .json report next to it. Returns the report dict (iso, sectors, bytes, menu, menu_style,
    games, fits, chd).
    """
    menu, files, report = plan(game_ids, over)
    exe = menu_exe(menu, style, header, game_ids, video)
    for n in BOOT_NAMES:
        files[n] = ("bytes", exe)
    if any(c is None for _, _, c in menu):
        # an entry without a card image: the installer then falls back to /cdrom/CARD.DAT
        # (ERROR 151 "File not found" without it); an empty one writes nothing, as on the DVD
        files["CARD.DAT"] = ("bytes", b"")

    def key(p):         # root files, then the game folders, then the images
        """Disc order: root files first, then the game folders, then IN/."""
        top = p.split("/")[0] if "/" in p else ""
        return (0 if not top else 2 if top == "IN" else 1, p)
    ordered = {p: files[p] for p in sorted(files, key=key)}
    os.makedirs(os.path.dirname(os.path.abspath(out_iso)), exist_ok=True)
    sectors = isowrite.write(out_iso + ".part", ordered, volume_id=volume, dedup=True)
    os.replace(out_iso + ".part", out_iso)
    result = {"iso": os.path.abspath(out_iso), "sectors": sectors, "bytes": sectors * SECTOR,
              "menu": [{"title": t, "onboard": g, "card": c} for t, g, c in menu],
              "menu_style": style, "games": report, "fits": fits(sectors)}
    if chd:
        out_chd = os.path.splitext(out_iso)[0] + ".chd"
        if os.path.exists(out_chd):
            os.remove(out_chd)
        subprocess.run([os.path.join(MAME_DIR, "chdman.exe"), "createcd", "-i", out_iso, "-o", out_chd],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        result["chd"] = os.path.abspath(out_chd)
    json.dump(result, open(os.path.splitext(out_iso)[0] + ".json", "w"), indent=1)
    return result


def fits(sectors):
    """{media name: True if `sectors` fit} for each entry in MEDIA."""
    return {name: sectors <= cap for name, cap in MEDIA}


def size_report(game_ids, over):
    """Print an estimate of the disc size per top folder and the room left on each medium.
    It is an estimate (fixed allowance for the installer and directories); `build` gives the
    exact figure.
    """
    menu, files, report = plan(game_ids, over)
    exe_sz = 330 * 1024 + 0xE0000       # PSX.EXE (~330 KB) + the graphical menu's 0xE0000 prefix
    per = {}
    for p, src in files.items():
        top = p.split("/")[0]
        per[top] = per.get(top, 0) + (_size(src) + SECTOR - 1) // SECTOR
    total = sum(per.values()) + (exe_sz + SECTOR - 1) // SECTOR + 400   # + PSX.EXE (shared), dirs, pad
    for k, v in sorted(per.items()):
        print(f"  {k:4} {v * SECTOR / 1e6:8.1f} MB")
    print(f"  total about {total * SECTOR / 1e6:.1f} MB ({total} sectors)")
    for name, cap in MEDIA:
        print(f"    {name:28} {'fits' if total <= cap else 'TOO BIG'} ({(cap - total) * SECTOR / 1e6:+.1f} MB)")


def main():
    """Command-line entry point for `build` and `size`."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "size"):
        b = sub.add_parser(name)
        b.add_argument("--preset", choices=sorted(PRESETS), default=None)
        b.add_argument("--game", action="append", choices=sorted(GAMES), help="games in menu order")
        for opt in ("onboard", "card", "cd", "cd-add", "title", "folder"):
            b.add_argument("--" + opt, action="append", metavar="GAME=VALUE")
        if name == "build":
            b.add_argument("--out", required=True)
            b.add_argument("--text-menu", action="store_true")
            b.add_argument("--video", help="background video file / PNG folder, or none")
            b.add_argument("--no-chd", action="store_true")
    a = ap.parse_args()
    preset = PRESETS.get(a.preset or "", {})
    games = a.game or preset.get("games")
    if not games:
        raise SystemExit("give --preset or --game")
    over = {k: _kv(getattr(a, k.replace("-", "_")), games) for k in ("onboard", "card", "cd", "title", "folder")}
    over["cd_add"] = _kv(a.cd_add, games)
    if a.cmd == "size":
        size_report(games, over)
        return
    r = build(a.out, games, over, "text" if a.text_menu else "graphical", not a.no_chd,
              preset.get("volume", "DDRFIX"), preset.get("header", "DDR FIX"), a.video)
    for i, m in enumerate(r["menu"]):
        print(f"{i:2} {m['title']:28} {m['onboard']} {m['card'] or '-'}")
    for g in r["games"]:
        print(f"   {g['game']}: folders {g['folders']}; {'; '.join(g['patches'])}; "
              f"{g['literal_paths']} literal CD paths, all on the disc")
    print(f"wrote {r['iso']} ({r['bytes'] / 1e6:.1f} MB)" + (f" and {r['chd']}" if r.get("chd") else ""))
    print("fits: " + ", ".join(k for k, v in r["fits"].items() if v))


if __name__ == "__main__":
    main()
