"""Building and object names: slot-26 entry 0x128, 110 records of 0x48 bytes.

  extract  archive1.arc out.json          list the names: index, jp, en
  apply    archive1.arc in.json           write "en" names in place

A record starts with the name (UTF-16LE, NUL-terminated) and its data begins at +0x20, so a
name can be at most 15 characters. The file's position and size do not change."""
import json, struct, sys

SLOT26 = 0x1E80000; ENTRY = 0x128; REC = 0x48; NAME = 0x20; MAXCH = NAME // 2 - 1

def records(arc):
    o, s = struct.unpack_from('<II', arc, SLOT26 + ENTRY)
    for k in range(s // REC):
        r = arc[o + k * REC:o + k * REC + NAME]; q = 0
        while q + 1 < NAME and (r[q] | r[q + 1]): q += 2
        yield k, o + k * REC, bytes(r[:q]).decode('utf-16-le')

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'extract':
        out = [dict(index=k, jp=n, en='') for k, _, n in records(open(a[1], 'rb').read())]
        json.dump(out, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %d names to %s' % (len(out), a[2]))
    elif len(a) == 3 and a[0] == 'apply':
        arc = bytearray(open(a[1], 'rb').read()); pos = {k: p for k, p, _ in records(arc)}
        items = [i for i in json.load(open(a[2], encoding='utf-8')) if i.get('en')]
        bad = ['%d %r: %d characters, limit %d' % (i['index'], i['en'], len(i['en']), MAXCH) for i in items if len(i['en']) > MAXCH]
        bad += ['no record %d' % i['index'] for i in items if i['index'] not in pos]
        if bad:
            for x in bad: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        for i in items:
            raw = i['en'].encode('utf-16-le')
            arc[pos[i['index']]:pos[i['index']] + NAME] = raw + b'\0' * (NAME - len(raw))
        open(a[1], 'wb').write(arc); print('building names: %d of %d written in place' % (len(items), len(pos)))
    else: sys.exit(__doc__)
