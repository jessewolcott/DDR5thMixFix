"""boot/checksum.dat in a System 573 onboard flash image (GAME.DAT / 5G): per-128 KB-block sums.

Copied and trimmed from DDRShine's tools/disc/checksum.py (H:\\Github\\DDRShine), where the format
was worked out. From there: only the test menu's FLASH ROM CHECK compares these sums; nothing
enforces them at boot or install on the SuperDisc builds. Keeping them right costs nothing, so
the patch tools here reseal the image after changing it.

File (8 KB, at onboard 0xFE0000 in 5thMIX): 16-byte header ("C1", onboard block count 0x80, card
block count), then 4 bytes per block at 0x10 + index*4: [sum_lo lane0, sum_lo lane1, sum_hi lane0,
sum_hi lane1]. A block sum is the 16-bit end-around-carry sum of every other byte (lane 0 = even
offsets, lane 1 = odd) over 0x20000 bytes; block 0 skips its first 0x20 bytes. The file checks
itself: the folded sums of its even and of its odd bytes must both be 1.

`reseal_onboard` only touches onboard entries (the card image is unchanged by our patches, so its
entries stay valid), rebalances the file's self check with its spare bytes 0x1C00..0x1FFF, and
keeps the last block's (0x7f, which holds the file) stored sum by adjusting the 0xFF padding at
0xFEF000..0xFEFFFF.
"""
import struct

BLOCK = 0x20000
CK_OFFSET = 0xFE0000
CK_SIZE = 0x2000
SELF_COMP = range(0x1C00, 0x2000)
BLOCK127_COMP = range(0xFEF000, 0xFF0000)
LAST = 0x7F


def fold(v):
    while v > 0xFFFF:
        v = (v & 0xFFFF) + (v >> 16)
    return v


def block_sum(img, block, lane):
    skip = 0x20 if block == 0 else 0
    return fold(sum(img[block * BLOCK + lane + skip:(block + 1) * BLOCK:2]))


def _get(ck, block, lane):
    i = 0x10 + block * 4
    return ck[i + 2 + lane] << 8 | ck[i + lane]


def _set(ck, block, lane, v):
    i = 0x10 + block * 4
    ck[i + lane] = v & 0xFF
    ck[i + 2 + lane] = v >> 8


def self_check(ck):
    return fold(sum(ck[0::2])) == 1 and fold(sum(ck[1::2])) == 1


def present(img) -> bool:
    ck = img[CK_OFFSET:CK_OFFSET + CK_SIZE]
    return ck[:2] == b"C1" and self_check(ck)


def bad_blocks(img):
    ck = img[CK_OFFSET:CK_OFFSET + CK_SIZE]
    return [b for b in range(0x80) if any(block_sum(img, b, l) != _get(ck, b, l) for l in (0, 1))]


def _balance(buf, positions, target, others):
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
    """Update onboard block sums after a patch; returns the blocks whose sums changed."""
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
