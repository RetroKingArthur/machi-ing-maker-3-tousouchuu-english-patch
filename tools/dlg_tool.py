#!/usr/bin/env python3
"""Dialogue extract / rebuild tool for Machi-ing Maker 3 x Tousouchuu (ULJS00242).

Text is written at any length with its 00 00 end marker; the line-offset table (B)
and variant-size table (D) inside the EBOOT are regenerated to match, and the
dialogue files are re-laid out at the tail of archive1.arc.

  extract  BOOT.BIN archive1.arc out.json [--translated other_archive1.arc]
  build    BOOT.BIN archive1.arc in.json  out_dir [--width 36] [--lines 3]

Always build from the ORIGINAL BOOT.BIN and archive1.arc.  In the JSON "en" text,
<page> starts a new message box; text longer than --max-chars (default 100) is
split into further boxes automatically at a space or line break.
"""
import json, os, struct, sys
EXTRAS = os.environ.get('MM3T_EXTRAS', '1') != '0'     # False: the translation alone (patch_iso.py --plain), without the added town information
def texts(path):
    """The translation file. Without the extras, a text that explains them ("en_plain" beside its "en") is the plain one."""
    items = json.load(open(path, encoding='utf-8'))
    if not EXTRAS:
        for i in items:
            if 'en_plain' in i: i['en'] = i['en_plain']
    return items

DELTA = -0x8803E4C                 # EBOOT file offset = VA + DELTA
SLOT26 = 0x1E80000                 # sub-archive holding the dialogue files
SLOT26_SIZE_FIELD = 0xD8           # main header: size of slot 26
ORDER_VA = 0x08912950              # 29 x u32: file number -> slot-26 header offset / 8
SETS = [                           # (first file, file count, A, B, C, D)
    (0, 28, 0x0890EBCC, 0x0890EBE8, 0x08910100, 0x08910B8C),
    (28, 1, 0x08911F10, 0x08911F14, 0x089120A8, 0x08912174),
]


def fo(va): return va + DELTA
def align4(x): return (x + 3) & ~3


def field_len(b, p):
    """Length of an 'A\\0' or 'A(B)\\0' command field (game: FUN_08899984)."""
    n = 0
    while 0x30 <= b[p + n] <= 0x39: n += 1
    if b[p + n] == 0: return n + 1
    q = p + n + 1
    if b[q] == 0x2D: q += 1
    while 0x30 <= b[q] <= 0x39: q += 1
    return q - p + 2


def true_end(b, p):
    """End of a variant's control fields after its text (reader states 2-4), or None if unknown."""
    p += 1 if b[p] == 0 else field_len(b, p)
    if b[p] == 0: p += 1
    else:
        n = 0
        while 0x30 <= b[p + n] <= 0x39: n += 1
        if n == 0 or int(bytes(b[p:p + n])) >= 5: return None      # choice lists etc: keep verbatim
        p += field_len(b, p)
    p += 1 if b[p] == 0 else field_len(b, p)
    return p


def load_set(e, s):
    first, nfiles, a, bva, c, d = s
    A = list(e[fo(a):fo(a) + nfiles]); n = sum(A)
    B = list(struct.unpack_from('<%dH' % n, e, fo(bva)))
    C = list(e[fo(c):fo(c) + n])
    D = list(e[fo(d):fo(d) + sum(C)])
    return A, B, C, D


def file_lines(e):
    """Yield (file_no, set_index, [(line_index_in_set, offset, d_values_start, d_values)])."""
    for si, s in enumerate(SETS):
        A, B, C, D = load_set(e, s)
        base = dpos = 0
        for li, cnt in enumerate(A):
            lines = []
            for k in range(cnt):
                nv = C[base + k]
                lines.append((base + k, B[base + k], dpos, D[dpos:dpos + nv]))
                dpos += nv
            yield s[0] + li, si, lines
            base += cnt


