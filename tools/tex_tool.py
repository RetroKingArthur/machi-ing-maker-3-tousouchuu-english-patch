"""Texture export for Machi-ing Maker 3 (indexed textures, 16-bit palette, PSP-swizzled).
  list    archive1.arc
  export  archive1.arc NAME out.png
  import  archive1.arc NAME in.png      (rewrites the texture inside the archive, in place)

The PNG must keep the texture's width and height. Colours are reduced to the texture's
palette size and colour depth automatically. Needs Pillow for import.
"""
import os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tex_scan import textures

def png(path, w, h, rgba):
    raw = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    def ch(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                           + ch(b'IDAT', zlib.compress(raw, 6)) + ch(b'IEND', b''))

def unswizzle(data, w_bytes, h):
    out = bytearray(w_bytes * h); src = 0
    for by in range(0, h, 8):
        for bx in range(0, w_bytes, 16):
            for y in range(8):
                if by + y < h and src + 16 <= len(data) + 16:
                    out[(by + y) * w_bytes + bx:(by + y) * w_bytes + bx + 16] = data[src:src + 16]
                src += 16
    return bytes(out)

def header(a, t):
    """t+0x2c -> pixel block header, t+0x30 -> palette block header.
    In a block header: +0x10 format, +0x12/+0x14 two sizes, +0x2c offset of the data (from t)."""
    px, pl = struct.unpack_from('<II', a, t + 0x2c)
    fmt, w, h = struct.unpack_from('<HHH', a, t + px + 0x10)
    pal_fmt, ncol = struct.unpack_from('<HH', a, t + pl + 0x10)
    if fmt not in (4, 5) or pal_fmt not in (0, 1, 2, 3): raise ValueError('unsupported: pixel fmt %d, palette fmt %d' % (fmt, pal_fmt))
    return dict(fmt=fmt, w=w, h=h, pix_off=struct.unpack_from('<I', a, t + px + 0x2c)[0], bpp=4 if fmt == 4 else 8,
                pal_fmt=pal_fmt, ncol=ncol, pal_off=struct.unpack_from('<I', a, t + pl + 0x2c)[0])

