"""Point a 573 game's flash image at its own files on a shared installer disc.

5thMIX reads its CD data by ISO 9660 path, from plain strings stored uncompressed in the onboard
flash image: "/DAT/" (2 copies, at GAME.DAT 0x677e4 in the program and 0x157318; a prefix the
program appends names to). A game can be given its own folder on a shared disc; renames keep the
length, so only bytes inside the strings change. This disc keeps the folder name DAT, so
rename_folder is not used for 5thMIX (it is kept for --folder).

Two more strings name the images, as the SuperDisc DVD's own images do:
  boot shell   "/cdrom/game.dat"  (the shell's CD -> flash install path)  -> "/cdrom/IN/5G"
               (1 copy; "game.dat" is at GAME.DAT 0xC43)
  program      "/CARD.DAT"        (test menu: rewrite the PC card from CD)  -> "/IN/5C"
               (3 copies in the image: 0x5f874, 0x635f0, 0x153518)
They aren't used for a normal boot from flash, but keeping them right keeps those paths working.
A rename may shorten a string but never lengthen it; the rest is NUL-padded.

It also holds the onboard checksum.dat reseal used by makedisc.py (has_checksum,
onboard_sealed, reseal_onboard), built on tools/disc/checksum.py.

Library use:
    import cdpaths
    cdpaths.name_images(img, "IN/5G", "IN/5C")   # {'game.dat': 1, '/CARD.DAT': 3} on 5thMIX
    if cdpaths.has_checksum(img) and not cdpaths.onboard_sealed(img):
        cdpaths.reseal_onboard(img)
"""
import re


def rename_folder(img: bytearray, old: str, new: str) -> int:
    """'/OLD/' -> '/NEW/' everywhere in the image. Returns the count; an image that already
    says '/NEW/' (patched before) counts those and changes nothing."""
    if len(old) != len(new):
        raise ValueError(f"folder names must be the same length: {old} -> {new}")
    a, b = f"/{old}/".encode(), f"/{new}/".encode()
    n = img.count(a)
    if n == 0:
        return -img.count(b)          # negative: already renamed
    img[:] = bytes(img).replace(a, b)
    return n


def _put_name(img: bytearray, pattern: bytes, prefix: bytes, name: str) -> int:
    """Replace every NUL-terminated `pattern` with prefix+name, NUL-padded to the same length.
    Returns how many copies were replaced (0 if the pattern is absent, e.g. already renamed).
    Raises ValueError if the new name doesn't fit."""
    new = prefix + name.encode()
    if len(new) > len(pattern) - 1:
        raise ValueError(f"{name!r} is too long for {pattern!r}")
    rep = new + b"\0" * (len(pattern) - len(new))
    n = img.count(pattern)
    img[:] = bytes(img).replace(pattern, rep)
    return n


def name_images(img: bytearray, onboard: str, card: str = None) -> dict:
    """onboard/card: disc paths without /cdrom/, e.g. 'IN/5G'. Returns {string: count}."""
    out = {"game.dat": _put_name(img, b"game.dat\0", b"", onboard)}
    if card:
        out["/CARD.DAT"] = _put_name(img, b"/CARD.DAT\0", b"/", card)
    return out


PATH_RE = re.compile(rb"/([A-Z0-9_]{1,8})/([A-Z0-9_]{1,8}\.[A-Z0-9]{1,3})\0")


def literal_paths(img: bytes) -> set:
    """Every literal 'DIR/FILE.EXT' CD path in the image.

    5thMIX builds its DAT names at run time, so none of them appear. The user's GAME.DAT does
    hold two literal paths, /MOV/4THMOV.SBS and /MOV/4THMOVB.SBS (at 0x5c7d4 and 0x5c7e4, before
    the program). There is no MOV folder on the stock 5thMIX CD either, so makedisc reports them
    as "unplaced_paths" and does not require them; no test so far has shown them being read."""
    return {f"{m.group(1).decode()}/{m.group(2).decode()}" for m in PATH_RE.finditer(img)}


# ---------------------------------------------------------------- flash checksums
CK_OFFSET, CK_SIZE = 0xFE0000, 0x2000


def has_checksum(img) -> bool:
    """A self-consistent boot/checksum.dat at 0xFE0000."""
    import checksum
    ck = bytes(img[CK_OFFSET:CK_OFFSET + CK_SIZE])
    return ck[:2] == b"C1" and checksum.self_check(ck)


def onboard_sealed(img) -> bool:
    """True if boot/checksum.dat (at 0xFE0000) matches every onboard block. 5thMIX ships sealed
    and its boot shell refuses a mismatch (ERROR 177)."""
    import checksum
    ck = bytes(img[CK_OFFSET:CK_OFFSET + CK_SIZE])
    if ck[:2] != b"C1" or not checksum.self_check(ck):
        return False
    return not [b for b in checksum.ONBOARD_BLOCKS for lane in (0, 1)
                if checksum.block_sum(img, b * checksum.BLOCK, lane, 0x20 if b == 0 else 0)
                != checksum._get_entry(ck, b, lane)]


def reseal_onboard(img: bytearray):
    """Recompute the onboard entries of checksum.dat after a patch (card entries unchanged),
    as DDRShine's checksum.regenerate does without the card loop: balance the file's self check
    with its spare bytes and keep block 0x7f's stored sum with the 0xFF padding at 0xFEF000."""
    import checksum
    ck = bytearray(img[CK_OFFSET:CK_OFFSET + CK_SIZE])
    last = checksum.ONBOARD_BLOCKS[-1]
    for b in checksum.ONBOARD_BLOCKS:
        if b != last:
            for lane in (0, 1):
                checksum._set_entry(ck, b, lane, checksum.block_sum(img, b * checksum.BLOCK, lane,
                                                                    0x20 if b == 0 else 0))
    targets = [checksum._get_entry(ck, last, lane) for lane in (0, 1)]
    for lane in (0, 1):
        pos = [p for p in checksum.SELF_COMP if p % 2 == lane]
        others = sum(ck[p] for p in range(lane, len(ck), 2) if p not in checksum.SELF_COMP)
        checksum._balance(ck, pos, 1, others)
    img[CK_OFFSET:CK_OFFSET + CK_SIZE] = ck
    base = last * checksum.BLOCK
    for lane in (0, 1):
        pos = [p for p in checksum.BLOCK127_COMP if (p - base) % 2 == lane]
        sp = set(pos)
        others = sum(img[p] for p in range(base + lane, base + checksum.BLOCK, 2) if p not in sp)
        checksum._balance(img, pos, targets[lane], others)
    if not onboard_sealed(img):
        raise ValueError("reseal didn't verify")