def parse_file(b, lines):
    """Split a dialogue file into segments: header + variants(text, tail).
    Line offsets that land inside another line's text are kept as aliases of that text."""
    skip = set()
    while True:
        prefix, segs = _parse_file(b, lines, skip)
        more = set(); bb = b + b'\0' * 8
        starts = sorted(set(l[1] for l in lines) - skip)
        for seg in segs:
            for v in seg['variants']:
                if v['text'] is None and len(v['tail']) > 8:
                    t = v['start']
                    while t + 1 < len(b) and (bb[t] | bb[t + 1]): t += 2
                    more |= {x for x in starts if v['start'] < x < t + 2}
        if not more: break
        skip |= more
    for x in skip:
        for seg in segs:
            for vi, v in enumerate(seg['variants']):
                if v['text'] is not None and v['start'] < x <= v['start'] + len(v['text']):
                    seg.setdefault('alias', []).append((x, vi, x - v['start']))
    return prefix, segs


def _parse_file(b, lines, skip=()):
    n = len(b); b = b + b'\0' * 8
    starts = sorted(set(l[1] for l in lines) - set(skip))
    segs = []
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else n
        owners = [l for l in lines if l[1] == s]
        sized = [l[3] for l in owners if l[3]]
        if sized and any(x != sized[0] for x in sized):
            raise ValueError('lines sharing offset %#x disagree on sizes' % s)
        spans = []
        if sized:
            h = sized[0][0]; p = s + h
            for sz in sized[0][1:]:
                spans.append((p, p + sz)); p += sz
            if p > end: raise ValueError('sizes overrun segment at %#x' % s)
            if p < end: spans.append((p, end))
        else:
            c = b[s]
            if c == 0: h = align4(s + 1) - s
            elif 0x30 <= c <= 0x39: h = align4(s + field_len(b, s)) - s
            else: h = 0
            if s + h >= end: h = end - s
            else: spans.append((s + h, end))
        variants = []
        for p, q in spans:
            t = p
            while t + 1 < q and (b[t] | b[t + 1]): t += 2
            if t + 1 < q:
                te = true_end(b, t + 2)
                # drop old alignment padding (re-added on build) when we can prove it is padding
                if te is not None and te <= q and q - te <= 3 and q < n and all(x == 0xFF for x in b[te:q]):
                    variants.append(dict(start=p, text=bytes(b[p:t]), tail=bytes(b[t + 2:te])))
                else:
                    variants.append(dict(start=p, text=bytes(b[p:t]), tail=bytes(b[t + 2:q])))
            else: variants.append(dict(start=p, text=None, tail=bytes(b[p:q])))
        segs.append(dict(start=s, hdr=bytes(b[s:s + h]), variants=variants,
                         owners=[l[0] for l in owners], sized=bool(sized)))
    return bytes(b[:starts[0]]), segs


PAGE = '<page>'
HDR = 32                            # file header: offA, offB, offC, offD, orig line count, 3 spare

# Replacement for the dialogue-file constructor at 0x0889B1B0 (35 words available).
# Reads the table pointers from the file header instead of fixed EBOOT addresses.
CTOR_VA = 0x0889B1B0
CTOR_WORDS = 35
CTOR = [
    0xAC860008,  # sw   a2,8(a0)        obj.buffer = file
    0x38A8001C,  # xori t0,a1,0x1c
    0x2D080001,  # sltiu t0,t0,1        t0 = (file number == 28)
    0xAC880000,  # sw   t0,0(a0)        obj.type
    0x0008280B,  # movn a1,zero,t0      index 0 for the type-1 file
    0xAC850004,  # sw   a1,4(a0)        obj.index
    0x8CC90000, 0x01264821, 0xAC89000C,   # obj.A = file + hdr[0]
    0x8CC90004, 0x01264821, 0xAC890010,   # obj.B = file + hdr[1]
    0x8CC90008, 0x01264821, 0xAC890014,   # obj.C = file + hdr[2]
    0x8CC9000C, 0x01264821, 0xAC890018,   # obj.D = file + hdr[3]
    0x03E00008,  # jr   ra
    0x00801021,  # move v0,a0
]


