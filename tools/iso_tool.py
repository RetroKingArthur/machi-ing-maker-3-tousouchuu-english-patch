#!/usr/bin/env python3
"""Make a patched copy of the game's disc image.

  iso_tool.py build ORIGINAL.iso OUT.iso  [PATH=FILE ...] [--drop PATH ...]

Each PATH (for example PSP_GAME/USRDIR/archive1.arc) is replaced by FILE; each --drop PATH (a
file or a folder, for example PSP_GAME/SYSDIR/UPDATE, the firmware update a game disc carries)
is left out. The image is written afresh with every file directly after the one before it, so
the padding a disc has between its files (more than half of this one) is gone, as when an
image is saved again with UMDGen: the first 18 sectors are kept, then the path tables, the
folders and the files, in the order they had. Folder entries keep everything but position and
size. Nothing depends on where a file is: the game finds its files by name (it asks the
system for a file's sector at run time, FUN_0880a108).
"""
import os, struct, sys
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

def records(f, lba, size):
    """-> the entries of a folder: (record bytes, name, lba, size, is a folder); '.' and '..' are named b'\0' and b'\1'"""
    f.seek(lba * SEC); d = f.read(size); p = 0; out = []
    while p < len(d):
        n = d[p]
        if n == 0: p = (p // SEC + 1) * SEC; continue
        name = d[p + 33:p + 33 + d[p + 32]]
        out.append((bytearray(d[p:p + n]), name if name in (b'\0', b'\1') else name.decode('ascii').split(';')[0],
                    struct.unpack_from('<I', d, p + 2)[0], struct.unpack_from('<I', d, p + 10)[0], bool(d[p + 25] & 2)))
        p += n
    return out

def compact(src, out, replace, drop=()):
    """Write src to out with the files in `replace` ({path: bytes}) changed, the paths in `drop`
    left out and no space between files. -> lines saying what was done."""
    drop = {x.strip('/').upper() for x in drop}; replace = {k.upper(): v for k, v in replace.items()}; said = []
    with open(src, 'rb') as f:
        f.seek(16 * SEC); pvd = bytearray(f.read(SEC))
        assert pvd[1:6] == b'CD001' and pvd[0] == 1, 'not an ISO9660 image'
        f.seek(17 * SEC); assert f.read(6) == b'\xffCD001', 'more than one volume descriptor'
        tables = [struct.unpack_from('<I', pvd, 140)[0], struct.unpack_from('<I', pvd, 144)[0], struct.unpack_from('>I', pvd, 148)[0], struct.unpack_from('>I', pvd, 152)[0]]
        assert tables == [18, 19, 20, 21], 'path tables are not where this tool expects them'
        # the folders, breadth first (the order of the path table): [path, name, parent number, entries]
        root = pvd[156:190]; dirs = [['', b'\0', 1, records(f, struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0])]]
        files = []                                          # (old lba, path, size, record) - the record is patched later
        for d in dirs:
            keep = []
            for rec, name, lba, size, folder in d[3]:
                path = name if isinstance(name, bytes) else d[0] + name
                if not isinstance(name, bytes) and path.upper() in drop:
                    said.append('%-34s left out' % path); drop.discard(path.upper()); continue
                keep.append((rec, name, lba, size, folder))
                if isinstance(name, bytes): continue
                if folder: dirs.append([path + '/', name.encode(), dirs.index(d) + 1, records(f, lba, size)])
                else: files.append((lba, path, size, rec))
            d[3] = keep
        for d in dirs: assert sum(len(e[0]) for e in d[3]) <= SEC, 'a folder larger than one sector'
        if drop: sys.exit('ERROR: not in the image: ' + ', '.join(sorted(drop)))
        missing = set(replace) - {p.upper() for _, p, _, _ in files}
        if missing: sys.exit('ERROR: not in the image: ' + ', '.join(sorted(missing)))
        first_dir = 22; where = {d[0]: first_dir + i for i, d in enumerate(dirs)}       # folder path -> its sector
        table = {'<': bytearray(), '>': bytearray()}
        for path, name, parent, _ in dirs:
            for e in '<>': table[e] += bytes([len(name), 0]) + struct.pack(e + 'IH', where[path], parent) + name + bytes(len(name) % 2)
        assert len(table['<']) <= SEC
        with open(out, 'wb') as o:
            f.seek(0); o.write(f.read(18 * SEC))            # system area, volume descriptor (rewritten at the end), terminator
            for e in '<<>>': o.write(bytes(table[e]) + bytes(SEC - len(table[e])))
            o.seek((first_dir + len(dirs)) * SEC)
            for lba, path, size, rec in sorted(files, key=lambda x: x[0]):          # the files, in the order they had
                new = o.tell() // SEC
                if path.upper() in replace:
                    data = replace[path.upper()]; o.write(data); said.append('%-34s %10d -> %10d bytes' % (path, size, len(data)))
                else:
                    f.seek(lba * SEC); left = size
                    while left: chunk = f.read(min(left, 1 << 20)); assert chunk; o.write(chunk); left -= len(chunk)
                    data = None
                struct.pack_into('<I', rec, 2, new); struct.pack_into('>I', rec, 6, new)
                if data is not None: struct.pack_into('<I', rec, 10, len(data)); struct.pack_into('>I', rec, 14, len(data))
                o.write(bytes(-o.tell() % SEC))
            total = o.tell() // SEC
            for path, name, parent, entries in dirs:        # the folders, now that every position is known
                sector = bytearray()
                for rec, ename, lba, size, folder in entries:
                    if folder or isinstance(ename, bytes):
                        to = where[path] if ename == b'\0' else where[dirs[parent - 1][0]] if ename == b'\1' else where[path + ename + '/']
                        struct.pack_into('<I', rec, 2, to); struct.pack_into('>I', rec, 6, to)
                        struct.pack_into('<I', rec, 10, SEC); struct.pack_into('>I', rec, 14, SEC)
                    sector += rec
                o.seek(where[path] * SEC); o.write(bytes(sector) + bytes(SEC - len(sector)))
            pvd[80:88] = both(total); pvd[132:140] = both(len(table['<']))
            struct.pack_into('<I', pvd, 158, first_dir); struct.pack_into('>I', pvd, 162, first_dir)
            struct.pack_into('<I', pvd, 166, SEC); struct.pack_into('>I', pvd, 170, SEC)
            o.seek(16 * SEC); o.write(pvd)
    before = os.path.getsize(src) // SEC
    return said + ['wrote %s (%d sectors; the original has %d)' % (out, total, before)]

if __name__ == '__main__':
    args = sys.argv[1:]; drop = []
    while '--drop' in args: i = args.index('--drop'); drop.append(args[i + 1]); del args[i:i + 2]
    if len(args) < 3 or args[0] != 'build': sys.exit(__doc__)
    replace = {}
    for arg in args[3:]:
        path, name = arg.split('=', 1); replace[path] = open(name, 'rb').read()
    print('\n'.join(compact(args[1], args[2], replace, drop)))
