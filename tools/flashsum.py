"""boot/checksum.dat in a System 573 onboard flash image (GAME.DAT / 5G): per-128 KB-block sums.

Copied and trimmed from DDRShine's tools/disc/checksum.py (H:\\Github\\DDRShine), where the format
was worked out. DDRShine found that on the SuperDisc builds only the test menu's FLASH ROM CHECK
compares these sums. 5thMIX installed from its own data is different: its flash boot shell
checks every block at power-on and stops with ERROR 177 "Checksum error" on a mismatch (seen in
MAME, docs/troubleshooting.md). So the patch tools here always reseal the image after changing it.

File (8 KB, at onboard 0xFE0000 in 5thMIX): 16-byte header ("C1", onboard block count 0x80, card
block count), then 4 bytes per block at 0x10 + index*4: [sum_lo lane0, sum_lo lane1, sum_hi lane0,
sum_hi lane1]. A block sum is the 16-bit end-around-carry sum of every other byte (lane 0 = even
offsets, lane 1 = odd) over 0x20000 bytes; block 0 skips its first 0x20 bytes. The file checks
itself: the folded sums of its even and of its odd bytes must both be 1.

`reseal_onboard` only touches onboard entries (the card image is unchanged by our patches, so its
entries stay valid), rebalances the file's self check with its spare bytes 0x1C00..0x1FFF, and
keeps the last block's (0x7f, which holds the file) stored sum by adjusting the 0xFF padding at
0xFEF000..0xFEFFFF.

On the user's 5thMIX GAME.DAT the header reads 43 31 80 00 00 00 00 00 ...: "C1", 0x0080 onboard
blocks, and 0 in the card count field. This module never looks at the card entries.

Library use (tools/wheeltimer.py and tools/unlock.py call it):

    import flashsum
    img = bytearray(open("GAME.DAT", "rb").read())
    flashsum.present(img)          # True: a valid checksum.dat at 0xFE0000
    flashsum.bad_blocks(img)       # [] when every block matches
    ...patch img...
    flashsum.reseal_onboard(img)   # -> [6] for the 60 s timer patch (block 0x7f is rebalanced too)
"""
import struct

BLOCK = 0x20000
CK_OFFSET = 0xFE0000
CK_SIZE = 0x2000
SELF_COMP = range(0x1C00, 0x2000)
BLOCK127_COMP = range(0xFEF000, 0xFF0000)
LAST = 0x7F


def fold(v):
    """End-around-carry fold of an integer sum to 16 bits (ones'-complement style)."""
    while v > 0xFFFF:
        v = (v & 0xFFFF) + (v >> 16)
    return v


def block_sum(img, block, lane):
    """The stored-format sum of one 128 KB block: `lane` 0 = even bytes, 1 = odd bytes.
    Block 0 skips its first 0x20 bytes. `img` is the 16 MB onboard image.
    """
    skip = 0x20 if block == 0 else 0
    return fold(sum(img[block * BLOCK + lane + skip:(block + 1) * BLOCK:2]))


def _get(ck, block, lane):
    """The 16-bit sum stored in checksum.dat `ck` for (block, lane)."""
    i = 0x10 + block * 4
    return ck[i + 2 + lane] << 8 | ck[i + lane]


def _set(ck, block, lane, v):
    """Store the 16-bit sum `v` for (block, lane) in checksum.dat `ck` (bytearray)."""
    i = 0x10 + block * 4
    ck[i + lane] = v & 0xFF
    ck[i + 2 + lane] = v >> 8


def self_check(ck):
    """True if checksum.dat `ck` passes its own check (even-byte and odd-byte folded sums both 1)."""
    return fold(sum(ck[0::2])) == 1 and fold(sum(ck[1::2])) == 1


def present(img) -> bool:
    """True if `img` has a self-consistent checksum.dat ('C1' header) at 0xFE0000."""
    ck = img[CK_OFFSET:CK_OFFSET + CK_SIZE]
    return ck[:2] == b"C1" and self_check(ck)


def bad_blocks(img):
    """Onboard blocks (0..0x7f) whose computed sums differ from checksum.dat. Empty = all good."""
    ck = img[CK_OFFSET:CK_OFFSET + CK_SIZE]
    return [b for b in range(0x80) if any(block_sum(img, b, l) != _get(ck, b, l) for l in (0, 1))]


def _balance(buf, positions, target, others):
    """Set the bytes at `positions` (all one lane) so that fold(others + their sum) == target.

    Each byte takes up to 255; raises ValueError if there are not enough positions.
    """
    for p in positions:
        buf[p] = 0
    need = (target - others) % 0xFFFF
    if need == 0 and target != 0:
        need = 0xFFFF if fold(others) != target else 0
    for p in positions:
        take = min(255, need)
        buf[p] = take
        need -= take
        if need == 0:
            break
    if need:
        raise ValueError("not enough compensation bytes")


def reseal_onboard(img: bytearray):
    """Update onboard block sums after a patch; returns the blocks whose sums changed.

    Input: the 16 MB onboard image (bytearray, changed in place). Raises ValueError if there is
    no valid checksum.dat, and AssertionError if the result does not verify."""
    ck = bytearray(img[CK_OFFSET:CK_OFFSET + CK_SIZE])
    if ck[:2] != b"C1" or not self_check(ck):
        raise ValueError("no valid checksum.dat at 0xFE0000")
    changed = []
    for b in range(LAST):
        for lane in (0, 1):
            v = block_sum(img, b, lane)
            if v != _get(ck, b, lane):
                _set(ck, b, lane, v)
                changed.append(b)
    # Block 0x7f contains checksum.dat itself, so its own stored sum can't simply be recomputed
    # (changing the file changes the block). Keep the stored value and make the block match it.
    targets = [_get(ck, LAST, lane) for lane in (0, 1)]
    for lane in (0, 1):
        pos = [p for p in SELF_COMP if p % 2 == lane]
        others = sum(ck[p] for p in range(lane, len(ck), 2) if p not in SELF_COMP)
        _balance(ck, pos, 1, others)
    assert self_check(ck)
    img[CK_OFFSET:CK_OFFSET + CK_SIZE] = ck
    base = LAST * BLOCK
    for lane in (0, 1):
        pos = [p for p in BLOCK127_COMP if (p - base) % 2 == lane]
        ps = set(pos)
        others = sum(img[p] for p in range(base + lane, base + BLOCK, 2) if p not in ps)
        _balance(img, pos, targets[lane], others)
    bad = bad_blocks(img)
    assert not bad, f"reseal did not verify: {bad}"
    return sorted(set(changed))
