"""English versions of the four save-data icons (the pictures the PSP's save, load and delete
screens show; 144x80 PNG files inside archive1.arc, slot 26 header positions 0x58-0x70).

  python3 tools/make_save_icons.py          draw data/icon/save0.png .. save3.png
  python3 tools/make_save_icons.py apply build/archive1.arc     put them into the archive

0 and 1 (identical): sky with the title logo. 2: the same on a "SYSTEM" background. 3: a grey
copy of 0. For each, the rows the Japanese logo covers are rebuilt from the clean rows above and
below it (sky: continued as in a mirror, so it keeps its texture; the "SYSTEM" background: a plain colour), and the English title logo
(data/textures/s046.03.png, as on the title screen) goes on top. 3 is made grey afterwards.

A file must fit the room its original has in the archive (0x3000, 0x3000, 0x2800, 0x2800 bytes);
its length is written to the header. A 24-bit PNG of these pictures is larger than that, so they
are stored with a palette of up to 256 colours (the originals are 24-bit)."""
import io, os, struct, sys

ARC = 'extracted/PSP_GAME/USRDIR/archive1.arc'
SLOT26, FIRST = 0x1E80000, 0x58
ROOM = [0x3000, 0x3000, 0x2800, 0x2800]
TOP, BOTTOM = 12, 63                     # last clean row above the old logo, first clean row below
LOGO_BOX = (3, 10, 141, 68)              # where the English logo goes

def entries(b): return [struct.unpack_from('<2I', b, SLOT26 + FIRST + 8 * i) for i in range(4)]

def logo():
    from PIL import Image
    art = Image.open('data/textures/s046.03.png').convert('RGBA')
    art = art.crop(art.split()[3].point(lambda v: 255 if v > 40 else 0).getbbox())       # without the faint glow
    k = min((LOGO_BOX[2] - LOGO_BOX[0]) / art.width, (LOGO_BOX[3] - LOGO_BOX[1]) / art.height)
    return art.convert('RGBa').resize((round(art.width * k), round(art.height * k)), Image.LANCZOS).convert('RGBA')

def english(src, plain=False):
    from PIL import Image
    src = src.convert('RGB'); im = src.copy(); n = BOTTOM - TOP - 1
    row = lambda y: src.crop((0, y, src.width, y + 1))
    above = [row(y) for y in range(TOP, -1, -1)]; below = [row(y) for y in range(BOTTOM, src.height)]
    def mirrored(rows, i):                    # row i of the picture continued as in a mirror, back and forth
        p = len(rows); i %= 2 * p - 2; return rows[i] if i < p else rows[2 * p - 2 - i]
    common = lambda r: max(r.getcolors(), key=lambda c: c[0])[1]        # a row's most frequent colour
    for k in range(n):
        if plain:                             # lettered background: plain colour, from the top row's to the bottom row's
            a, c = common(above[0]), common(below[0]); t = (k + 1) / (n + 1)
            im.paste(tuple(round(a[i] + (c[i] - a[i]) * t) for i in range(3)), (0, TOP + 1 + k, src.width, TOP + 2 + k))
        else:                                 # from the top: the rows above, mirrored; towards the bottom: the rows below
            t = min(1, max(0, (k - n * 0.3) / (n * 0.4)))
            im.paste(Image.blend(mirrored(above, k), mirrored(below, n - 1 - k), t), (0, TOP + 1 + k))
    art = logo(); im = im.convert('RGBA')
    im.alpha_composite(art, ((LOGO_BOX[0] + LOGO_BOX[2] - art.width) // 2, (LOGO_BOX[1] + LOGO_BOX[3] - art.height) // 2))
    return im.convert('RGB')

def png(im, room):
    from PIL import Image
    for colours in (None, 256, 192, 128, 96, 64):
        q = im if colours is None else im.quantize(colours, method=Image.MEDIANCUT, dither=Image.NONE)
        f = io.BytesIO(); q.save(f, 'PNG', optimize=True)
        if f.tell() <= room: return f.getvalue(), colours
    sys.exit('ERROR: a save icon does not fit in %d bytes' % room)

if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'apply':
        b = bytearray(open(sys.argv[2], 'rb').read()); orig = open(ARC, 'rb').read()
        for i, (off, size) in enumerate(entries(orig)):
            d = open('data/icon/save%d.png' % i, 'rb').read()
            if len(d) > ROOM[i]: sys.exit('ERROR: data/icon/save%d.png is %d bytes, room for %d; nothing written' % (i, len(d), ROOM[i]))
            if any(orig[off + size:off + ROOM[i]]): sys.exit('ERROR: the room after save icon %d is not empty; nothing written' % i)
            b[off:off + ROOM[i]] = d + bytes(ROOM[i] - len(d)); struct.pack_into('<I', b, SLOT26 + FIRST + 8 * i + 4, len(d))
        open(sys.argv[2], 'wb').write(b); print('save icons: 4 pictures replaced')
    else:
        from PIL import Image
        b = open(ARC, 'rb').read()
        for i, (off, size) in enumerate(entries(b)):
            im = english(Image.open(io.BytesIO(b[off:off + size])) if i != 3 else Image.open(io.BytesIO(b[entries(b)[0][0]:][:entries(b)[0][1]])), plain=(i == 2))
            if i == 3: im = im.convert('L').convert('RGB')
            d, colours = png(im, ROOM[i]); open('data/icon/save%d.png' % i, 'wb').write(d)
            print('data/icon/save%d.png  %d bytes (room %d)%s' % (i, len(d), ROOM[i], '' if colours is None else ', %d colours' % colours))
