"""System-dialog strings and settings (PSP message box, save-data screen, on-screen keyboard).

  extract  archive1.arc out.json          list the strings (UTF-8, fixed positions)
  apply    archive1.arc BOOT.BIN in.json  write "en" strings in place and switch the dialogs
                                          to English with X as the confirm button

The strings live in slot-26 entry 0x120 (0x810 bytes). Each is NUL-terminated and padded to
4 bytes with 0xFF. Code addresses them by position, so a translation must fit the original
space ("cap" bytes, UTF-8). Entries with "keep": true are identifiers and are never changed."""
import json, struct, sys

SLOT26 = 0x1E80000; ENTRY = 0x120
DELTA = -0x8803E4C
# (address, original word, new word): the 4th and 5th arguments of FUN_0885fcec at its four call sites
DIALOG_PATCH = [(site + d, old, new) for site in (0x0885F530, 0x0885F780, 0x0885F838, 0x0885FC28)
                for d, old, new in ((-4, 0x00003821, 0x24070001),      # move a3,zero -> li a3,1  (language: English)
                                    (4, 0x00004021, 0x24080001))]      # move t0,zero -> li t0,1  (X confirms)
# On-screen keyboard data, filled by FUN_0885f890 (the block is zeroed first, so the store of
# zero to +0x20 can be reused): input language 1 -> 2 (English), allowed characters 0xFF00
# (all Japanese sets) -> 0x000F (Latin digits, symbols, lower case, upper case).
DIALOG_PATCH += [(0x0885F8D8, 0xAE830008, 0x3403000F),    # sw v1,8(s4)      -> li v1,0xF
                 (0x0885F8DC, 0x3403FF00, 0xAE830010),    # li v1,0xFF00     -> sw v1,0x10(s4)
                 (0x0885F8E0, 0xAE830010, 0x24030002),    # sw v1,0x10(s4)   -> li v1,2
                 (0x0885F8F0, 0xAE800020, 0xAE830008)]    # sw zero,0x20(s4) -> sw v1,8(s4)
# HOME screen ("quit the game?", drawn by the PSP itself): sceImposeSetLanguageMode(0, 0) in
# FUN_0885e970 -> (1, 1), English with X as the confirm button.
DIALOG_PATCH += [(0x0885EA8C, 0x00002021, 0x24040001),    # move a0,zero -> li a0,1
                 (0x0885EA94, 0x00002821, 0x24050001)]    # move a1,zero -> li a1,1
# "Delete save data" in the game's menu (FUN_0886b10c) opened the PSP's delete screen in mode 7
# (LISTALLDELETE: every save on the memory stick, with no game name or name list filled in).
# It now opens it in mode 6 (LISTDELETE) with the same game name and name list (DAT00-DAT98)
# as the main game's load screen, so only this game's main saves are listed. No word is added:
#  - FUN_088669a8 (set operation) builds the DAT name list for operation 9 as well as 2 and 3;
#  - FUN_08866424 (fill the request): operation 9 runs operation 3's code (list load of DAT),
#    whose end now sets the mode from the operation number, (op >> 2) + 4: 3 -> 4, 9 -> 6;
#  - the "no space on the memory stick" path (FUN_088da0e0) must keep listing everything, so
#    it now passes operation 12, which is outside the table; the out-of-range branch goes to
#    the same three words and gets (12 >> 2) + 4 = 7 with nothing else filled in, as before.
SAVE_DELETE_PATCH = [
    (0x088669E4, 0x00000000, 0x24030003),    # nop                  -> li v1,3   (delay slot of the test for 4)
    (0x088669E8, 0x24030003, 0x10A30007),    # li v1,3              -> beq a1,v1,0x08866A08
    (0x088669EC, 0x10A30006, 0x24030002),    # beq a1,v1,0x08866A08 -> li v1,2
    (0x088669F0, 0x00000000, 0x10A30005),    # nop                  -> beq a1,v1,0x08866A08
    (0x088669F4, 0x24030002, 0x24030009),    # li v1,2              -> li v1,9   (0x088669F8 beq, 0x088669FC nop stay)
    (0x088FBD1C, 0x08866870, 0x0886651C),    # jump table, entry 9  -> operation 3's code
    (0x08866444, 0x1020010C, 0x10200109),    # operation >= 10: beq at,zero,0x08866878 -> 0x0886686C
    (0x08866550, 0x100000C9, 0x100000C6),    # end of operation 3: b 0x08866878 -> b 0x0886686C
    (0x08866554, 0x00000000, 0x8E020004),    # nop                  -> lw v0,4(s0)   (operation number)
    (0x0886686C, 0x00000000, 0x00021082),    # nop                  -> srl v0,v0,2   (also the delay slot ending operation 8: harmless)
    (0x08866870, 0x24020007, 0x24420004),    # li v0,7              -> addiu v0,v0,4 (0x08866874 sw v0,0x44(s0) stays)
    (0x088DA12C, 0x24050009, 0x2405000C)]    # no-space path: li a1,9 -> li a1,12
