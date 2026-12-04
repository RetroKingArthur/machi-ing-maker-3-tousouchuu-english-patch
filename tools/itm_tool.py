#!/usr/bin/env python3
"""Product and music-genre names: slot-26 entries 0x40 (records) and 0x50 (names).

  extract archive1.arc items.json     write the list (keeps existing English)
  apply   archive1.arc items.json     rebuild the name block and re-point the records

Entry 0x50 is a run of zero-terminated UTF-16 names. Entry 0x40 holds 160 records of 12 bytes;
the first u32 of each is the byte offset of its name in entry 0x50. The name block is rebuilt
in the room up to the next entry (0x1000 bytes) and its size in the header is updated.
Names are limited to 15 characters: the longest Japanese names are exactly 15, which suggests
the game keeps them in 16-character buffers (as it does for building names). Not traced.
"""
import json, struct, sys
SLOT26 = 0x1E80000; REC, NAMES = 0x40, 0x50; RECSIZE = 12; ROOM = 0x1000; MAXCH = 15

def read(arc):
    ro, rs = struct.unpack_from('<II', arc, SLOT26 + REC); no, ns = struct.unpack_from('<II', arc, SLOT26 + NAMES)
    out = []
    for i in range(rs // RECSIZE):
        off = struct.unpack_from('<I', arc, ro + i * RECSIZE)[0]; assert off < ns and (off == 0 or arc[no + off - 2:no + off] == b'\0\0')
        end = off
        while arc[no + end:no + end + 2] != b'\0\0': end += 2
        out.append(arc[no + off:no + end].decode('utf-16-le'))
    return ro, rs, no, ns, out

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 3 or a[0] not in ('extract', 'apply'): sys.exit(__doc__)
    arc = bytearray(open(a[1], 'rb').read()); ro, rs, no, ns, names = read(arc)
    if a[0] == 'extract':
        try: old = {e['jp']: e.get('en', '') for e in json.load(open(a[2], encoding='utf-8'))}
        except FileNotFoundError: old = {}
        json.dump([{'index': i, 'jp': n, 'en': old.get(n, '')} for i, n in enumerate(names)], open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('%d names written to %s' % (len(names), a[2])); sys.exit()
    items = json.load(open(a[2], encoding='utf-8')); assert [e['jp'] for e in items] == names, 'items.json does not match the archive'
    bad = ['%d %r: %d characters, limit %d' % (e['index'], e['en'], len(e['en']), MAXCH) for e in items if len(e.get('en') or '') > MAXCH]
    block = bytearray(); offs = []
    for e in items:
        offs.append(len(block)); block += (e.get('en') or e['jp']).encode('utf-16-le') + b'\0\0'
    if len(block) > ROOM: bad.append('name block is %d bytes, room for %d' % (len(block), ROOM))
    if bad:
        for x in bad: print('ERROR:', x)
        sys.exit('%d problem(s); nothing written' % len(bad))
    arc[no:no + ROOM] = block + bytes(ROOM - len(block))
    struct.pack_into('<I', arc, SLOT26 + NAMES + 4, len(block))
    for i, off in enumerate(offs): struct.pack_into('<I', arc, ro + i * RECSIZE, off)
    open(a[1], 'wb').write(arc)
    print('item names: %d written (%d translated), name block %d of %d bytes' % (len(items), sum(1 for e in items if e.get('en')), len(block), ROOM))
