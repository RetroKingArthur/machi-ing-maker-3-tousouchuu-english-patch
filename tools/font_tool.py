"""Proportional spacing for the game's general text routine.

  apply  BOOT.BIN [--latin] [--custom FONT.pgf]
         patch in place; --latin switches to the PSP's Latin font and makes the fullwidth
         characters the game inserts ASCII; --custom embeds our own font and loads it instead

The game draws text from a PSP system font. Conversations advance each character by its real
width; every other screen (FUN_0886796c, 260 call sites) advances by a fixed 18-pixel cell,
which spreads Latin letters apart. Two changes, both inside existing functions:

1. FUN_0886796c: advance by the glyph's own advance (already on the stack from
   sceFontGetCharInfo, at sp+0x44) instead of the cell width.
2. FUN_08867250, the helper that centres and right-aligns a line: rewritten to measure the
   line by adding up real advances. The original (74 words) is replaced by 50; the remaining
   24 words are left as they were and are no longer reached.
See docs/FONT_INVESTIGATION.md for the analysis."""
import struct, sys

DELTA = -0x8803E4C
DRAW = [(0x08867A14, 0x8C630110, 0x8FA30044),      # lw v1,0x110(v1) -> lw v1,0x44(sp)   real advance (26.6 fixed point)
        (0x08867A18, 0x00031980, 0x00000000)]      # sll v1,v1,6     -> nop              already in 26.6
ALIGN_VA = 0x08867250
ALIGN_OLD_FIRST = [0x30C20002, 0x10400003, 0x00000000, 0x10000044, 0x00001021, 0x30C2000C]   # start of the original helper
ALIGN_NEW = [int(x, 16) for x in """
30C20002 1440002E 30C2000C 1040002C 00000000 27BDFFA0 AFBF005C AFB00058 AFB10054 AFB20050
AFB3004C 00808025 00A08825 00C09025 00009825 96250000 10A00010 2402000A 10A2000E 2402000D
10A2000C 8E020000 8C440004 0E23E54D 27A60010 14400005 8E030028 8FA20040 00031980 02629821
02639821 1000FFEF 26310002 00139983 96020010 00531023 32430004 10600004 8FBF005C 00021FC2
00431021 00021043 8FB00058 8FB10054 8FB20050 8FB3004C 03E00008 27BD0060 03E00008 00001025""".split()]

# --- Latin system font -------------------------------------------------------------------
# FUN_088683b8 asks sceFontFindOptimumFont for a 10-point font with language 1 (Japanese).
# Language 2 gives the Latin font, which has no fullwidth characters, so the two the game
# itself inserts into text are replaced by their ASCII forms wherever the code loads them:
#   ori   reg,zero,0xFF1A  (fullwidth colon)  -> 0x003A ':'   45 places (43 of them 0x007C, colon plus space: see COLON_SPACED)
#   addiu reg,zero,0x3000  (wide space)       -> 0x0020 ' '   25 places (23 stored into text, 2 padding in FUN_08868cac)
# Two other loads of 0x3000 (0x088469E0, 0x08847814) are numeric cases of a switch and are not touched.
# Four more fullwidth characters are loaded the same way and stored into text:
#   ori   reg,zero,0xFF05  (percent)        -> 0x0025 '%'   30 places
#   ori   reg,zero,0xFF0F  (slash)          -> 0x002F '/'    5 places
#   ori   reg,zero,0xFF1F  (question mark)  -> 0x003F '?'    2 places
#   addiu reg,zero,0x2192  (right arrow)    -> 0x0084        9 places (arrow glyph of our own font)
#   addiu reg,zero,0x56DE  (counter 'times') -> 0x0000 end of text, 1 place (after the chase count of the
#                                              escape results, 0x088C298C; the row label already says "Times")
#   addiu reg,zero,0x30FB  (middle dot)     -> 0x0020 ' '    1 place (between the staff and customer counts of the building popup, FUN_088dcfc8)
# One percent sign is stored as data instead: the wide string at 0x08926828 that FUN_088a7ae4
# copies for the popularity figure of the status panel.
DATA_CHARS = [(0x08926828, 0xFF05, 0x0025)]                  # (address of a u16, original, new)
FONT_REQUEST = (0x088683E0, 0x24020001, 0x24020002)          # li v0,1 -> li v0,2  (style.language)
NOT_CHARACTERS = {0x088469E0, 0x08847814}
CODE = (0x08804000, 0x08904000)
EXPECT = {'colon': 45, 'space': 25, 'percent': 30, 'slash': 5, 'question': 2, 'arrow': 9}
MORE = {(0x0D, 0xFF05): (0x0025, 'percent'), (0x0D, 0xFF0F): (0x002F, 'slash'),
        (0x0D, 0xFF1F): (0x003F, 'question'), (0x09, 0x2192): (0x0084, 'arrow'),
        (0x09, 0x30FB): (0x0020, 'middle dot'), (0x09, 0x56DE): (0x0000, 'counter')}