DIALOG_PATCH += SAVE_DELETE_PATCH
KEEP = {'ULJS00242', 'SYS00', 'DAT00', 'RFM00', 'MM3.BIN', 'DAT', 'RFM'}

# The autosave notice is opened by the boot overlay (archive slot 133, loaded with its header at
# 0x08935F80): li a1,1 / li a2,0x198 / jal FUN_0885f4d4 / li a3,0xA1. Options 0xA1 = text sound
# + OK button (0x20) + cancel disabled (0x80), which draws an "OK" box and an Enter-only legend.
# 0x01 leaves a plain notice closed with the back button, the usual look in Western releases.
# The overlay's follow-up routine (0x08938010) only waits for the dialog to close; it never
# reads which button was pressed.
NOTICE_PATCH = (0x296C, 0x240700A1, 0x24070001)      # archive offset (address 0x089380EC), old, new

def strings(arc):
    o, s = struct.unpack_from('<II', arc, SLOT26 + ENTRY); b = arc[o:o + s]
    out = []; p = 0
    while p < s:
        if b[p] in (0, 0xFF): p += 1; continue
        q = b.index(b'\0', p) if b'\0' in b[p:] else s
        out.append([p, b[p:q].decode('utf-8')]); p = q
    for i, (p, t) in enumerate(out):                     # capacity: up to the next string, minus the NUL
        nxt = out[i + 1][0] if i + 1 < len(out) else s
        out[i] = dict(off=p, cap=nxt - p - 1, jp=t, en='', **({'keep': True} if t in KEEP else {}))
    return o, s, out

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'extract':
        _, _, st = strings(open(a[1], 'rb').read())
        json.dump(st, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote %d strings to %s' % (len(st), a[2]))
    elif len(a) == 4 and a[0] == 'apply':
        arc = bytearray(open(a[1], 'rb').read()); boot = bytearray(open(a[2], 'rb').read())
        o, s, st = strings(arc); cur = {x['off']: x for x in st}; n = 0; bad = []
        for item in json.load(open(a[3], encoding='utf-8')):
            en = item.get('en')
            if not en or item.get('keep'): continue
            c = cur.get(item['off'])
            if c is None: bad.append('no string at offset %#x' % item['off']); continue
            raw = en.encode('utf-8')
            if len(raw) > c['cap']: bad.append('%#x: %d bytes, space for %d: %r' % (item['off'], len(raw), c['cap'], en[:30])); continue
            arc[o + c['off']:o + c['off'] + c['cap'] + 1] = raw + b'\0' + b'\xFF' * (c['cap'] - len(raw)); n += 1
        for va, old, new in DIALOG_PATCH:
            w = struct.unpack_from('<I', boot, va + DELTA)[0]
            if w not in (old, new): bad.append('unexpected code at %#x: %08x' % (va, w))
        if bad:
            for x in bad: print('ERROR:', x)
            sys.exit('%d problem(s); nothing written' % len(bad))
        for va, old, new in DIALOG_PATCH: struct.pack_into('<I', boot, va + DELTA, new)
        at, was, now = NOTICE_PATCH; cur_word = struct.unpack_from('<I', arc, at)[0]
        if cur_word not in (was, now): sys.exit('ERROR: unexpected code at archive offset %#x: %08x; nothing written' % (at, cur_word))
        struct.pack_into('<I', arc, at, now)
        open(a[1], 'wb').write(arc); open(a[2], 'wb').write(boot)
        print('applied %d system strings; dialogs and keyboard set to English, X confirms, delete screen lists this game only (%d words); autosave notice without OK button (1 overlay word)' % (n, len(DIALOG_PATCH)))
    else:
        sys.exit(__doc__)
