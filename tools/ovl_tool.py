"""Labels stored inside the code overlays (archive slots 133-142, "MWo3" modules).

  list   archive1.arc                 show every label, copies and space
  apply  archive1.arc overlay.json [BOOT.BIN]   write translations in place ({"japanese": "english"});
                                      with BOOT.BIN, also the copy of the labels inside the executable

The labels are UTF-16LE strings in zero-padded cells (16 bytes, so 7 characters). The same
set is repeated several times per overlay; every copy is replaced. Nothing moves."""
import json, re, struct, sys, collections

JP = re.compile(r'[぀-ヿ一-鿿]')
def ok(c): return 0x20 <= c < 0x7f or 0x3000 <= c <= 0x30ff or 0x4e00 <= c <= 0x9fff or 0xff00 <= c <= 0xffef

def scan(b, start, end, base=0):
    """Yield (offset, text, capacity in characters) for the labels in b[start:end]."""
    p = start
    while p + 3 < end:
        c = b[p] | b[p + 1] << 8
        if p % 4 == 0 and b[p - 2:p] == b'\0\0' and c >= 0x3000 and ok(c):
            q = p
            while q + 1 < end and ok(b[q] | b[q + 1] << 8): q += 2
            if q + 1 < end and b[q] == 0 and b[q + 1] == 0 and q - p >= 4:
                z = q            # padding is measured in whole characters: a label may begin with a 00 byte (e.g. U+6700)
                while z + 1 < end and b[z] == 0 and b[z + 1] == 0: z += 2
                t = b[p:q].decode('utf-16-le')
                if JP.search(t): yield base + p, t, (z - p) // 2 - 1
                p = (z + 3) & ~3; continue
        p += 4

FIRST = '出入り口'

def labels(arc):
    """Yield (absolute offset, text, capacity in characters) for every overlay in the archive."""
    for slot in range(133, 143):
        o, s = struct.unpack_from('<II', arc, 4 + slot * 8)
        if arc[o:o + 4] != b'MWo3': continue
        b = arc[o:o + s]; seen = set()
        for p, t, k in scan(b, 0x20, s, o): seen.add(p); yield p, t, k
        raw = FIRST.encode('utf-16-le'); p = -1    # the first cell of each set follows other data, which scan() skips
        while (p := b.find(raw + b'\0\0', p + 1)) >= 0:
            if p % 4 == 0 and o + p not in seen and not any(b[p + len(raw):p + 16]): yield o + p, FIRST, 7

# The executable's data section holds 66 more copies of the same label set (the build menu's
# category name is drawn from one of these). File offset = address - 0x08803E4C. Only cells
# whose text is in the translation table are touched, so other data in the range is safe.
BOOT_LABELS = 0x088FA000 - 0x08803E4C

def write(buf, todo, tr):
    for p, t, k in todo:
        raw = tr[t].encode('utf-16-le'); buf[p:p + (k + 1) * 2] = raw + b'\0' * ((k + 1) * 2 - len(raw))

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'list':
        arc = open(a[1], 'rb').read(); c = collections.Counter(); cap = {}
        for _, t, k in labels(arc): c[t] += 1; cap[t] = min(k, cap.get(t, 99))
        for t in c: print('%-10s copies %3d  space %d' % (t, c[t], cap[t]))
    elif len(a) in (3, 4) and a[0] == 'apply':
        arc = bytearray(open(a[1], 'rb').read()); tr = json.load(open(a[2], encoding='utf-8'))
        todo = [(p, t, k) for p, t, k in labels(arc) if tr.get(t)]
        boot = bytearray(open(a[3], 'rb').read()) if len(a) == 4 else None
        def cells(b):           # the first cell of each set follows other data, which scan() skips: find those directly
            seen = {p for p, _, _ in scan(b, BOOT_LABELS, len(b) & ~3)}
            for t in tr:
                raw = t.encode('utf-16-le'); p = BOOT_LABELS - 1
                while (p := b.find(raw + b'\0\0', p + 1)) >= 0:
                    if p % 4 == 0 and p not in seen and not any(b[p + len(raw):p + 16]): yield p, t, 7
        btodo = [(p, t, k) for p, t, k in list(scan(boot, BOOT_LABELS, len(boot) & ~3)) + list(cells(boot)) if tr.get(t)] if boot else []
        bad = sorted({'%r -> %r: %d characters, space for %d' % (t, tr[t], len(tr[t]), k) for p, t, k in todo + btodo if len(tr[t]) > k})
        if bad:
            for x in bad: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        write(arc, todo, tr)
        open(a[1], 'wb').write(arc)
        print('overlay labels: %d copies of %d labels written in place' % (len(todo), len({t for _, t, _ in todo})))
        if boot:
            write(boot, btodo, tr); open(a[3], 'wb').write(boot)
            print('executable labels: %d copies of %d labels written in place' % (len(btodo), len({t for _, t, _ in btodo})))
    else: sys.exit(__doc__)
