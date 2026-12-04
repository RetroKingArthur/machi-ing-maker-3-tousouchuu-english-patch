#!/usr/bin/env python3
"""Make a patched copy of the game's disc image.

  iso_tool.py build ORIGINAL.iso OUT.iso  PATH=FILE [PATH=FILE ...]

Each PATH (for example PSP_GAME/USRDIR/archive1.arc) is replaced by FILE. A file that still
fits in the sectors it had is written in place; a larger one is appended to the end of the
image and its directory entry is pointed there. Only the entry's position and size and the
volume's sector count change; nothing else on the disc moves.
"""
import struct, sys, shutil
SEC = 2048

def find(f, path):
    """-> (offset of the directory record in the image, lba, size)"""
    f.seek(16 * SEC); pvd = f.read(SEC)
    assert pvd[1:6] == b'CD001' and pvd[0] == 1, 'not an ISO9660 image'
    lba, size = struct.unpack_from('<I', pvd, 156 + 2)[0], struct.unpack_from('<I', pvd, 156 + 10)[0]
    rec_at = None
    for part in path.split('/'):
        f.seek(lba * SEC); d = f.read(size); p = 0; hit = None
        while p < len(d):
            n = d[p]
            if n == 0: p = (p // SEC + 1) * SEC; continue
            name = d[p + 33:p + 33 + d[p + 32]].decode('ascii', 'replace').split(';')[0]
            if name.upper() == part.upper(): hit = p; break
            p += n
        if hit is None: sys.exit('ERROR: %s not found in the image' % path)
        rec_at = lba * SEC + hit
        lba, size = struct.unpack_from('<I', d, hit + 2)[0], struct.unpack_from('<I', d, hit + 10)[0]
    return rec_at, lba, size

def both(v): return struct.pack('<I', v) + struct.pack('>I', v)

if __name__ == '__main__':
    if len(sys.argv) < 5 or sys.argv[1] != 'build': sys.exit(__doc__)
    src, out = sys.argv[2], sys.argv[3]
    shutil.copyfile(src, out)
    with open(out, 'r+b') as f:
        for arg in sys.argv[4:]:
            path, name = arg.split('=', 1); data = open(name, 'rb').read()
            rec, lba, size = find(f, path)
            if len(data) <= -(-size // SEC) * SEC:
                where = 'in place'
            else:
                f.seek(0, 2); end = f.tell(); assert end % SEC == 0
                lba = end // SEC; where = 'appended at sector %d' % lba
            f.seek(lba * SEC); f.write(data + bytes(-len(data) % SEC))
            f.seek(rec + 2); f.write(both(lba) + both(len(data)))
            print('%-34s %10d -> %10d bytes, %s' % (path, size, len(data), where))
        f.seek(0, 2); f.seek(16 * SEC + 80); total = f.seek(0, 2) // SEC
        f.seek(16 * SEC + 80); f.write(both(total))
    print('wrote', out, '(%d sectors)' % total)
