"""Enumerate textures in archive1.arc (game's own indexed-texture format)."""
import struct, sys
SIG = bytes.fromhex('40002c00')

def containers(a):
    hl = struct.unpack_from('<I', a)[0]
    for i in range((hl - 4) // 8):
        o, s = struct.unpack_from('<II', a, 4 + i * 8)
        if s: yield 's%03d' % i, o, s
    for k in range(65):                      # slot 26 sub-entries (absolute offsets)
        o, s = struct.unpack_from('<II', a, 0x1e80000 + 8 + 8 * k)
        if s: yield 's026.%02d' % k, o, s

def textures(a):
    """Yield (name, offset, size) of every texture blob."""
    for name, o, s in containers(a):
        if a[o:o + 8] != b'\0' * 8 or s < 0x40: continue
        first = struct.unpack_from('<I', a, o + 8)[0]
        if not (0x10 <= first < s) or first % 8: continue
        n = (first - 8) // 8; j = 0
        for k in range(n):
            eo, es = struct.unpack_from('<II', a, o + 8 + 8 * k)
            if not es or eo + es > s: continue
            if a[o + eo + 12:o + eo + 16] == SIG:
                yield '%s.%02d' % (name, j), o + eo, es; j += 1

def info(a, t, size):
    cnt = struct.unpack_from('<H', a, t + 8)[0]
    pix_off, chunk_off, chunk_size = struct.unpack_from('<III', a, t + 0x2c)
    ncol = struct.unpack_from('<H', a, t + 0x72)[0]
    return dict(count=cnt, pix_off=pix_off, ncol=ncol, hdr=a[t + 0x50:t + 0x90].hex(' '), tail=size - pix_off)

if __name__ == '__main__':
    a = open(sys.argv[1], 'rb').read()
    import collections
    c = collections.Counter(); rows = []
    for name, t, size in textures(a):
        i = info(a, t, size); rows.append((name, t, size, i))
        c[(i['count'], i['ncol'], hex(i['tail']))] += 1
    print(len(rows), 'textures')
    for k, v in c.most_common(30): print('  count=%d ncol=%d pixel+trailer=%s : %d' % (k + (v,)))
    for name, t, size, i in rows:
        if i['tail'] >= 0x20000: print(name, hex(t), hex(size), i['ncol'], hex(i['tail']), i['hdr'][84:119])
