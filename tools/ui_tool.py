"""Interface strings (menus, labels, buttons): slot-26 entry 0x118, UTF-16LE.

  extract  archive1.arc out.json          list the 230 strings: off, jp, en
  apply    archive1.arc BOOT.BIN in.json  rebuild the buffer with English strings of any length
                                          and patch the game's string lookup

Original: the game fetches a string as  buffer + offset  (FUN_0889dc24), so strings cannot move.
Rebuilt buffer:  [table: u32 per 4 bytes of the old buffer][unchanged copy of the old buffer][new strings]
New lookup:      buffer + table[offset / 4] + (offset & 3)
A table entry points into the copy unless that string has an "en", so untranslated strings and
any offset the game computes still work. An item marked "added": true is a string of our own: it takes
a table cell in the middle of an original string (an offset the game never asks for), and code is
patched to ask for it (lay_tool.py). Run after dlg_tool.py build (it uses spare space that
build leaves in the dialogue constructor)."""
import json, os, struct, sys
EXTRAS = os.environ.get('MM3T_EXTRAS', '1') != '0'     # False: the translation alone (patch_iso.py --plain), without the added town information

SLOT26 = 0x1E80000; ENTRY = 0x118; SLOT26_SIZE_FIELD = 0xD8
DELTA = -0x8803E4C
ACCESSOR = 0x0889DC24          # lui v0,0x893 / lw v0,0x2680(v0) / jr ra / addu v0,v0,a1
CAVE = 0x0889B200              # 15 unused words after the patched dialogue constructor
ACCESSOR_OLD = [0x3C020893, 0x8C422680, 0x03E00008, 0x00451021]
ACCESSOR_NEW = [0x3C020893,    # lui  v0,0x893
                0x8C422680,    # lw   v0,0x2680(v0)     v0 = buffer
                0x0A226C80,    # j    0x0889B200
                0x00051882]    # srl  v1,a1,2           (delay slot)
CAVE_CODE = [0x00031880,       # sll  v1,v1,2           v1 = offset & ~3
             0x00431821,       # addu v1,v0,v1
             0x8C630000,       # lw   v1,0(v1)          table entry
             0x30A10003,       # andi at,a1,3           low two bits of the offset
             0x00431021,       # addu v0,v0,v1
             0x03E00008,       # jr   ra
             0x00411021]       # addu v0,v0,at

# Strings the game copies into fixed stack buffers with no length check (found by scanning the
# 206 accessor call sites for copy loops; 11 have one). Longer text overruns the buffer and
# crashes the game. Value = most characters the string may have.
LIMITS = {
    0x534: 9, 0x540: 9, 0x54C: 9, 0x558: 9, 0x560: 9, 0x568: 9, 0x570: 9,   # building statistic labels: FUN_088a0fec / FUN_088a11b0 (16 chars for label, colon, number, unit)
    0x52C: 11,                                                              # "Size": FUN_088a1364 (16: label, colon, W x H)
    0x578: 9,                                                               # "Points": FUN_088a0ec8 (16: label, colon, 5 digits)
    0x584: 15,                                                              # speaker name "Boss": FUN_088b47ec (16)
    0x684: 24, 0x694: 24,                                                   # request tags: FUN_088b087c (32, plus a 7-char word)
    0x63C: 16, 0x644: 16, 0x64C: 16, 0x67C: 16,                             # status words after a family name: FUN_088dd590 / FUN_088db8e4 (32)
    0x654: 16, 0x65C: 16, 0x668: 16, 0x674: 16,                             # status words of a shop: FUN_088dcfc8 (with 0x63C-0x64C)
}

def strings(buf):
    out = []; p = 0
    while p + 1 < len(buf):
        q = p
        while q + 1 < len(buf) and (buf[q] | buf[q + 1]): q += 2
        out.append(dict(off=p, jp=buf[p:q].decode('utf-16-le'), en=''))
        q += 2
        p = q + (2 if q % 4 else 0)
    return out

