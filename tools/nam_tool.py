"""Resident names: slot-26 entry 0x30.

  extract  archive1.arc out.json            list family and given names: jp, en
  apply    archive1.arc BOOT.BIN in.json    rebuild both name blocks in English, fix every
                                            reference, and enlarge one stack buffer in the game

File layout (all positions from the header, so the blocks can change size):
  0x00  u32 offset of counts (0x14)      0x04  u32 offset of households
  0x08  u32 offset of persons            0x0C  u32 offset of family-name block
  0x10  u32 offset of given-name block   0x14  u32 households, u32 persons
  household: 8 bytes, u16 first person, u16 family-name position, 4 more bytes
  person:    4 bytes, 2 bytes, u16 given-name position
  name blocks: UTF-16LE strings, NUL-terminated; a position is counted in 2-byte units
The rebuilt file is stored at the end of slot 26. Run after ui_tool.py."""
import json, struct, sys

SLOT26 = 0x1E80000; ENTRY = 0x30; SLOT26_SIZE_FIELD = 0xD8; DELTA = -0x8803E4C
# FUN_088b4940 joins "family + space + given" in a 16-character buffer at sp+32 of a 64-byte
# frame. Reserving 128 bytes gives it 48 characters. Nothing else in the function depends on the size.
FRAME = [(0x088B4940, 0x27BDFFC0, 0x27BDFF80),      # addiu sp,sp,-64 -> -128
         (0x088B4B88, 0x27BD0040, 0x27BD0080)]      # addiu sp,sp,64  -> 128
LIMITS = dict(family=14, full=30)                   # FUN_088ad71c (16) and FUN_088b087c (32)

def parse(b):
    cnt, hh, pp, fam, giv = struct.unpack_from('<5I', b, 0)
    nh, np_ = struct.unpack_from('<II', b, cnt)
    def strings(lo, hi):
        out = {}; p = lo
        while p + 1 < hi:
            q = p
            while q + 1 < hi and (b[q] | b[q + 1]): q += 2
            out[(p - lo) // 2] = b[p:q].decode('utf-16-le'); p = q + 2
        return out
    return dict(cnt=cnt, hh=hh, pp=pp, fam=fam, giv=giv, nh=nh, np=np_,
                family=strings(fam, giv), given=strings(giv, len(b)))

def original(arc):
    o, s = struct.unpack_from('<II', arc, SLOT26 + ENTRY); return o, s, bytes(arc[o:o + s])

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'extract':
        f = parse(original(open(a[1], 'rb').read())[2])
        uniq = lambda d: [dict(jp=t, en='') for t in dict.fromkeys(d.values())]
        out = dict(family=uniq(f['family']), given=uniq(f['given']))
        json.dump(out, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %d family names and %d given names to %s' % (len(out['family']), len(out['given']), a[2]))
    elif len(a) == 4 and a[0] == 'apply':
        arc = bytearray(open(a[1], 'rb').read()); boot = bytearray(open(a[2], 'rb').read())
        o, s, b = original(arc); f = parse(b); tr = json.load(open(a[3], encoding='utf-8'))
        en = {k: {i['jp']: i['en'] or i['jp'] for i in tr[k]} for k in ('family', 'given')}
        bad = []
        def rebuild(kind):
            blob = bytearray(); pos = {}
            for old, jp in f[kind].items():
                t = en[kind].get(jp, jp); pos[old] = len(blob) // 2
                blob += t.encode('utf-16-le') + b'\0\0'
            if len(blob) // 2 > 0xFFFF: bad.append('%s-name block too large' % kind)
            return bytes(blob), pos
        fam, fpos = rebuild('family'); giv, gpos = rebuild('given')
        out = bytearray(b[:f['fam']])
        longest_full = 0
        for k in range(f['nh']):
            r = f['hh'] + 8 * k; first, fo = struct.unpack_from('<HH', out, r)
            if fo not in fpos: bad.append('household %d: family-name position %#x is not a string start' % (k, fo)); continue
            struct.pack_into('<H', out, r + 2, fpos[fo])
        for k in range(f['np']):
            r = f['pp'] + 4 * k; go = struct.unpack_from('<H', out, r + 2)[0]
            if go not in gpos: bad.append('person %d: given-name position %#x is not a string start' % (k, go)); continue
            struct.pack_into('<H', out, r + 2, gpos[go])
        for jp, t in en['family'].items():
            if len(t) > LIMITS['family']: bad.append('family name %r: %d characters, limit %d' % (t, len(t), LIMITS['family']))
        mf = max(len(t) for t in en['family'].values()); mg = max(len(t) for t in en['given'].values())
        if mf + 1 + mg > LIMITS['full']: bad.append('longest family + given name is %d characters, limit %d' % (mf + 1 + mg, LIMITS['full']))
        for va, old, new in FRAME:
            w = struct.unpack_from('<I', boot, va + DELTA)[0]
            if w not in (old, new): bad.append('unexpected code at %#x: %08x' % (va, w))
        if bad:
            for x in bad[:12]: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        struct.pack_into('<I', out, 0x10, len(out) + len(fam))
        out += fam + giv; out += b'\0' * (-len(out) % 4)
        slot_end = SLOT26 + struct.unpack_from('<I', arc, SLOT26_SIZE_FIELD)[0]
        trailer = bytes(arc[slot_end:]); del arc[slot_end:]
        arc += b'\0' * (-len(arc) % 0x800)
        struct.pack_into('<II', arc, SLOT26 + ENTRY, len(arc), len(out))
        arc += out; arc += b'\0' * (-len(arc) % 0x800)
        struct.pack_into('<I', arc, SLOT26_SIZE_FIELD, len(arc) - SLOT26)
        arc += trailer
        for va, old, new in FRAME: struct.pack_into('<I', boot, va + DELTA, new)
        open(a[1], 'wb').write(arc); open(a[2], 'wb').write(boot)
        done = sum(1 for k in ('family', 'given') for i in tr[k] if i['en'])
        print('names: %d translated of %d; file %d -> %d bytes; longest family %d, given %d characters; name buffer enlarged'
              % (done, len(tr['family']) + len(tr['given']), s, len(out), mf, mg))
    else: sys.exit(__doc__)
