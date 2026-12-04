"""Tousouchuu mission text: slot-26 entry 0xF8.

  extract  archive1.arc out.json     list the lines: off, jp, en
  apply    archive1.arc in.json [--ascii]   write "en" lines in place; --ascii also converts the
                                            substitution alphabet and symbols to ASCII (for a Latin font)

Each line is a UTF-16LE string alone in a 0x34-byte cell, so at most 25 characters. The
fullwidth symbols are filled in by the game and must be kept: ＊ minutes, ＃ count, ＠ value,
＄ object name. The first cell (digits and symbols) is the substitution alphabet and is never
changed. The file's position and size do not change."""
import json, struct, sys

SLOT26 = 0x1E80000; ENTRY = 0xF8; CELL = 0x34; MAXCH = CELL // 2 - 1; SYMBOLS = '＊＃＠＄'

# For a Latin font: the game finds the stand-in symbols by reading the first cell (no symbol
# constants exist in the code), so the cell and every line are converted together.
ASCII = str.maketrans('０１２３４５６７８９＊＃＠＄−', '0123456789*#@$-')

def lines(arc):
    o, s = struct.unpack_from('<II', arc, SLOT26 + ENTRY)
    first = struct.unpack_from('<I', arc, o + 4)[0]            # header[1]: start of the text cells
    out = []; p = first
    while p + 1 < s:
        if arc[o + p] | arc[o + p + 1]:
            q = p
            while q + 1 < s and (arc[o + q] | arc[o + q + 1]): q += 2
            out.append((p, bytes(arc[o + p:o + q]).decode('utf-16-le')))
        p += CELL
    return o, first, out

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'extract':
        _, first, ls = lines(open(a[1], 'rb').read())
        out = [dict(off=p, jp=t, en='', **({'keep': True} if p == first or t == '−' else {})) for p, t in ls]
        json.dump(out, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %d lines to %s' % (len(out), a[2]))
    elif len(a) in (3, 4) and a[0] == 'apply':
        ascii_mode = '--ascii' in a
        arc = bytearray(open(a[1], 'rb').read()); o, first, ls = lines(arc); cur = dict(ls)
        items = [i for i in json.load(open(a[2], encoding='utf-8')) if i.get('en') and not i.get('keep')]
        bad = []
        for i in items:
            if i['off'] not in cur or i['off'] == first: bad.append('no editable line at %#x' % i['off']); continue
            if len(i['en']) > MAXCH: bad.append('%#x %r: %d characters, limit %d' % (i['off'], i['en'], len(i['en']), MAXCH))
            for c in SYMBOLS:
                if i['en'].count(c) != i['jp'].count(c) and not i.get('symbols_moved'):
                    bad.append('%#x: symbol %s appears %d times, original %d' % (i['off'], c, i['en'].count(c), i['jp'].count(c)))
        if bad:
            for x in bad: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        for i in items:
            raw = i['en'].encode('utf-16-le'); arc[o + i['off']:o + i['off'] + CELL] = raw + b'\0' * (CELL - len(raw))
        note = ''
        if ascii_mode:
            _, _, now = lines(arc)
            for p, t in now:
                raw = t.translate(ASCII).encode('utf-16-le'); arc[o + p:o + p + CELL] = raw + b'\0' * (CELL - len(raw))
            note = '; alphabet and symbols converted to ASCII'
        open(a[1], 'wb').write(arc); print('mission text: %d of %d lines written in place%s' % (len(items), len(ls), note))
    else: sys.exit(__doc__)
