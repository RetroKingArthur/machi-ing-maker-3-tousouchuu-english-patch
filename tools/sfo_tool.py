"""Edit text fields of PARAM.SFO (the game's information file).
  show  PARAM.SFO
  set   PARAM.SFO OUT.SFO KEY VALUE        e.g. set ... TITLE "City Maker 3 × On the Run"
The value is written in place; it must fit the field's reserved size (128 bytes for TITLE)."""
import struct, sys

def entries(d):
    magic, ver, kt, dt, n = struct.unpack_from('<4sIIII', d)
    assert magic == b'\0PSF'
    for i in range(n):
        ko, fmt, ln, mx, do = struct.unpack_from('<HHIII', d, 20 + i * 16)
        yield i, d[kt + ko:d.index(b'\0', kt + ko)].decode(), fmt, ln, mx, dt + do

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'show':
        d = open(a[1], 'rb').read()
        for i, k, fmt, ln, mx, pos in entries(d):
            v = struct.unpack_from('<I', d, pos)[0] if fmt == 0x0404 else d[pos:pos + ln].rstrip(b'\0').decode('utf-8', 'replace')
            print('%-16s %r' % (k, v))
    elif len(a) == 5 and a[0] == 'set':
        d = bytearray(open(a[1], 'rb').read()); raw = a[4].encode('utf-8') + b'\0'
        for i, k, fmt, ln, mx, pos in entries(d):
            if k == a[3]:
                if fmt != 0x0204: sys.exit('%s is not a text field' % k)
                if len(raw) > mx: sys.exit('%s: %d bytes, field holds %d' % (k, len(raw), mx))
                d[pos:pos + mx] = raw + b'\0' * (mx - len(raw))
                struct.pack_into('<I', d, 20 + i * 16 + 4, len(raw))
                open(a[2], 'wb').write(d); print('%s = %r -> %s' % (k, a[4], a[2])); break
        else: sys.exit('no field named %s' % a[3])
    else: sys.exit(__doc__)
