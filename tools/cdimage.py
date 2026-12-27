"""Read and patch files in place inside a CD image: a raw MODE1/2352 .bin (from a .cue) or a
2048-byte-per-sector .iso.

Only same-size, in-place replacement is supported: the file keeps its sectors, so the ISO 9660
directory needs no change. For a raw .bin every sector touched gets its EDC and ECC (P and Q
parity) recomputed, as a drive expects (ECMA-130 Annex A/B); `verify_sector` checks them.

The ISO 9660 reading is minimal (root and subdirectories, 8.3 names with ";1"); it is written for
this project, in the spirit of DDRShine's tools/disc/iso9660.py.

It is a library (no command line); tools/wheeltimer.py uses it to patch GAME.DAT inside a .bin.

    import cdimage
    im = cdimage.Image("Source/573 - DDR 5th Mix/DDR5thMix.bin")
    im.raw, im.find("/GAME.DAT")                  # (True, (119152, 16777216)): LBA and size
    game = im.read_file("/GAME.DAT")              # 16 MB of user data
    im.close()
    im = cdimage.Image("copy.bin", write=True)    # patch a copy, never the original
    im.replace_file("/GAME.DAT", new_game)        # same size only; EDC/ECC redone per sector
    im.close()

Raw MODE1 sector layout (2352 bytes): 0x000 sync (00 FF*10 00), 0x00C header (MSF + mode 1),
0x010 user data (2048), 0x810 EDC (u32 LE over 0x000..0x80F), 0x814 8 zero bytes,
0x81C P parity (172 bytes), 0x8C8 Q parity (104 bytes). docs/architecture.md has more.
"""
import os
import struct

RAW = 2352
USER = 2048
DATA_OFF = 16          # MODE1 raw: 12 sync + 4 header bytes, then 2048 user bytes


# ---------------------------------------------------------------- EDC / ECC (MODE1)
def _edc_table():
    """The 256-entry lookup table for the CD-ROM EDC (CRC-32 variant, polynomial 0xD8018001, reflected)."""
    t = []
    for i in range(256):
        e = i
        for _ in range(8):
            e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
        t.append(e)
    return t