# --- Our own font ------------------------------------------------------------------------
# FUN_0886816c opens the font with sceFontOpen(lib, index, mode, &err). The executable also
# imports sceFontOpenUserMemory(lib, pointer, size, &err) (used only by an uncalled twin,
# FUN_08867f20). The single `jal sceFontOpen` is redirected through a 4-word stub that loads
# the pointer and size of an embedded PGF and jumps to sceFontOpenUserMemory; the delay slot
# of the original call (a3 = &err) still runs first.
# The font is stored over the old dialogue line tables, which nothing reads any more:
# 0x0890EBCC-0x08912220 (13,908 bytes). What follows that range is live data. The last 0x16A0
# bytes of the range hold added routines (code_tool.py, run after this tool).
FONT_AT = 0x0890EBCC
FONT_ROOM = 0x08912220 - FONT_AT
STUB_AT = 0x08867318                 # spare words left by the alignment-helper rewrite
OPEN_CALL = (0x088681BC, 0x0E23E549) # jal sceFontOpen (0x088F9524)
OPEN_USER_MEMORY = 0x088F952C

def custom_font(b, pgf, w):
    if len(pgf) > FONT_ROOM - 0x16A0: sys.exit('ERROR: font is %d bytes, room for %d; nothing written' % (len(pgf), FONT_ROOM))
    if pgf[4:8] != b'PGF0': sys.exit('ERROR: not a PGF file (no PGF0 signature); nothing written')
    stub = [0x3C050000 | (FONT_AT >> 16),            # lui  a1, hi(font)
            0x34A50000 | (FONT_AT & 0xFFFF),         # ori  a1, a1, lo(font)
            0x08000000 | (OPEN_USER_MEMORY >> 2),    # j    sceFontOpenUserMemory
            0x34060000 | len(pgf)]                   # ori  a2, zero, size      (delay slot)
    jal = 0x0C000000 | (STUB_AT >> 2)
    va, old = OPEN_CALL
    if w(va) not in (old, jal): sys.exit('ERROR: unexpected code at %#x: %08x' % (va, w(va)))
    b[FONT_AT + DELTA:FONT_AT + DELTA + FONT_ROOM] = pgf + bytes(FONT_ROOM - len(pgf))
    struct.pack_into('<4I', b, STUB_AT + DELTA, *stub)
    struct.pack_into('<I', b, va + DELTA, jal)
    return '; own font embedded (%d of %d bytes) and loaded from memory (5 code words)' % (len(pgf), FONT_ROOM)

