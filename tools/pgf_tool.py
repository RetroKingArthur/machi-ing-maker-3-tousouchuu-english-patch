#!/usr/bin/env python3
"""pgf_tool.py - read, verify and write PSP PGF bitmap fonts.

Commands
    info      FILE.pgf            header fields, table sizes, glyph count, file size
    roundtrip FILE.pgf OUT.pgf    parse everything into a model, serialise it again, compare
    dump      FILE.pgf OUTDIR     one PNG per glyph + glyphs.json with all metrics
    build     SPEC.json OUT.pgf   build a font from a TTF/OTF plus icon PNGs

The format is documented in docs/PGF_FORMAT.md.  info/roundtrip need only the
standard library; dump/build need Pillow.
"""
import json
import os
import struct
import sys

# ----------------------------------------------------------------------------
# Header layout (0x188 bytes, little endian).  (name, struct format).
# Fields called unk_* are not understood; they are carried verbatim.
# ----------------------------------------------------------------------------
HEADER_FIELDS = [
    ('headerOffset', 'H'),        # 0x000
    ('headerSize', 'H'),          # 0x002
    ('magic', '4s'),              # 0x004 "PGF0"
    ('revision', 'i'),            # 0x008
    ('version', 'i'),             # 0x00C
    ('charMapLength', 'i'),       # 0x010
    ('charPointerLength', 'i'),   # 0x014
    ('charMapBpe', 'i'),          # 0x018
    ('charPointerBpe', 'i'),      # 0x01C
    ('unk_020', '2s'),            # 0x020
    ('bpp', 'B'),                 # 0x022
    ('unk_023', 'B'),             # 0x023
    ('hSize', 'i'),               # 0x024 26.6 points
    ('vSize', 'i'),               # 0x028
    ('hResolution', 'i'),         # 0x02C 26.6 dpi
    ('vResolution', 'i'),         # 0x030
    ('unk_034', 'B'),             # 0x034
    ('fontName', '64s'),          # 0x035
    ('fontType', '64s'),          # 0x075
    ('unk_0B5', 'B'),             # 0x0B5
    ('firstGlyph', 'H'),          # 0x0B6
    ('lastGlyph', 'H'),           # 0x0B8
    ('unk_0BA', '26s'),           # 0x0BA
    ('maxAscender', 'i'),         # 0x0D4 26.6 pixels from here on
    ('maxDescender', 'i'),        # 0x0D8
    ('maxLeftXAdjust', 'i'),      # 0x0DC
    ('maxBaseYAdjust', 'i'),      # 0x0E0
    ('minCenterXAdjust', 'i'),    # 0x0E4
    ('maxTopYAdjust', 'i'),       # 0x0E8
    ('maxAdvanceH', 'i'),         # 0x0EC
    ('maxAdvanceV', 'i'),         # 0x0F0
    ('maxSizeH', 'i'),            # 0x0F4
    ('maxSizeV', 'i'),            # 0x0F8
    ('maxGlyphWidth', 'H'),       # 0x0FC whole pixels
    ('maxGlyphHeight', 'H'),      # 0x0FE
    ('unk_100', '2s'),            # 0x100
    ('dimTableLength', 'B'),      # 0x102
    ('xAdjustTableLength', 'B'),  # 0x103
    ('yAdjustTableLength', 'B'),  # 0x104
    ('advanceTableLength', 'B'),  # 0x105
    ('unk_106', '102s'),          # 0x106
    ('shadowMapLength', 'i'),     # 0x16C
    ('shadowMapBpe', 'i'),        # 0x170
    ('unk_174', '4s'),            # 0x174
    ('shadowScaleX', 'i'),        # 0x178
    ('shadowScaleY', 'i'),        # 0x17C
    ('unk_180', '8s'),            # 0x180
]
HEADER_STRUCT = struct.Struct('<' + ''.join(f for _, f in HEADER_FIELDS))
assert HEADER_STRUCT.size == 0x188
REV3_FIELDS = ['compCharMapBpe1', 'compCharMapLength1', 'compCharMapBpe2',
               'compCharMapLength2', 'unk_rev3']

FLAG_H_ROWS, FLAG_V_ROWS = 1, 2
FLAG_DIM_IDX, FLAG_XADJ_IDX, FLAG_YADJ_IDX, FLAG_ADV_IDX = 4, 8, 16, 32
METRICS = (('dimension', FLAG_DIM_IDX), ('xAdjust', FLAG_XADJ_IDX),
           ('yAdjust', FLAG_YADJ_IDX), ('advance', FLAG_ADV_IDX))
GLYPH_ALIGN = 4          # char pointers count 4-byte units
PPSSPP_GLYPH_GUARD = 128  # PPSSPP refuses glyph records that start in the last 128 bytes


class PGFError(Exception):
    pass


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


def table_bytes(length, bpe):
    """Byte size of a bit-packed table: rounded up to a whole 32-bit word."""
    return ((length * bpe + 31) & ~31) // 8


def unpack_bits(data, length, bpe):
    v = int.from_bytes(data, 'little')
    mask = (1 << bpe) - 1
    return [(v >> (i * bpe)) & mask for i in range(length)], v >> (length * bpe)


def pack_bits(entries, bpe, pad=0):
    v = 0
    for i, e in enumerate(entries):
        if e < 0 or e >> bpe:
            raise PGFError('value %d does not fit in %d bits' % (e, bpe))
        v |= e << (i * bpe)
    n = len(entries)
    size = table_bytes(n, bpe)
    v |= pad << (n * bpe)
    return v.to_bytes(size, 'little')


# ----------------------------------------------------------------------------
# Bitmap run-length coding (4 bits per pixel, nibbles consumed low bit first)
# ----------------------------------------------------------------------------
def rle_cost(tokens):
    """Size of a token list in nibbles."""
    return sum(2 if t[0] == 'R' else 1 + len(t[1]) for t in tokens)