EDC_T = _edc_table()
ECC_F = [((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFF for i in range(256)]
ECC_B = [0] * 256
for _i in range(256):
    ECC_B[_i ^ ECC_F[_i]] = _i


def edc(data) -> int:
    """The 32-bit EDC of `data` as stored at raw-sector offset 0x810 of a MODE1 sector (bytes 0..0x80F)."""
    e = 0
    for b in data:
        e = (e >> 8) ^ EDC_T[(e ^ b) & 0xFF]
    return e


def _ecc_block(src, major_count, minor_count, major_mult, minor_inc):
    """Reed-Solomon product code parity over `src` (ECMA-130 Annex A).

    Called with (86, 24, 2, 86) for the 172 P-parity bytes and (52, 43, 86, 88) for the 104
    Q-parity bytes. Returns major_count * 2 parity bytes.
    """
    size = major_count * minor_count
    out = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = ECC_F[a]
        a = ECC_B[ECC_F[a] ^ b]
        out[major] = a
        out[major + major_count] = a ^ b
    return out


def fix_sector(sec: bytearray):
    # P parity covers header + user data + EDC + zero fill (0xC..0x81B) as 86 columns of 24;
    # Q parity covers the same plus P (0xC..0x8C7) as 52 diagonals of 43.
    """Recompute EDC (0x810), zero fill (0x814) and P/Q parity of a MODE1 raw sector in place."""
    assert len(sec) == RAW and sec[15] == 1, "not a MODE1 raw sector"
    struct.pack_into("<I", sec, 0x810, edc(sec[0:0x810]))
    sec[0x814:0x81C] = bytes(8)
    sec[0x81C:0x8C8] = _ecc_block(sec[0xC:0x81C], 86, 24, 2, 86)
    sec[0x8C8:0x930] = _ecc_block(sec[0xC:0x8C8], 52, 43, 86, 88)


def verify_sector(sec) -> bool:
    """True if a raw 2352-byte MODE1 sector's EDC, zero fill and P/Q parity are all correct."""
    s = bytearray(sec)
    fix_sector(s)
    return bytes(s) == bytes(sec)


# ---------------------------------------------------------------- image access
class Image:
    """A CD image file opened for reading (or in-place writing with write=True).

    Detects raw 2352-byte sectors by the 12-byte sync pattern at offset 0; otherwise assumes
    2048-byte sectors. Attributes: path, raw (bool), sector (2352 or 2048), f (the open file).
    Raises ValueError if the size is not a whole number of sectors.
    """
    def __init__(self, path, write=False):
        """Open `path` ('r+b' if write else 'rb') and detect the sector size."""
        self.path = path
        self.f = open(path, "r+b" if write else "rb")
        size = os.path.getsize(path)
        self.f.seek(0)
        head = self.f.read(12)
        self.raw = head == b"\x00" + b"\xff" * 10 + b"\x00"      # the MODE1 sync pattern
        self.sector = RAW if self.raw else USER
        if size % self.sector:
            raise ValueError(f"{path}: size is not a whole number of {self.sector}-byte sectors")

    def read(self, lba, count=1) -> bytes:
        """User data (2048 bytes per sector) of `count` sectors from `lba`, concatenated."""
        out = bytearray()
        for i in range(count):
            self.f.seek((lba + i) * self.sector)
            s = self.f.read(self.sector)
            out += s[DATA_OFF:DATA_OFF + USER] if self.raw else s
        return bytes(out)

    def write(self, lba, data: bytes):
        """Write user data (a multiple of 2048 bytes) from sector `lba`; raw sectors get new EDC/ECC."""
        assert len(data) % USER == 0
        for i in range(len(data) // USER):
            chunk = data[i * USER:(i + 1) * USER]
            pos = (lba + i) * self.sector
            if self.raw:
                self.f.seek(pos)
                sec = bytearray(self.f.read(RAW))
                if sec[DATA_OFF:DATA_OFF + USER] == chunk:
                    continue                 # unchanged: keep the original sector byte for byte
                sec[DATA_OFF:DATA_OFF + USER] = chunk
                fix_sector(sec)
                self.f.seek(pos)
                self.f.write(sec)
            else:
                self.f.seek(pos)
                self.f.write(chunk)

    def raw_sector(self, lba) -> bytes:
        """The whole stored sector at `lba` (2352 bytes for a raw image, 2048 for an .iso)."""
        self.f.seek(lba * self.sector)
        return self.f.read(self.sector)

    # ISO 9660
    def _dir(self, lba, size):
        """Yield (name, extent lba, size, is_dir) for each record of the directory at lba/size."""
        data = self.read(lba, (size + USER - 1) // USER)
        i = 0
        while i < size:
            n = data[i]
            if n == 0:                       # records don't cross sectors: skip to the next one
                i = (i // USER + 1) * USER
                continue
            rec = data[i:i + n]
            ext, sz = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            name = rec[33:33 + rec[32]].decode("ascii", "replace").split(";")[0]
            yield name, ext, sz, bool(rec[25] & 2)
            i += n

    def find(self, path):
        """(lba, size) of a file such as /GAME.DAT."""
        pvd = self.read(16)
        assert pvd[1:6] == b"CD001", "no ISO 9660 volume"
        root = pvd[156:156 + 34]
        lba, size = struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0]
        for part in [p for p in path.upper().split("/") if p]:
            for name, ext, sz, is_dir in self._dir(lba, size):
                if name == part:
                    lba, size = ext, sz
                    break
            else:
                raise FileNotFoundError(path)
        return lba, size

    def read_file(self, path) -> bytes:
        """The bytes of the file at `path` (e.g. '/GAME.DAT')."""
        lba, size = self.find(path)
        return self.read(lba, (size + USER - 1) // USER)[:size]

    def replace_file(self, path, data: bytes):
        """Overwrite the file at `path` in place with `data`, which must be exactly the same size.

        The tail of the last sector beyond the file is kept. Raw sectors that actually change get
        new EDC/ECC; unchanged sectors are not rewritten. Raises ValueError on a size mismatch.
        """
        lba, size = self.find(path)
        if len(data) != size:
            raise ValueError(f"{path}: in-place replacement needs the same size ({size}), got {len(data)}")
        pad = (-len(data)) % USER
        old_tail = self.read(lba + len(data) // USER, 1)[len(data) % USER:] if pad else b""
        self.write(lba, data + old_tail[:pad])

    def close(self):
        """Close the underlying file."""
        self.f.close()