def latin_sites(b):
    """[(address, new word, kind)] for every character constant to convert."""
    n = (CODE[1] - CODE[0]) // 4; ws = struct.unpack_from('<%dI' % n, b, CODE[0] + DELTA); out = []
    for i, w in enumerate(ws):
        op, rs, rt, imm = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xFFFF
        va = CODE[0] + 4 * i
        if rs or not rt: continue
        if op == 0x0D and imm in (0xFF1A, 0x003A, COLON_SPACED):
            if imm == 0xFF1A or _stored(ws, i, rt):
                new = COLON_SPACED if va not in TIME_COLONS else 0x003A
                out.append((va, (w & 0xFFFF0000) | new, 'colon', imm in (0x003A, COLON_SPACED)))
        elif op == 0x09 and imm == 0x3000 and va not in NOT_CHARACTERS:
            out.append((va, (w & 0xFFFF0000) | 0x0020, 'space', False))
        elif (op, imm) in MORE:
            out.append((va, (w & 0xFFFF0000) | MORE[op, imm][0], MORE[op, imm][1], False))
    return out

# A colon the game writes before a value (":" + number, or label + ":" + number) becomes 0x7C,
# which our font draws as a colon followed by 4 pixels of space, so the value does not touch it.
# Not the two colons inside the play-history time (h:mm:ss).
COLON_SPACED = 0x007C
TIME_COLONS = {0x088E1B68, 0x088E1B84}
def _stored(ws, i, rt):
    return any(x >> 26 == 0x29 and (x >> 16 & 31) == rt for x in ws[i + 1:i + 9])

if __name__ == '__main__':
    latin = '--latin' in sys.argv
    if latin: sys.argv.remove('--latin')
    custom = None
    if '--custom' in sys.argv:
        i = sys.argv.index('--custom'); custom = open(sys.argv[i + 1], 'rb').read(); del sys.argv[i:i + 2]
    if len(sys.argv) != 3 or sys.argv[1] != 'apply': sys.exit(__doc__)
    b = bytearray(open(sys.argv[2], 'rb').read()); bad = []
    w = lambda va: struct.unpack_from('<I', b, va + DELTA)[0]
    for va, old, new in DRAW:
        if w(va) not in (old, new): bad.append('unexpected code at %#x: %08x' % (va, w(va)))
    cur = [w(ALIGN_VA + 4 * i) for i in range(len(ALIGN_NEW))]
    if cur[:len(ALIGN_OLD_FIRST)] != ALIGN_OLD_FIRST and cur != ALIGN_NEW:
        bad.append('alignment helper at %#x is not the expected original' % ALIGN_VA)
    if bad:
        for x in bad: print('ERROR:', x)
        sys.exit('%d problem(s); nothing written' % len(bad))
    for va, old, new in DRAW: struct.pack_into('<I', b, va + DELTA, new)
    struct.pack_into('<%dI' % len(ALIGN_NEW), b, ALIGN_VA + DELTA, *ALIGN_NEW)
    msg = 'text spacing: proportional advance in the general routine (%d + %d code words)' % (len(DRAW), len(ALIGN_NEW))
    if latin:
        va, old, new = FONT_REQUEST
        if w(va) == old:                       # not yet applied: the constants must be exactly as expected
            sites = [x for x in latin_sites(b) if not x[3]]
            count = {k: sum(1 for x in sites if x[2] == k) for k in EXPECT}
            if count != EXPECT: sys.exit('ERROR: expected %r character constants, found %r; nothing written' % (EXPECT, count))
            for sva, word, kind, done in sites: struct.pack_into('<I', b, sva + DELTA, word)
            for dva, dold, dnew in DATA_CHARS:
                if struct.unpack_from('<H', b, dva + DELTA)[0] != dold: sys.exit('ERROR: unexpected character at %#x; nothing written' % dva)
                struct.pack_into('<H', b, dva + DELTA, dnew)
            struct.pack_into('<I', b, va + DELTA, new)
            msg += '; Latin font requested, %d stored character(s) and' % len(DATA_CHARS) + ' %d fullwidth character constants converted' % len(sites)
        elif w(va) == new: msg += '; Latin font already applied'
        else: sys.exit('ERROR: unexpected code at %#x: %08x' % (va, w(va)))
    if custom is not None: msg += custom_font(b, custom, w)
    open(sys.argv[2], 'wb').write(b)
    print(msg)