def palette(a, t, i):
    out = []; o = t + i['pal_off']
    for k in range(i['ncol']):
        if i['pal_fmt'] == 3: out.append(bytes(a[o + 4 * k:o + 4 * k + 4])); continue
        c = struct.unpack_from('<H', a, o + 2 * k)[0]
        if i['pal_fmt'] == 1: r, g, b, al = (c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31, 255 if c & 0x8000 else 0
        elif i['pal_fmt'] == 2: r, g, b, al = (c & 15) * 17, (c >> 4 & 15) * 17, (c >> 8 & 15) * 17, (c >> 12) * 17
        else: r, g, b, al = (c & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c >> 11) * 255 // 31, 255
        out.append(bytes((r, g, b, al)))
    return out

def decode(a, t, size, width=None, raw=False):
    i = header(a, t); pal = palette(a, t, i)
    w, h, bpp = i['w'], i['h'], i['bpp']; wb = w * bpp // 8
    stride = max(wb, 16)                              # rows narrower than 16 bytes are stored 16 bytes wide
    data = a[t + i['pix_off']:t + i['pix_off'] + stride * h]
    if not raw: data = unswizzle(data, stride, h)
    if stride != wb: data = b''.join(data[y * stride:y * stride + wb] for y in range(h))
    out = bytearray()
    for k in range(w * h):
        idx = data[k] if bpp == 8 else (data[k >> 1] >> (4 * (k & 1))) & 15
        out += pal[idx] if idx < len(pal) else b'\xff\x00\xff\xff'
    return w, h, bytes(out), i

def swizzle(data, w_bytes, h):
    out = bytearray(len(data)); dst = 0
    for by in range(0, h, 8):
        for bx in range(0, w_bytes, 16):
            for y in range(8):
                out[dst:dst + 16] = data[(by + y) * w_bytes + bx:(by + y) * w_bytes + bx + 16]; dst += 16
    return bytes(out)

def to_native(px, fmt):
    r, g, b, al = px
    q5 = lambda v: (v * 31 + 127) // 255          # round to nearest: export then import is exact
    q4 = lambda v: (v * 15 + 127) // 255
    if fmt == 1: return q5(r) | q5(g) << 5 | q5(b) << 10 | (0x8000 if al >= 128 else 0)
    if fmt == 2: return q4(r) | q4(g) << 4 | q4(b) << 8 | q4(al) << 12
    if fmt == 0: return q5(r) | ((g * 63 + 127) // 255) << 5 | q5(b) << 11
    return r | g << 8 | b << 16 | al << 24

def from_native(c, fmt):
    """Inverse of to_native: the 8-bit colour a stored value is displayed as."""
    e5 = lambda v: (v * 255 + 15) // 31
    if fmt == 1: return e5(c & 31), e5(c >> 5 & 31), e5(c >> 10 & 31), 255 if c & 0x8000 else 0
    if fmt == 2: return (c & 15) * 17, (c >> 4 & 15) * 17, (c >> 8 & 15) * 17, (c >> 12) * 17
    if fmt == 0: return e5(c & 31), ((c >> 5 & 63) * 255 + 31) // 63, e5(c >> 11 & 31), 255
    return c & 255, c >> 8 & 255, c >> 16 & 255, c >> 24 & 255

def import_png(arc_path, name, png_path):
    from PIL import Image
    a = bytearray(open(arc_path, 'rb').read())
    t, size = {n: (t, s) for n, t, s in textures(a)}[name]
    i = header(a, t); w, h, ncol, pf = i['w'], i['h'], i['ncol'], i['pal_fmt']
    im = Image.open(png_path).convert('RGBA')
    if im.size != (w, h): raise SystemExit('PNG is %dx%d, texture is %dx%d' % (im.size + (w, h)))
    px = list(im.getdata())
    # Some textures never use pure black at any opacity (the title logo, s046.03: its darkest
    # colour is 0xF111). On the title screen the game shows pure black from that texture as
    # see-through, so a texture whose current palette has no visible pure black must not gain
    # any: black is lifted to the darkest non-black colour, as the original artwork does.
    RGB1 = {1: 0x0421, 2: 0x0111, 3: 0x010101}.get(pf, 0); RGBMASK = {1: 0x7FFF, 2: 0x0FFF, 3: 0xFFFFFF}.get(pf, 0)
    old_pal = struct.unpack_from('<%d%s' % (ncol, 'I' if pf == 3 else 'H'), a, t + i['pal_off'])
    visible = lambda c: (c & 0x8000) if pf == 1 else (c >> 12 if pf == 2 else c >> 24)
    lift = pf in (1, 2, 3) and not any(visible(c) and c & RGBMASK == 0 for c in old_pal)   # no black at any opacity
    def clear(c):
        if (pf == 2 and c >> 12 == 0) or (pf == 1 and not c & 0x8000): return 0   # fully transparent: always plain black
        if lift and c & RGBMASK == 0: return c | RGB1                               # visible pure black: lifted (any opacity)
        return c
    native = [clear(to_native(p, pf)) for p in px]
    if len(set(native)) > ncol:                       # too many colours: reduce what the texture can actually store
        snapped = Image.new('RGBA', im.size); snapped.putdata([from_native(c, pf) for c in native])
        q = snapped.quantize(ncol, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        qp = q.getpalette('RGBA'); idx = list(q.getdata())
        native = [clear(to_native(tuple(qp[k * 4:k * 4 + 4]), pf)) for k in idx]
        if len(set(native)) > ncol: raise SystemExit('could not reduce to %d colours' % ncol)
    pal = sorted(set(native)); pos = {c: k for k, c in enumerate(pal)}
    pal += [0] * (ncol - len(pal))
    idx = bytes(pos[c] for c in native)
    if i['bpp'] == 4: idx = bytes(idx[k] | idx[k + 1] << 4 for k in range(0, len(idx), 2))
    wb = w * i['bpp'] // 8; stride = max(wb, 16)
    if stride != wb: idx = b''.join(idx[y * wb:(y + 1) * wb] + bytes(stride - wb) for y in range(h))
    a[t + i['pix_off']:t + i['pix_off'] + stride * h] = swizzle(idx, stride, h)
    if pf == 3: struct.pack_into('<%dI' % ncol, a, t + i['pal_off'], *pal)
    else: struct.pack_into('<%dH' % ncol, a, t + i['pal_off'], *pal)
    open(arc_path, 'wb').write(a)
    print('imported %s into %s (%dx%d, %d colours used of %d%s)' % (png_path, name, w, h, len(set(native)), ncol, '; pure black lifted' if lift else ''))

if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    if sys.argv[1] == 'import':
        import_png(sys.argv[2], sys.argv[3], sys.argv[4]); sys.exit()
    a = open(sys.argv[2], 'rb').read()
    T = {n: (t, s) for n, t, s in textures(a)}
    if sys.argv[1] == 'list':
        for n, (t, s) in T.items():
            try: i = header(a, t); print(n, hex(t), '%dx%d' % (i['w'], i['h']), '%d colours' % i['ncol'])
            except Exception as x: print(n, hex(t), 'unreadable:', x)
    else:
        t, s = T[sys.argv[3]]
        W, H, rgba, i = decode(a, t, s); png(sys.argv[4], W, H, rgba); print(sys.argv[3], W, 'x', H, i)