def wrap(text, width, lines):
    """Lay English out for the message box: wrap to `width` columns, `lines` lines per box.
    <page> forces a new box. A part that already contains line breaks is kept exactly as written."""
    import re
    boxes = []
    for part in text.replace('\r', '').split(PAGE):
        if '\n' in part.strip('\n'):          # explicit line breaks (menus, lists): keep as written
            boxes.append(part.strip('\n')); continue
        words = part.split()
        rows = []; cur = ''
        for w in words:
            wl = len(re.sub(r'\[\d+\]', 'XXXXXXXX', (cur + ' ' + w) if cur else w))   # [N] = a name
            if cur and wl > width: rows.append(cur); cur = w
            else: cur = (cur + ' ' + w) if cur else w
        if cur: rows.append(cur)
        for i in range(0, len(rows), lines): boxes.append('\n'.join(rows[i:i + lines]))
    return PAGE.join(boxes) if boxes else text


def paginate(text, max_chars):
    """Split on <page>, then split anything longer than max_chars at whitespace."""
    pages = []
    for part in text.split(PAGE):
        part = part.strip('\n')
        while len(part) > max_chars and part.count('\n') < 3:
            cut = max(part.rfind('\n', 0, max_chars + 1), part.rfind(' ', 0, max_chars + 1))
            if cut <= 0: cut = max_chars
            pages.append(part[:cut].rstrip()); part = part[cut:].lstrip()
        if part: pages.append(part)
    return pages or ['']


def build_file(prefix, segs, nlines):
    """Re-emit the data part of a file.
    Returns (bytes, {old_start: new_start}, {old_start: [variant sizes]}, [overflow line offsets])."""
    out = bytearray(prefix); newpos = {}; sizes = {}
    pending = []                                   # continuation lines: (pages, final tail)
    nextline = nlines
    for seg in segs:
        while len(out) % 4 != seg['start'] % 4: out.append(0xFF)
        newpos[seg['start']] = len(out)
        out += seg['hdr']
        vs = seg['variants']; sz = []
        for i, v in enumerate(vs):
            vstart = len(out); v['newstart'] = vstart
            pages = v.get('pages')
            if pages and len(pages) > 1:
                # first box: text, no relationship field, no choice field, then "continue at line N"
                out += pages[0] + b'\0\0' + b'\0\0' + b'%d\0' % nextline
                pending.append((pages[1:], v['tail'])); nextline += len(pages) - 1
            else:
                if v['text'] is not None: out += (pages[0] if pages else v['text']) + b'\0\0'
                out += v['tail']
            if i + 1 < len(vs):
                while len(out) % 4 != vs[i + 1]['start'] % 4: out.append(0xFF)
                sz.append(len(out) - vstart)
        sizes[seg['start']] = sz
        for old, vi, rel in seg.get('alias', []):
            v = vs[vi]; first = (v['pages'][0] if v.get('pages') else v['text'])
            newpos[old] = v['newstart'] + min(rel, len(first)) // 4 * 4
    extra = []; line = nlines
    for pages, tail in pending:
        for j, pg in enumerate(pages):
            out += b'\xFF' * (-len(out) % 4)
            extra.append(len(out)); line += 1
            out += b'\x00\xFF\xFF\xFF' + pg + b'\0\0'      # empty command, then text (4-aligned)
            out += tail if j == len(pages) - 1 else b'\0\0' + b'%d\0' % line
    return bytes(out), newpos, sizes, extra


def dialogue_files(e, arc):
    order = struct.unpack_from('<29I', e, fo(ORDER_VA))
    for fno, si, lines in file_lines(e):
        hdr_off = SLOT26 + order[fno] * 8
        o, s = struct.unpack_from('<II', arc, hdr_off)
        yield fno, si, lines, hdr_off, o, s


def tid(fno, seg, vi): return 'f%02d.l%04d.v%d' % (fno, seg['owners'][0], vi)