def original(arc):
    o, s = struct.unpack_from('<II', arc, SLOT26 + ENTRY)
    return o, s, bytes(arc[o:o + s])

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'extract':
        st = strings(original(open(a[1], 'rb').read())[2])
        json.dump(st, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %d strings to %s' % (len(st), a[2]))
    elif len(a) == 4 and a[0] == 'apply':
        arc = bytearray(open(a[1], 'rb').read()); boot = bytearray(open(a[2], 'rb').read())
        o, s, buf = original(arc)
        known = {x['off'] for x in strings(buf)}
        n = (s + 3) // 4
        table = [n * 4 + i * 4 for i in range(n)]              # default: same place in the copy
        extra = bytearray(); base = n * 4 + n * 4; used = 0; bad = []
        for item in json.load(open(a[3], encoding='utf-8')):
            if not item.get('en'): continue
            if item.get('extra') and not EXTRAS: continue       # a label of the added town information
            if item.get('added'):                               # a string of our own, in a cell the game's strings do not start at
                if item['off'] in known or item['off'] % 4 or item['off'] >= s: bad.append('offset %#x cannot take an added string' % item['off']); continue
            elif item['off'] not in known: bad.append('no string starts at offset %#x' % item['off']); continue
            if len(item['en']) > LIMITS.get(item['off'], 9999):
                bad.append('%#x %r: %d characters, but the game copies it into a buffer with room for %d' % (item['off'], item['en'], len(item['en']), LIMITS[item['off']])); continue
            table[item['off'] // 4] = base + len(extra)
            extra += item['en'].encode('utf-16-le') + b'\0\0'
            extra += b'\xFF' * (-len(extra) % 4); used += 1
        acc = list(struct.unpack_from('<4I', boot, ACCESSOR + DELTA))
        cave = list(struct.unpack_from('<%dI' % len(CAVE_CODE), boot, CAVE + DELTA))
        if acc not in (ACCESSOR_OLD, ACCESSOR_NEW): bad.append('unexpected code at the string accessor')
        if cave not in ([0] * len(CAVE_CODE), CAVE_CODE): bad.append('code cave at %#x is not free (run dlg_tool.py build first)' % CAVE)
        if bad:
            for x in bad: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        blob = struct.pack('<%dI' % n, *table) + buf + b'\0' * (n * 4 - s) + bytes(extra)
        # place the new buffer at the end of slot 26 (end of the archive, before the 8-byte trailer)
        slot_end = SLOT26 + struct.unpack_from('<I', arc, SLOT26_SIZE_FIELD)[0]
        trailer = bytes(arc[slot_end:]); del arc[slot_end:]
        arc += b'\0' * (-len(arc) % 0x800)
        struct.pack_into('<II', arc, SLOT26 + ENTRY, len(arc), len(blob))
        arc += blob; arc += b'\0' * (-len(arc) % 0x800)
        struct.pack_into('<I', arc, SLOT26_SIZE_FIELD, len(arc) - SLOT26)
        arc += trailer
        struct.pack_into('<4I', boot, ACCESSOR + DELTA, *ACCESSOR_NEW)
        struct.pack_into('<%dI' % len(CAVE_CODE), boot, CAVE + DELTA, *CAVE_CODE)
        open(a[1], 'wb').write(arc); open(a[2], 'wb').write(boot)
        # self-check: emulate the new lookup for every original string start
        ok = 0
        for x in strings(buf):
            p = struct.unpack_from('<I', blob, x['off'] & ~3)[0] + (x['off'] & 3); q = p
            while blob[q] | blob[q + 1]: q += 2
            ok += 1
        print('interface strings: %d translated of %d; buffer %d -> %d bytes; lookup patched (%d checked)'
              % (used, len(known), s, len(blob), ok))
    else:
        sys.exit(__doc__)