def tokens_to_pixels(tokens):
    px = []
    for t in tokens:
        if t[0] == 'R':
            px.extend([t[2]] * t[1])
        else:
            px.extend(t[1])
    return px


def rle_encode(px):
    """Smallest possible token list for a pixel sequence (dynamic programming).

    Tokens: ('R', count 1..8, value)  -> 2 nibbles
            ('L', [values] 1..8)      -> 1 + n nibbles
    """
    n = len(px)
    run = [1] * (n + 1)
    for i in range(n - 2, -1, -1):
        if px[i] == px[i + 1]:
            run[i] = run[i + 1] + 1
    cost = [0] * (n + 1)
    choice = [None] * n
    for i in range(n - 1, -1, -1):
        best = None
        for k in range(min(8, run[i]), 0, -1):          # runs, longest first
            c = 2 + cost[i + k]
            if best is None or c < best[0]:
                best = (c, 'R', k)
        for k in range(min(8, n - i), 0, -1):           # literals, longest first
            c = 1 + k + cost[i + k]
            if c < best[0]:
                best = (c, 'L', k)
        cost[i] = best[0]
        choice[i] = best
    out = []
    i = 0
    while i < n:
        _, kind, k = choice[i]
        out.append(('R', k, px[i]) if kind == 'R' else ('L', list(px[i:i + k])))
        i += k
    return out


def rows_to_stream(rows, w, h, vertical):
    """rows[y][x] -> pixel sequence in file order."""
    if vertical:
        return [rows[y][x] for x in range(w) for y in range(h)]
    return [rows[y][x] for y in range(h) for x in range(w)]


def stream_to_rows(px, w, h, vertical):
    if vertical:
        return [[px[x * h + y] for x in range(w)] for y in range(h)]
    return [[px[y * w + x] for x in range(w)] for y in range(h)]


# ----------------------------------------------------------------------------
# Glyph records
# ----------------------------------------------------------------------------
class Glyph:
    """One record of the font data area.

    size        value of the 14-bit size field (bytes used by header + bitmap)
    w,h         bitmap size in pixels;  left,top  signed bitmap origin
    flags       6 bits: bits 0-1 direction (1 = rows, 2 = columns),
                bits 2-5 "metric is an 8-bit table index" for dim/xAdj/yAdj/adv
    shadowFlags raw 7 bits, shadowID 9 bits
    metrics     dict name -> ('idx', n) or ('val', h, v)   (h, v unsigned 32 bit)
    tokens      RLE token list as stored; pixels are tokens_to_pixels(tokens)
    trailer     (nbits, value): every bit between the end of the bitmap and the
                start of the next record (alignment padding, or shadow glyph data)
    """
    __slots__ = ('size', 'w', 'h', 'left', 'top', 'flags', 'shadowFlags',
                 'shadowID', 'metrics', 'tokens', 'trailer', 'offset')

    def pixels(self):
        return tokens_to_pixels(self.tokens)

    def rows(self):
        return stream_to_rows(self.pixels(), self.w, self.h,
                              (self.flags & 3) == FLAG_V_ROWS)


def parse_glyph(seg, offset):
    """seg: all bytes from this record's start to the next record (or EOF)."""
    total = len(seg) * 8
    v = int.from_bytes(seg, 'little')
    pos = 0

    def get(n):
        nonlocal pos
        if pos + n > total:
            raise PGFError('glyph record at font data offset 0x%X runs past its '
                           'segment (%d bytes)' % (offset, len(seg)))
        r = (v >> pos) & ((1 << n) - 1)
        pos += n
        return r

    g = Glyph()
    g.offset = offset
    g.size = get(14)
    g.w = get(7)
    g.h = get(7)
    g.left = get(7)
    g.top = get(7)
    if g.left >= 64:
        g.left -= 128
    if g.top >= 64:
        g.top -= 128
    g.flags = get(6)
    g.shadowFlags = get(7)
    g.shadowID = get(9)
    g.metrics = {}
    for name, bit in METRICS:
        if g.flags & bit:
            g.metrics[name] = ('idx', get(8))
        else:
            a = get(32)
            g.metrics[name] = ('val', a, get(32))
    if (g.flags & 3) not in (FLAG_H_ROWS, FLAG_V_ROWS):
        raise PGFError('glyph at 0x%X: bad direction bits %d' % (offset, g.flags & 3))
    n = g.w * g.h
    done = 0
    toks = []
    while done < n:
        nib = get(4)
        if nib < 8:
            cnt = nib + 1
            toks.append(('R', cnt, get(4)))
        else:
            cnt = 16 - nib
            toks.append(('L', [get(4) for _ in range(cnt)]))
        done += cnt
    if done != n:
        raise PGFError('glyph at 0x%X: bitmap overruns w*h by %d pixels' % (offset, done - n))
    g.tokens = toks
    g.trailer = (total - pos, v >> pos)
    return g