def extract(boot, arc_path, out_json, translated=None):
    e = open(boot, 'rb').read(); arc = open(arc_path, 'rb').read()
    tr = open(translated, 'rb').read() if translated else None
    items = []
    for fno, si, lines, _, o, s in dialogue_files(e, arc):
        _, segs = parse_file(arc[o:o + s], lines)
        tsegs = None
        if tr:
            try: _, tsegs = parse_file(tr[o:o + s], lines)
            except ValueError: tsegs = None
        for gi, seg in enumerate(segs):
            for vi, v in enumerate(seg['variants']):
                if v['text'] is None or not v['text']: continue
                en = ''
                if tsegs:
                    tv = tsegs[gi]['variants'][vi]
                    if tv['text'] and tv['text'] != v['text']:
                        en = tv['text'].decode('utf-16-le', 'replace').rstrip('\0')
                items.append(dict(id=tid(fno, seg, vi), jp=v['text'].decode('utf-16-le'), en=en))
    json.dump(items, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote %d texts (%d with translation) to %s' % (len(items), sum(1 for i in items if i['en']), out_json))


def build(boot, arc_path, in_json, out_dir, max_chars=120, width=36, rows=3):
    e = bytearray(open(boot, 'rb').read()); arc = bytearray(open(arc_path, 'rb').read())
    tr = {i['id']: wrap(i['en'], width, rows) for i in texts(in_json) if i.get('en')}
    used = set(); problems = []; warns = []; npages = nsplit = 0
    files = list(dialogue_files(e, arc))
    region = min(f[4] for f in files)
    if any(o >= region and (SLOT26 + 8 + 8 * k) not in [f[3] for f in files]
           for k in range(100) for o, s in [struct.unpack_from('<II', arc, SLOT26 + 8 + 8 * k)] if s):
        raise SystemExit('non-dialogue data found in the dialogue region; aborting')
    slot_end = SLOT26 + struct.unpack_from('<I', arc, SLOT26_SIZE_FIELD)[0]
    trailer = bytes(arc[slot_end:])
    built = []
    for fno, si, lines, hdr_off, o, s in files:
        prefix, segs = parse_file(bytes(arc[o:o + s]), lines)
        for seg in segs:
            for vi, v in enumerate(seg['variants']):
                k = tid(fno, seg, vi)
                if k in tr and v['text'] is not None:
                    used.add(k)
                    pages = paginate(tr[k].replace('\r', ''), max_chars)
                    npages += len(pages); nsplit += len(pages) > 1
                    v['pages'] = [p.encode('utf-16-le') for p in pages]
        n = len(lines)
        data, newpos, sizes, extra = build_file(prefix, segs, n)
        B = [newpos[l[1]] for l in lines] + extra
        C = [len(l[3]) for l in lines] + [0] * len(extra)
        D = []
        for idx, off, dpos, dvals in lines:
            if dvals:
                D.append(dvals[0])
                for j, sz in enumerate(sizes[off]):
                    if sz > 255: problems.append('f%02d.l%04d.v%d: first box is %d bytes (limit 255); lower --max-chars' % (fno, idx, j, sz))
                    D.append(sz & 0xFF)
        offA = HDR; offB = offA + 32; offC = offB + 2 * len(B); offD = offC + len(C)
        base = align4(offD + len(D))
        blob = bytearray(struct.pack('<8I', offA, offB, offC, offD, n, 0, 0, 0)) + bytes(32)
        blob += struct.pack('<%dH' % len(B), *[(x + base) & 0xFFFF for x in B]) + bytes(C) + bytes(D)
        blob += b'\0' * (base - len(blob)) + data
        if len(blob) > 0xFFFF: problems.append('file %d is %d bytes (limit 65535)' % (fno, len(blob)))
        built.append((o, hdr_off, bytes(blob)))
    missing = set(tr) - used
    if missing: warns.append('%d ids in the JSON matched nothing, e.g. %s' % (len(missing), sorted(missing)[:3]))
    for w in warns: print('WARNING:', w)
    if problems:
        for p in problems[:20]: print('ERROR:', p)
        raise SystemExit('%d problem(s); nothing written' % len(problems))
    del arc[region:]
    for o, hdr_off, data in sorted(built):
        arc += b'\0' * (-len(arc) % 0x800)
        struct.pack_into('<II', arc, hdr_off, len(arc), len(data))
        arc += data
    arc += b'\0' * (-len(arc) % 0x800)
    struct.pack_into('<I', arc, SLOT26_SIZE_FIELD, len(arc) - SLOT26)
    arc += trailer
    struct.pack_into('<%dI' % CTOR_WORDS, e, fo(CTOR_VA), *(CTOR + [0] * (CTOR_WORDS - len(CTOR))))
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, 'BOOT.BIN'), 'wb').write(e)
    open(os.path.join(out_dir, 'archive1.arc'), 'wb').write(arc)
    print('applied %d texts as %d boxes (%d split across boxes); largest file %d bytes; archive %d bytes; wrote %s'
          % (len(used), npages, nsplit, max(len(b[2]) for b in built), len(arc), out_dir))


def verify(orig_boot, orig_arc, in_json, out_dir, max_chars=120, width=36, rows=3):
    """Read the built files back the way the game does and compare with the JSON."""
    e = open(orig_boot, 'rb').read(); arc0 = open(orig_arc, 'rb').read()
    ne = open(os.path.join(out_dir, 'BOOT.BIN'), 'rb').read(); arc = open(os.path.join(out_dir, 'archive1.arc'), 'rb').read()
    assert list(struct.unpack_from('<%dI' % len(CTOR), ne, fo(CTOR_VA))) == CTOR, 'constructor not patched'
    tr = {i['id']: i for i in texts(in_json)}
    order = struct.unpack_from('<29I', e, fo(ORDER_VA))
    ok = bad = boxes = longest = 0; first_bad = []
    for fno, si, lines, hdr_off, o0, s0 in dialogue_files(e, arc0):
        _, segs = parse_file(arc0[o0:o0 + s0], lines)
        o, s = struct.unpack_from('<II', arc, hdr_off)
        b = arc[o:o + s] + b'\0' * 8
        offA, offB, offC, offD, n = struct.unpack_from('<5I', b, 0)
        assert not any(b[offA:offA + 28])
        nB = (offC - offB) // 2
        B = struct.unpack_from('<%dH' % nB, b, offB); C = b[offC:offC + nB]; D = b[offD:]
        base = lines[0][0]
        for seg in segs:
            ln = seg['owners'][0] - base
            for vi, v in enumerate(seg['variants']):
                if not v['text']: continue
                item = tr[tid(fno, seg, vi)]
                want = ''.join(paginate(wrap(item['en'], width, rows), max_chars)) if item.get('en') else item['jp']
                # --- game logic: locate the variant ---
                cur = B[ln]
                if C[ln]:
                    d0 = sum(C[:ln]); cur += sum(D[d0:d0 + vi + 1])
                else:
                    c = b[cur]
                    if c == 0: cur = align4(cur + 1)
                    elif 0x30 <= c <= 0x39: cur = align4(cur + field_len(b, cur))
                got = ''; hops = 0
                while True:
                    t = cur
                    while b[t] | b[t + 1]: t += 2
                    got += b[cur:t].decode('utf-16-le'); boxes += 1; longest = max(longest, (t - cur) // 2)
                    p = t + 2
                    p += 1 if b[p] == 0 else field_len(b, p)            # state 2
                    if b[p] != 0: break                                  # state 3 field: stop
                    p += 1
                    if b[p] == 0: break                                  # state 4: end
                    q = p; tgt = 0
                    while 0x30 <= b[q] <= 0x39: tgt = tgt * 10 + b[q] - 0x30; q += 1
                    if tgt < n: break                                    # a real jump, not a continuation
                    cur = B[tgt]; assert b[cur] == 0; cur = align4(cur + 1); hops += 1
                    assert hops < 1000
                if got == want: ok += 1
                else:
                    bad += 1
                    if len(first_bad) < 3: first_bad.append((item['id'], want[:40], got[:40]))
    print('verify: %d texts read back correctly, %d wrong; %d boxes total; longest box %d chars' % (ok, bad, boxes, longest))
    if first_bad: print(first_bad)
    return bad == 0


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = {'--max-chars': 120, '--width': 36, '--lines': 3}
    for k in list(opt):
        if k in a:
            i = a.index(k); opt[k] = int(a[i + 1]); del a[i:i + 2]
    mc, wd, ln = opt['--max-chars'], opt['--width'], opt['--lines']
    if len(a) >= 4 and a[0] == 'extract':
        extract(a[1], a[2], a[3], a[5] if len(a) > 5 and a[4] == '--translated' else None)
    elif len(a) == 5 and a[0] == 'build':
        build(a[1], a[2], a[3], a[4], mc, wd, ln)
        if not verify(a[1], a[2], a[3], a[4], mc, wd, ln): sys.exit('VERIFY FAILED')
    else:
        sys.exit(__doc__)