def serialise_glyph(g, recompute_size=True):
    v = 0
    pos = 0

    def put(n, x):
        nonlocal v, pos
        if x < 0 or x >> n:
            raise PGFError('glyph field value %d does not fit in %d bits' % (x, n))
        v |= x << pos
        pos += n

    put(14, 0)
    put(7, g.w)
    put(7, g.h)
    if not (-64 <= g.left < 64 and -64 <= g.top < 64):
        raise PGFError('glyph left/top out of the signed 7-bit range')
    put(7, g.left & 0x7F)
    put(7, g.top & 0x7F)
    put(6, g.flags)
    put(7, g.shadowFlags)
    put(9, g.shadowID)
    for name, bit in METRICS:
        m = g.metrics[name]
        if bool(g.flags & bit) != (m[0] == 'idx'):
            raise PGFError('glyph flags disagree with metric kind for ' + name)
        if m[0] == 'idx':
            put(8, m[1])
        else:
            put(32, m[1] & 0xFFFFFFFF)
            put(32, m[2] & 0xFFFFFFFF)
    npx = 0
    for t in g.tokens:
        if t[0] == 'R':
            put(4, t[1] - 1)
            put(4, t[2])
            npx += t[1]
        else:
            put(4, 16 - len(t[1]))
            for x in t[1]:
                put(4, x)
            npx += len(t[1])
    if npx != g.w * g.h:
        raise PGFError('token list covers %d pixels, bitmap has %d' % (npx, g.w * g.h))
    size = (pos + 7) // 8
    if recompute_size:
        g.size = size
    if g.size >> 14:
        raise PGFError('glyph record too large')
    v |= g.size
    nbits, tv = g.trailer if g.trailer is not None else (None, 0)
    if nbits is None:                       # new glyph: zero pad to alignment
        nbits = (-pos) % (GLYPH_ALIGN * 8)
    v |= tv << pos
    pos += nbits
    if pos % 8:
        raise PGFError('glyph record does not end on a byte boundary')
    return v.to_bytes(pos // 8, 'little')


# ----------------------------------------------------------------------------
# Whole-file model
# ----------------------------------------------------------------------------
class PGF:
    """In-memory model.  Nothing of the source bytes is kept besides these fields."""

    def __init__(self):
        self.header = {}
        self.rev3 = None              # dict of REV3_FIELDS for revision 3 files
        self.dimTable = []            # lists of (h, v) signed 26.6 pairs
        self.xAdjustTable = []
        self.yAdjustTable = []
        self.advanceTable = []
        self.shadowMap = []
        self.shadowMapPad = 0         # bits padding each bit table to 32 bits
        self.compTable1 = []          # rev 3: (u16, u16) pairs
        self.compTable2 = []
        self.charMap = []             # code - firstGlyph -> glyph index
        self.charMapPad = 0
        self.charPointerPad = 0
        self.fontDataPrefix = b''     # bytes before the first glyph record
        self.records = []             # Glyph objects in file order
        self.glyphRecord = []         # glyph index -> index into self.records
        self.fontDataSuffix = b''     # bytes appended after the last record

    # -- reading --------------------------------------------------------------
    @classmethod
    def parse(cls, d):
        self = cls()
        if len(d) < HEADER_STRUCT.size:
            raise PGFError('file shorter than a PGF header')
        vals = HEADER_STRUCT.unpack_from(d, 0)
        h = self.header = {n: v for (n, _), v in zip(HEADER_FIELDS, vals)}
        if h['magic'] != b'PGF0':
            raise PGFError('bad magic %r' % h['magic'])
        if h['headerOffset'] != 0 or h['headerSize'] != HEADER_STRUCT.size:
            raise PGFError('unexpected headerOffset/headerSize %d/%d'
                           % (h['headerOffset'], h['headerSize']))
        p = HEADER_STRUCT.size
        if h['revision'] == 3:
            self.rev3 = dict(zip(REV3_FIELDS, struct.unpack_from('<5i', d, p)))
            p += 20

        def pairs(n):
            nonlocal p
            t = [struct.unpack_from('<ii', d, p + 8 * i) for i in range(n)]
            p += 8 * n
            return t

        self.dimTable = pairs(h['dimTableLength'])
        self.xAdjustTable = pairs(h['xAdjustTableLength'])
        self.yAdjustTable = pairs(h['yAdjustTableLength'])
        self.advanceTable = pairs(h['advanceTableLength'])

        def bittable(length, bpe):
            nonlocal p
            size = table_bytes(length, bpe)
            if p + size > len(d):
                raise PGFError('table runs past end of file')
            t, pad = unpack_bits(d[p:p + size], length, bpe)
            p += size
            return t, pad

        self.shadowMap, self.shadowMapPad = bittable(h['shadowMapLength'], h['shadowMapBpe'])
        if self.rev3 is not None:
            n1 = self.rev3['compCharMapLength1'] & 0xFFFF
            n2 = self.rev3['compCharMapLength2'] & 0xFFFF
            self.compTable1 = [struct.unpack_from('<HH', d, p + 4 * i) for i in range(n1)]
            p += 4 * n1
            self.compTable2 = [struct.unpack_from('<HH', d, p + 4 * i) for i in range(n2)]
            p += 4 * n2
        self.charMap, self.charMapPad = bittable(h['charMapLength'], h['charMapBpe'])
        ptrs, self.charPointerPad = bittable(h['charPointerLength'], h['charPointerBpe'])
        fd = d[p:]
        self.fontDataOffset = p
        starts = sorted(set(ptrs))
        for s in starts:
            if s * GLYPH_ALIGN >= len(fd):
                raise PGFError('char pointer %d is outside the font data' % s)
        self.fontDataPrefix = fd[:starts[0] * GLYPH_ALIGN] if starts else fd
        rec_of = {}
        for i, s in enumerate(starts):
            e = starts[i + 1] * GLYPH_ALIGN if i + 1 < len(starts) else len(fd)
            rec_of[s] = len(self.records)
            self.records.append(parse_glyph(fd[s * GLYPH_ALIGN:e], s * GLYPH_ALIGN))
        self.glyphRecord = [rec_of[s] for s in ptrs]
        return self

    @classmethod
    def load(cls, path):
        with open(path, 'rb') as f:
            return cls.parse(f.read())

    # -- writing --------------------------------------------------------------
    def serialise(self, recompute_sizes=True):
        h = dict(self.header)
        blobs = [serialise_glyph(g, recompute_sizes) for g in self.records]
        offs = []
        pos = len(self.fontDataPrefix)
        for b in blobs:
            if pos % GLYPH_ALIGN:
                raise PGFError('glyph record not %d-byte aligned' % GLYPH_ALIGN)
            offs.append(pos // GLYPH_ALIGN)
            pos += len(b)
        ptrs = [offs[r] for r in self.glyphRecord]
        h['charMapLength'] = len(self.charMap)
        h['charPointerLength'] = len(ptrs)
        h['dimTableLength'] = len(self.dimTable)
        h['xAdjustTableLength'] = len(self.xAdjustTable)
        h['yAdjustTableLength'] = len(self.yAdjustTable)
        h['advanceTableLength'] = len(self.advanceTable)
        h['shadowMapLength'] = len(self.shadowMap)
        out = [HEADER_STRUCT.pack(*[h[n] for n, _ in HEADER_FIELDS])]
        if self.rev3 is not None:
            r = dict(self.rev3)
            r['compCharMapLength1'] = (r['compCharMapLength1'] & ~0xFFFF) | len(self.compTable1)
            r['compCharMapLength2'] = (r['compCharMapLength2'] & ~0xFFFF) | len(self.compTable2)
            out.append(struct.pack('<5i', *[r[n] for n in REV3_FIELDS]))
        for t in (self.dimTable, self.xAdjustTable, self.yAdjustTable, self.advanceTable):
            for a, b in t:
                out.append(struct.pack('<ii', a, b))
        out.append(pack_bits(self.shadowMap, h['shadowMapBpe'], self.shadowMapPad))
        for t in (self.compTable1, self.compTable2):
            for a, b in t:
                out.append(struct.pack('<HH', a, b))
        out.append(pack_bits(self.charMap, h['charMapBpe'], self.charMapPad))
        out.append(pack_bits(ptrs, h['charPointerBpe'], self.charPointerPad))
        out.append(self.fontDataPrefix)
        out.extend(blobs)
        out.append(self.fontDataSuffix)
        return b''.join(out)

    # -- queries --------------------------------------------------------------
    def missing_index(self):
        return (1 << self.header['charMapBpe']) - 1

    def compressed_index(self, c):
        """rev 3 only: translate (code - firstGlyph) through compression table 1."""
        idx = 0
        for a, b in self.compTable1:
            if a <= c < a + b:
                return idx + c - a
            idx += b
        return None

    def glyph_index(self, code):
        c = code - self.header['firstGlyph']
        if c < 0:
            return None
        if self.rev3 is not None:
            c = self.compressed_index(c)
            if c is None:
                return None
        if c >= len(self.charMap):
            return None
        gi = self.charMap[c]
        return gi if gi < len(self.glyphRecord) else None

    def glyph(self, gi):
        return self.records[self.glyphRecord[gi]]

    def code_points(self):
        """glyph index -> list of character codes mapped to it."""
        out = {}
        first = self.header['firstGlyph']
        if self.rev3 is None:
            for c, gi in enumerate(self.charMap):
                if gi < len(self.glyphRecord):
                    out.setdefault(gi, []).append(first + c)
        else:
            idx = 0
            for a, b in self.compTable1:
                for k in range(b):
                    if idx + k < len(self.charMap):
                        gi = self.charMap[idx + k]
                        if gi < len(self.glyphRecord):
                            out.setdefault(gi, []).append(first + a + k)
                idx += b
        return out

    def metric(self, g, name):
        """Resolve a glyph metric to a signed (h, v) pair, or None if the index is bad."""
        m = g.metrics[name]
        if m[0] == 'val':
            return (s32(m[1]), s32(m[2]))
        table = {'dimension': self.dimTable, 'xAdjust': self.xAdjustTable,
                 'yAdjust': self.yAdjustTable, 'advance': self.advanceTable}[name]
        return table[m[1]] if m[1] < len(table) else None

    def derived_maxima(self):
        """Header maxima as they would be computed from the glyph metrics."""
        gl = [self.glyph(i) for i in range(len(self.glyphRecord))]

        def col(name, k):
            return [m[k] for m in (self.metric(g, name) for g in gl) if m is not None]
        r = {}
        for key, fn, name, k in (('maxLeftXAdjust', max, 'xAdjust', 0),
                                 ('maxBaseYAdjust', max, 'yAdjust', 0),
                                 ('minCenterXAdjust', min, 'xAdjust', 1),
                                 ('maxTopYAdjust', max, 'yAdjust', 1),
                                 ('maxAdvanceH', max, 'advance', 0),
                                 ('maxAdvanceV', max, 'advance', 1),
                                 ('maxSizeH', max, 'dimension', 0),
                                 ('maxSizeV', max, 'dimension', 1)):
            v = col(name, k)
            r[key] = fn(v) if v else 0
        r['maxGlyphWidth'] = max([g.w for g in gl] or [0])
        r['maxGlyphHeight'] = max([g.h for g in gl] or [0])
        return r


# ----------------------------------------------------------------------------
# info
# ----------------------------------------------------------------------------
def cstr(b):
    return b.split(b'\0')[0].decode('latin-1')


def fx(v):
    return '%d (%.4g)' % (v, v / 64.0)


def cmd_info(path):
    with open(path, 'rb') as f:
        d = f.read()
    pgf = PGF.parse(d)
    h = pgf.header
    print('file            %s' % path)
    print('file size       %d bytes' % len(d))
    print('magic           %s   headerOffset %d   headerSize 0x%X'
          % (h['magic'].decode('latin-1'), h['headerOffset'], h['headerSize']))
    print('revision        %d   version %d' % (h['revision'], h['version']))
    print('font name/type  %r / %r' % (cstr(h['fontName']), cstr(h['fontType'])))
    print('bpp             %d' % h['bpp'])
    print('point size      h %s  v %s   (26.6)' % (fx(h['hSize']), fx(h['vSize'])))
    print('resolution      h %s  v %s dpi' % (fx(h['hResolution']), fx(h['vResolution'])))
    print('  -> em square  %.4g x %.4g pixels' % (
        h['hSize'] / 64 * h['hResolution'] / 64 / 72, h['vSize'] / 64 * h['vResolution'] / 64 / 72))
    print('code range      first 0x%04X  last 0x%04X' % (h['firstGlyph'], h['lastGlyph']))
    print('char map        %d entries x %d bits = %d bytes (pad bits 0x%X)' % (
        h['charMapLength'], h['charMapBpe'],
        table_bytes(h['charMapLength'], h['charMapBpe']), pgf.charMapPad))
    print('char pointers   %d entries x %d bits = %d bytes (pad bits 0x%X)' % (
        h['charPointerLength'], h['charPointerBpe'],
        table_bytes(h['charPointerLength'], h['charPointerBpe']), pgf.charPointerPad))
    print('shadow map      %d entries x %d bits; shadow scale %s, %s' % (
        h['shadowMapLength'], h['shadowMapBpe'], fx(h['shadowScaleX']), fx(h['shadowScaleY'])))
    if pgf.rev3 is not None:
        print('rev3 extra      %s; comp tables %d + %d entries' % (
            pgf.rev3, len(pgf.compTable1), len(pgf.compTable2)))
    print('metric tables   dimension %d, xAdjust %d, yAdjust %d, advance %d entries (8 bytes each)'
          % (len(pgf.dimTable), len(pgf.xAdjustTable), len(pgf.yAdjustTable), len(pgf.advanceTable)))
    print('max ascender    %s   max descender %s' % (fx(h['maxAscender']), fx(h['maxDescender'])))
    dm = pgf.derived_maxima()
    for k in ('maxLeftXAdjust', 'maxBaseYAdjust', 'minCenterXAdjust', 'maxTopYAdjust',
              'maxAdvanceH', 'maxAdvanceV', 'maxSizeH', 'maxSizeV'):
        print('%-16s%-18s from glyphs: %s%s' % (k, fx(h[k]), fx(dm[k]),
                                               '' if dm[k] == h[k] else '   <-- differs'))
    for k in ('maxGlyphWidth', 'maxGlyphHeight'):
        print('%-16s%-18d from glyphs: %d%s' % (k, h[k], dm[k], '' if dm[k] == h[k] else '   <-- differs'))
    for k in ('unk_020', 'unk_023', 'unk_034', 'unk_0B5', 'unk_0BA', 'unk_100', 'unk_106',
              'unk_174', 'unk_180'):
        v = h[k]
        if isinstance(v, int):
            v = bytes([v])
        print('%-16s%s' % (k, v.hex() if any(v) else 'all zero (%d bytes)' % len(v)))
    mapped = sum(1 for c in pgf.charMap if c < len(pgf.glyphRecord))
    recs = pgf.records
    fdsize = len(d) - pgf.fontDataOffset
    print('glyphs          %d (%d distinct records); %d of %d char map entries mapped'
          % (len(pgf.glyphRecord), len(recs), mapped, len(pgf.charMap)))
    print('font data       offset 0x%X, %d bytes (prefix %d bytes)' % (
        pgf.fontDataOffset, fdsize, len(pgf.fontDataPrefix)))
    print('  directions    rows %d, columns %d' % (
        sum(1 for g in recs if g.flags & 3 == 1), sum(1 for g in recs if g.flags & 3 == 2)))
    print('  indexed metrics (dim/xAdj/yAdj/adv)  %s' % '/'.join(
        str(sum(1 for g in recs if g.flags & bit)) for _, bit in METRICS))
    print('  shadow        %d records with shadowFlags != 0, %d with shadowID != 0' % (
        sum(1 for g in recs if g.shadowFlags), sum(1 for g in recs if g.shadowID)))
    print('  trailers      %d records have non-zero bits after the bitmap; '
          '%d records are followed by more than 3 whole bytes' % (
              sum(1 for g in recs if g.trailer[1]), sum(1 for g in recs if g.trailer[0] >= 32)))
    late = sum(1 for g in recs if g.offset + PPSSPP_GLYPH_GUARD > fdsize)
    print('  %d record(s) start within the last %d bytes (current PPSSPP rejects those)'
          % (late, PPSSPP_GLYPH_GUARD))
    return 0


# ----------------------------------------------------------------------------
# roundtrip
# ----------------------------------------------------------------------------
def describe_region(pgf, off):
    h = pgf.header
    p = HEADER_STRUCT.size
    if off < p:
        q = 0
        for n, f in HEADER_FIELDS:
            sz = struct.calcsize('<' + f)
            if off < q + sz:
                return 'header field %s' % n
            q += sz
    regions = []
    if pgf.rev3 is not None:
        regions.append(('rev3 extra header', 20))
    regions += [('dimension table', 8 * len(pgf.dimTable)),
                ('xAdjust table', 8 * len(pgf.xAdjustTable)),
                ('yAdjust table', 8 * len(pgf.yAdjustTable)),
                ('advance table', 8 * len(pgf.advanceTable)),
                ('shadow map', table_bytes(h['shadowMapLength'], h['shadowMapBpe'])),
                ('charmap compression tables', 4 * (len(pgf.compTable1) + len(pgf.compTable2))),
                ('char map', table_bytes(h['charMapLength'], h['charMapBpe'])),
                ('char pointer table', table_bytes(h['charPointerLength'], h['charPointerBpe']))]
    for name, sz in regions:
        if off < p + sz:
            return '%s +0x%X' % (name, off - p)
        p += sz
    rel = off - p
    last = None
    for i, g in enumerate(pgf.records):
        if g.offset > rel:
            break
        last = (i, g)
    if last is None:
        return 'font data prefix +0x%X' % rel
    return 'glyph record %d (font data 0x%X) +0x%X' % (last[0], last[1].offset, rel - last[1].offset)


def cmd_roundtrip(src, dst):
    with open(src, 'rb') as f:
        d = f.read()
    pgf = PGF.parse(d)
    stored_sizes = [g.size for g in pgf.records]
    out = pgf.serialise(recompute_sizes=True)
    with open(dst, 'wb') as f:
        f.write(out)
    recs = pgf.records
    size_ok = sum(1 for g, s in zip(recs, stored_sizes) if g.size == s)
    # how the stored bitmaps compare with this tool's own encoder
    same_tok = smaller = 0
    orig_n = mine_n = 0
    for g in recs:
        mine = rle_encode(g.pixels())
        a, b = rle_cost(g.tokens), rle_cost(mine)
        orig_n += a
        mine_n += b
        same_tok += mine == g.tokens
        smaller += b < a
    print('%s: %d bytes, %d glyph records' % (src, len(d), len(recs)))
    print('  size fields equal to the recomputed record size: %d/%d' % (size_ok, len(recs)))
    print('  records with non-zero trailer bits (kept in the model): %d'
          % sum(1 for g in recs if g.trailer[1]))
    print('  bitmap coding: stored %d nibbles, this tool\'s encoder %d nibbles; '
          '%d/%d token lists identical, %d smaller'
          % (orig_n, mine_n, same_tok, len(recs), smaller))
    if out == d:
        print('  ROUNDTRIP OK: output is byte-identical (%d bytes) -> %s' % (len(out), dst))
        return 0
    print('  ROUNDTRIP MISMATCH: input %d bytes, output %d bytes' % (len(d), len(out)))
    diffs = [i for i in range(min(len(d), len(out))) if d[i] != out[i]]
    print('  %d differing bytes in the common length' % len(diffs))
    for i in diffs[:40]:
        print('    0x%06X: %02X -> %02X   %s' % (i, d[i], out[i], describe_region(pgf, i)))
    if len(diffs) > 40:
        print('    ... %d more' % (len(diffs) - 40))
    return 1


# ----------------------------------------------------------------------------
# dump
# ----------------------------------------------------------------------------
def cmd_dump(src, outdir):
    from PIL import Image
    pgf = PGF.load(src)
    os.makedirs(outdir, exist_ok=True)
    codes = pgf.code_points()
    h = pgf.header
    info = {'header': {k: (v.hex() if isinstance(v, bytes) and k.startswith('unk') else
                           cstr(v) if isinstance(v, bytes) else v) for k, v in h.items()},
            'tables': {'dimension': pgf.dimTable, 'xAdjust': pgf.xAdjustTable,
                       'yAdjust': pgf.yAdjustTable, 'advance': pgf.advanceTable},
            'glyphs': []}
    for gi in range(len(pgf.glyphRecord)):
        g = pgf.glyph(gi)
        name = 'g%05d' % gi
        cps = codes.get(gi, [])
        if cps:
            name += '_U%04X' % cps[0]
        entry = {'index': gi, 'codes': ['U+%04X' % c for c in cps], 'record': pgf.glyphRecord[gi],
                 'fontDataOffset': g.offset, 'size': g.size, 'w': g.w, 'h': g.h,
                 'left': g.left, 'top': g.top, 'flags': g.flags,
                 'direction': 'rows' if g.flags & 3 == 1 else 'columns',
                 'shadowFlags': g.shadowFlags, 'shadowID': g.shadowID,
                 'bitmapNibbles': rle_cost(g.tokens), 'trailerBits': g.trailer[0],
                 'trailerValue': '%X' % g.trailer[1]}
        for mname, _ in METRICS:
            m = g.metrics[mname]
            entry[mname] = {'index': m[1] if m[0] == 'idx' else None,
                            'value': pgf.metric(g, mname)}
        if g.w and g.h:
            img = Image.new('L', (g.w, g.h))
            img.putdata([p * 17 for row in g.rows() for p in row])
            img.save(os.path.join(outdir, name + '.png'))
            entry['png'] = name + '.png'
        info['glyphs'].append(entry)
    with open(os.path.join(outdir, 'glyphs.json'), 'w') as f:
        json.dump(info, f, indent=1)
    print('%d glyphs written to %s' % (len(pgf.glyphRecord), outdir))
    return 0


# ----------------------------------------------------------------------------
# build
# ----------------------------------------------------------------------------
# Header bytes not understood.  These are the values found in every PPSSPP
# reference font examined (ltn0-ltn15, jpn0, kr0) and are copied as constants.
REF_UNK_020 = bytes([4, 4])
REF_UNK_0BA = bytes.fromhex('00000000' '0100' + '00' * 10 + '0100' + '00' * 8)
REF_UNK_100 = bytes([4, 0])
REF_UNK_174 = bytes.fromhex('04060000')


def quantise(alpha, levels):
    """8-bit coverage -> 4-bit value restricted to `levels` grey levels."""
    if levels == 16:
        return (alpha * 15 + 127) // 255
    q = (alpha * (levels - 1) + 127) // 255
    return (q * 15 + (levels - 1) // 2) // (levels - 1)


def crop_rows(rows):
    """Trim empty borders.  Returns (rows, dx, dy)."""
    ys = [y for y, r in enumerate(rows) if any(r)]
    if not ys:
        return [], 0, 0
    w = len(rows[0])
    xs = [x for x in range(w) if any(r[x] for r in rows)]
    x0, x1, y0, y1 = xs[0], xs[-1] + 1, ys[0], ys[-1] + 1
    return [r[x0:x1] for r in rows[y0:y1]], x0, y0


def build_font(spec, base_dir):
    from PIL import Image, ImageFont

    def path(p):
        return p if os.path.isabs(p) else os.path.join(base_dir, p)

    px = int(spec['pixel_size'])
    levels = int(spec.get('grey_levels', 16))
    if not 2 <= levels <= 16:
        raise PGFError('grey_levels must be 2..16')
    step = int(spec.get('advance_step_64', 64))
    first, last = [int(str(x), 0) for x in spec['code_range']]
    font = ImageFont.truetype(path(spec['ttf']), px)
    big = ImageFont.truetype(path(spec['ttf']), px * 16)   # for unhinted advances

    glyphs = {}   # code -> dict(rows, left, top, adv)
    for code in range(first, last + 1):
        ch = chr(code)
        x0, y0, x1, y1 = font.getbbox(ch, anchor='ls')
        mask = font.getmask(ch, mode='L')
        mw, mh = mask.size
        rows = [[quantise(mask.getpixel((x, y)), levels) for x in range(mw)] for y in range(mh)]
        rows, dx, dy = crop_rows(rows)
        adv = big.getlength(ch) / 16.0
        adv64 = max(step, int(round(adv * 64 / step)) * step)
        glyphs[code] = dict(rows=rows, left=(x0 + dx) if rows else 0,
                            top=-(y0 + dy) if rows else 0, adv=adv64)
    if spec.get('tabular_digits', True):
        digs = [c for c in range(0x30, 0x3A) if c in glyphs]
        if digs:
            wide = max(glyphs[c]['adv'] for c in digs)
            for c in digs:
                extra = wide - glyphs[c]['adv']
                glyphs[c]['left'] += (extra // 2) // 64
                glyphs[c]['adv'] = wide

    icon = spec.get('icons', {})
    cell = int(icon.get('cell', px))
    icon_top = int(icon.get('top', px - 2))
    icon_adv = int(icon.get('advance_64', cell * 64))
    for key, fn in sorted(icon.get('glyphs', {}).items(), key=lambda kv: int(kv[0], 0)):
        code = int(key, 0)
        if code in glyphs:
            raise PGFError('icon code point 0x%X collides with the TTF code range' % code)
        img = Image.open(path(fn)).convert('RGBA')
        if img.size != (cell, cell):
            img = img.resize((cell, cell), Image.LANCZOS)
        a = img.getchannel('A')
        rows = [[quantise(a.getpixel((x, y)), levels) for x in range(cell)] for y in range(cell)]
        rows, dx, dy = crop_rows(rows)
        glyphs[code] = dict(rows=rows, left=dx, top=icon_top - dy, adv=icon_adv)

    for key, c in sorted(spec.get('copies', {}).items()):        # a glyph drawn like another: wider advance, optionally moved right
        src = glyphs[int(str(c['of']), 0)]
        glyphs[int(key, 0)] = dict(src, adv=src['adv'] + int(c.get('extra_advance_64', 0)), left=src['left'] + int(c.get('shift', 0)))

    for key, c in sorted(spec.get('blanks', {}).items()):        # an empty glyph as wide as another (a space the width of a digit)
        glyphs[int(key, 0)] = dict(rows=[], left=0, top=0, adv=glyphs[int(str(c['advance_of']), 0)]['adv'])

    codes = sorted(glyphs)
    pgf = PGF()
    tables = {'dimension': [], 'xAdjust': [], 'yAdjust': [], 'advance': []}
    lookup = {k: {} for k in tables}

    def index(name, pair):
        t = lookup[name]
        if pair not in t:
            if len(tables[name]) >= 255:
                return None
            t[pair] = len(tables[name])
            tables[name].append(pair)
        return t[pair]

    expected = {}
    vtop = 64 * max(g['top'] for g in glyphs.values())   # top of the tallest bitmap
    for gi, code in enumerate(codes):
        gd = glyphs[code]
        rows = gd['rows']
        h_ = len(rows)
        w_ = len(rows[0]) if rows else 0
        if w_ > 127 or h_ > 127:
            raise PGFError('glyph U+%04X is larger than 127 pixels' % code)
        g = Glyph()
        g.offset = 0
        g.w, g.h, g.left, g.top = w_, h_, gd['left'], gd['top']
        g.shadowFlags = g.shadowID = 0
        # metrics, all derived from the bitmap box (see docs/PGF_FORMAT.md)
        m = {'dimension': (w_ * 64, h_ * 64),
             'xAdjust': (g.left * 64, -(w_ * 32)),
             'yAdjust': (g.top * 64, vtop - g.top * 64),
             'advance': (gd['adv'], int(spec.get('advance_v_64', px * 64)))}
        g.flags = 0
        g.metrics = {}
        for name, bit in METRICS:
            i = index(name, m[name])
            if i is None:
                g.metrics[name] = ('val', m[name][0] & 0xFFFFFFFF, m[name][1] & 0xFFFFFFFF)
            else:
                g.flags |= bit
                g.metrics[name] = ('idx', i)
        th = rle_encode(rows_to_stream(rows, w_, h_, False))
        tv = rle_encode(rows_to_stream(rows, w_, h_, True))
        if rle_cost(tv) < rle_cost(th):
            g.flags |= FLAG_V_ROWS
            g.tokens = tv
        else:
            g.flags |= FLAG_H_ROWS
            g.tokens = th
        g.trailer = None
        pgf.records.append(g)
        pgf.glyphRecord.append(gi)
        expected[code] = (w_, h_, g.left, g.top, [list(r) for r in rows], m)
    pgf.dimTable, pgf.xAdjustTable = tables['dimension'], tables['xAdjust']
    pgf.yAdjustTable, pgf.advanceTable = tables['yAdjust'], tables['advance']

    nglyph = len(codes)
    cmb = max(1, nglyph.bit_length())
    if (1 << cmb) - 1 < nglyph:        # all-ones must stay free as "no glyph"
        cmb += 1
    missing = (1 << cmb) - 1
    gi_of = {c: i for i, c in enumerate(codes)}
    pgf.charMap = [gi_of.get(c, missing) for c in range(codes[0], codes[-1] + 1)]

    # lay the records out once to learn the pointer width and the tail padding
    blobs = [serialise_glyph(g) for g in pgf.records]
    offs = []
    pos = 0
    for b in blobs:
        offs.append(pos)
        pos += len(b)
    cpb = max(1, (offs[-1] // GLYPH_ALIGN).bit_length())
    if spec.get('ppsspp_tail_guard', True):
        need = offs[-1] + PPSSPP_GLYPH_GUARD - pos
        if need > 0:
            pgf.fontDataSuffix = bytes((need + 3) & ~3)

    asc = spec.get('ascender_64')
    desc = spec.get('descender_64')
    if asc is None or desc is None:
        a, d_ = font.getmetrics()
        asc = a * 64 if asc is None else asc
        desc = -d_ * 64 if desc is None else desc
    name = spec.get('font_name', '%s %s' % font.getname()).encode('latin-1')
    ftype = spec.get('font_type', 'Regular').encode('latin-1')
    if len(name) > 63 or len(ftype) > 63:
        raise PGFError('font name/type longer than 63 bytes')
    psize = int(spec.get('point_size_64', round(px * 72 * 64 / 128.0)))
    hd = {n: (0 if f[-1] != 's' else bytes(struct.calcsize(f))) for n, f in HEADER_FIELDS}
    hd.update(headerOffset=0, headerSize=HEADER_STRUCT.size, magic=b'PGF0', revision=2, version=6,
              charMapBpe=cmb, charPointerBpe=cpb, bpp=4, hSize=psize, vSize=psize,
              hResolution=128 * 64, vResolution=128 * 64, fontName=name, fontType=ftype,
              firstGlyph=codes[0], lastGlyph=codes[-1], maxAscender=int(asc),
              maxDescender=int(desc), shadowMapBpe=16, shadowScaleX=32, shadowScaleY=32,
              unk_020=REF_UNK_020, unk_0BA=REF_UNK_0BA, unk_100=REF_UNK_100,
              unk_174=REF_UNK_174)
    pgf.header = hd
    hd.update(pgf.derived_maxima())
    return pgf, expected


def verify_built(data, expected, levels=16):
    """Re-parse the produced bytes and compare every glyph with what was encoded."""
    pgf = PGF.parse(data)
    if pgf.serialise() != data:
        raise PGFError('built font does not round-trip through the parser')
    bad = []
    for code, (w, h, left, top, rows, m) in expected.items():
        gi = pgf.glyph_index(code)
        if gi is None:
            bad.append('U+%04X not mapped' % code)
            continue
        g = pgf.glyph(gi)
        if (g.w, g.h, g.left, g.top) != (w, h, left, top) or g.rows() != rows:
            bad.append('U+%04X bitmap differs' % code)
        for name, _ in METRICS:
            if pgf.metric(g, name) != m[name]:
                bad.append('U+%04X %s differs' % (code, name))
    first, last = pgf.header['firstGlyph'], pgf.header['lastGlyph']
    for code in range(first, last + 1):
        if code not in expected and pgf.glyph_index(code) is not None:
            bad.append('U+%04X mapped but not requested' % code)
    if bad:
        raise PGFError('self-check failed: ' + '; '.join(bad[:10]))
    return pgf


def size_breakdown(pgf, total):
    h = pgf.header
    parts = [('header', HEADER_STRUCT.size),
             ('metric tables', 8 * (len(pgf.dimTable) + len(pgf.xAdjustTable) +
                                    len(pgf.yAdjustTable) + len(pgf.advanceTable))),
             ('char map', table_bytes(h['charMapLength'], h['charMapBpe'])),
             ('char pointers', table_bytes(h['charPointerLength'], h['charPointerBpe'])),
             ('glyph record headers', sum(
                 (96 + sum(0 if g.flags & b else 56 for _, b in METRICS)) // 8 for g in pgf.records)),
             ('glyph bitmaps (RLE)', sum((rle_cost(g.tokens) + 1) // 2 for g in pgf.records)),
             ('tail guard padding', len(pgf.fontDataSuffix))]
    used = sum(s for _, s in parts)
    parts.insert(-1, ('record alignment padding', total - used))
    return parts


def cmd_build(spec_path, out_path):
    with open(spec_path, encoding='utf-8') as f:
        spec = json.load(f)
    base = os.path.dirname(os.path.abspath(spec_path))
    pgf, expected = build_font(spec, base)
    data = pgf.serialise()
    check = verify_built(data, expected)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or '.', exist_ok=True)
    with open(out_path, 'wb') as f:
        f.write(data)
    print('built %s: %d bytes, %d glyphs, codes 0x%X-0x%X' % (
        out_path, len(data), len(check.glyphRecord), check.header['firstGlyph'],
        check.header['lastGlyph']))
    print('self-check: parsed back, re-serialised identically, all %d glyph bitmaps and '
          'metrics decode to the encoded values' % len(expected))
    for name, sz in size_breakdown(check, len(data)):
        print('  %-26s %6d bytes' % (name, sz))
    limit = spec.get('max_bytes')
    if limit is not None:
        if len(data) > limit:
            print('ERROR: %d bytes exceeds max_bytes %d' % (len(data), limit))
            return 1
        print('  within max_bytes %d (%d bytes spare)' % (limit, limit - len(data)))
    return 0


def main(argv):
    cmds = {'info': (cmd_info, 1), 'roundtrip': (cmd_roundtrip, 2),
            'dump': (cmd_dump, 2), 'build': (cmd_build, 2)}
    if len(argv) < 2 or argv[1] not in cmds or len(argv) - 2 != cmds[argv[1]][1]:
        sys.stderr.write(__doc__)
        return 2
    try:
        return cmds[argv[1]][0](*argv[2:])
    except PGFError as e:
        sys.stderr.write('error: %s\n' % e)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
