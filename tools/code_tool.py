"""Small routines added to the game: the stretching speaker-name pill and the date text.

  apply  BOOT.BIN      (run after font_tool.py, which clears the area the routines live in)

They are stored in the unused tail of the embedded-font area (see font_tool.py), the last
0x16A0 bytes before 0x08912220; nothing else changes size or moves.

1. Speaker-name plate of the dialogue box: longer for long names, drawn as two pieces.

The plate: sprite 7 of the dialogue box is the light-blue body with its rounded left end; the
rounded right end is part of each relationship-tag sprite (8, 9, 10), drawn on top of the name.
The body's model is a rounded end 13 wide followed by a straight part 64 wide (x -33, -20, 44 in
the model), 77 in all, at x=90; a tag is 78 wide centred on x=170 and its left edge overlaps the
body. That leaves about 68 pixels for the name, enough for 11 letters (5.9 pixels each on
average); a romanised "family given" name is often longer and ran under the tag.
Scaling the body stretches its rounded end as well, which looks wrong, so the body is drawn
twice when a name needs more room:

  - first stretched, as the plate's middle: its own (stretched) rounded end lies under the
    second copy and cannot be seen;
  - then at normal size at the plate's left, on top: this copy gives the rounded end, exactly as
    in the original, and covers the start of the stretched one.

A routine runs just before the name text is written (in FUN_088b4940, residents, and
FUN_088b47ec, the boss). From the number of characters n in the name:

  extra = clamp((n * 24 - 266) / 4, 0, 50)     pixels beyond what the plate holds
  left  = min(extra, 20)                       the plate grows to the left first, as far as the box's edge,
  right = extra - left                         and beyond that to the right
  stretched copy: x scale s = (64 + extra) / 77,  x = 134 + right - 44 * s   (right edge moves by `right`,
                  its rounded end starts 13 right of the plate's left end); its transform matrix is
                  built by the game's own FUN_0889e308 and saved in a buffer
  normal copy:    x scale 1,  x = 90 - left        (this is what the sprite itself is left as)
  name:  x = 99.75 + (right - left) / 2            (centred between the plate's left end and the tag)
  tags:  x = 170 + right                           (at most 30, which stops short of the Affinity label)

and `extra` is kept as a flag. In the box's draw routine FUN_088b5b78, the instruction that hands
each sprite's matrix to the model drawing code goes through a second routine: for sprite 7, when
the flag is set, it first draws the sprite with the saved matrix, then lets the normal draw
follow. Nothing in the game's data is changed. With extra = 0 the plate is drawn once, where the
game put it. Names of up to 19 letters fit; longer ones (under 1 in 100) run slightly under the
tag's end. Sprite object i is at box + 0x30 + i * 0x170; x at +0x130, x scale at +0x150, matrix
at +0x80 (16 words).

2. Date on the status panel: "Y01/M04" and the season icon, as one text.
The clock has no day counter: every midnight adds one to a month counter (0-11, clock + 0xB),
season = month / 3 (clock + 0x10), year at clock + 0xC (1-99). The panel showed the year as a
number object and the season as a one-character text. The three calls that fetched the season
string (panel set-up FUN_088a827c, a refresh at 0x088A7A60, the update FUN_088a7d1c) go through
a routine that writes 'Y', two year digits, '/', 'M', two month digits (counter + 1) and the
season's character (the icon) into a buffer and returns that. FUN_088a7d1c rewrote the text when
the season changed (flag 0x40); it now does so when the day changes as well (0x10). lay_tool.py
moves the old year number off the screen and places the text; the old label string is a space.

3. Points on the Select Building screen.
The list of buildings shows what each one costs, but the player's points are only on the status
panel, which that screen covers. A text "Balance: N" and the points coin is added at the bottom left. It is a text
object of the game's own kind (0x90 bytes, 256x32) that lives in the patch's area, pixel buffer
included, so nothing is taken from the game's memory pool. Two calls in the screen's code go
through added routines, each of which first does what the call did:
  - set-up (FUN_088a5328, the colour call for the screen's title text): fill in the object as
    the game's text constructor FUN_08867c90 would, with the screen's font, then scale, position
    and colour it with the game's own functions;
  - drawing (FUN_088a5830, the call that draws the title text): read the points from the status
    panel (interface element 10, its clock object at +0x304, points at +0x2C); if they differ
    from the number the text shows, write the new number (six places) after "Balance:", then the coin, and render the text
    again; then draw the text. Checking every frame keeps it right however the screen was
    reached (it is not rebuilt when the player comes back from placing a building)."""
import struct, sys
DELTA = -0x08803E4C
FONT_AT, FONT_END, FONT_STUB = 0x0890EBCC, 0x08912220, 0x08867318
CAVE = FONT_END - 0x240                       # name routine, up to 126 words
# Copy a UTF-16 string, terminator included (v0 = from, a1 = to). Called by the three places
# lay_tool.py patches so the Tousouchuu Map Select shows "7 min", not one character of the unit.
# 7 words at CAVE - 28 = 0x08911FC4, the end of the draw-routine area.
UNIT_COPY = [0x94430000,        # lhu   v1,0(v0)
             0x24420002,        # addiu v0,v0,2
             0xA4A30000,        # sh    v1,0(a1)
             0x1460FFFC,        # bnez  v1,-4
             0x24A50002,        # addiu a1,a1,2      (delay slot)
             0x03E00008,        # jr    ra
             0x00000000]        # nop
DRAW_AT = FONT_END - 0x340                    # draw routine, up to 57 words (lay_tool.py keeps a 7-word routine in the last 7 of the 64)
ALT, FLAG = FONT_END - 0x50, FONT_END - 0x08  # saved matrix (16 words); extra (0 = plate drawn once)
assert ALT % 16 == 0     # the model drawing code loads the matrix with 16-byte-aligned vector instructions; a real PSP
                         # freezes on an unaligned address (PPSSPP does not mind), which is what 0x089121D8 did
DRAW_HOOK = (0x088B5EF0, 0xAC47166C)          # sw a3,0x166c(v0): the matrix pointer for the model drawing code
DRAW_A, DRAW_B = 0x0883A3F4, 0x0883ACE0       # the two model drawing routines (a0 sprite, a1 list, a2 0x11640)
SET_POS, REBUILD = 0x08867054, 0x0889E308     # text position (f12 x, f13 y, f14 0, a0 text); sprite transform (a0 box, a1 sprite)
PILL_X, TEXT_X, ROW_Y, TAG_X, MAX_EXTRA, MAX_LEFT = 90.0, 99.75, 184.0, 170.0, 50, 20
END_W, MID_W, MID_RIGHT = 13.0, 64.0, 44.0     # the body model: rounded end, straight part, x of its right edge
OBJ = lambda i: 0x30 + i * 0x170
ZERO, V0, V1, A0, A1, A2, A3, T0, T1, S0, S1, S2, S3, S5, SP, RA = 0, 2, 3, 4, 5, 6, 7, 8, 9, 16, 17, 18, 19, 21, 29, 31

def f32(x): return struct.unpack('<I', struct.pack('<f', x))[0]
def lif(reg, x):                                   # load a float's bits into an integer register
    v = f32(x); return [0x3C000000 | reg << 16 | v >> 16] + ([0x34000000 | reg << 21 | reg << 16 | v & 0xFFFF] if v & 0xFFFF else [])
addiu = lambda rt, rs, imm: 0x24000000 | rs << 21 | rt << 16 | imm & 0xFFFF
move = lambda rd, rs: 0x00000021 | rs << 21 | rd << 11                      # addu rd,rs,zero
subu = lambda rd, rs, rt: 0x00000023 | rs << 21 | rt << 16 | rd << 11
sll = lambda rd, rt, n: rt << 16 | rd << 11 | n << 6
srl = lambda rd, rt, n: rt << 16 | rd << 11 | n << 6 | 2
sra = lambda rd, rt, n: rt << 16 | rd << 11 | n << 6 | 3
slti = lambda rt, rs, imm: 0x28000000 | rs << 21 | rt << 16 | imm & 0xFFFF
sw = lambda rt, off, base: 0xAC000000 | base << 21 | rt << 16 | off
lw = lambda rt, off, base: 0x8C000000 | base << 21 | rt << 16 | off
swc1 = lambda ft, off, base: 0xE4000000 | base << 21 | ft << 16 | off
mtc1 = lambda rt, fs: 0x44800000 | rt << 16 | fs << 11
cvt_s_w = lambda fd, fs: 0x46800020 | fs << 11 | fd << 6
mul_s = lambda fd, fs, ft: 0x46000002 | ft << 16 | fs << 11 | fd << 6
add_s = lambda fd, fs, ft: 0x46000000 | ft << 16 | fs << 11 | fd << 6
sub_s = lambda fd, fs, ft: 0x46000001 | ft << 16 | fs << 11 | fd << 6
lui = lambda rt, imm: 0x3C000000 | rt << 16 | imm & 0xFFFF
ori = lambda rt, rs, imm: 0x34000000 | rs << 21 | rt << 16 | imm & 0xFFFF
la = lambda rt, addr: [lui(rt, addr >> 16), ori(rt, rt, addr & 0xFFFF)]
lbu = lambda rt, off, base: 0x90000000 | base << 21 | rt << 16 | off
sh = lambda rt, off, base: 0xA4000000 | base << 21 | rt << 16 | off
sb = lambda rt, off, base: 0xA0000000 | base << 21 | rt << 16 | off
jal = lambda t: 0x0C000000 | t >> 2
j = lambda t: 0x08000000 | t >> 2
bgtz = lambda rs, words: 0x1C000000 | rs << 21 | words & 0xFFFF            # offset in words from the delay slot: 2 skips the one instruction after it
bnez = lambda rs, words: 0x14000000 | rs << 21 | words & 0xFFFF
JR_RA, NOP = 0x03E00008, 0

def routine():
    T2, T3, T4, T5, T6, T7 = 10, 11, 12, 13, 14, 15
    boss = [move(A2, S2), subu(V0, V0, SP), 0, srl(V0, V0, 1)]   # entry for the boss: box in s2; word 2 = j common
    name = [subu(V0, V0, SP), srl(V0, V0, 1), move(A2, S5)]      # entry for residents: v0 arrives as sp + 2n
    body = OBJ(7)
    c = [addiu(SP, SP, -32), sw(RA, 0, SP), sw(S0, 4, SP), sw(A1, 8, SP), move(S0, A2),
         sll(T0, V0, 5), sll(T1, V0, 3), subu(T0, T0, T1),                               # n * 24
         addiu(T0, T0, -266),
         bgtz(T0, 2), NOP, move(T0, ZERO),
         sra(T0, T0, 2),
         slti(T1, T0, MAX_EXTRA + 1), bnez(T1, 2), NOP, addiu(T0, ZERO, MAX_EXTRA),      # t0 = extra
         move(T2, T0), slti(T1, T0, MAX_LEFT + 1), bnez(T1, 2), NOP, addiu(T2, ZERO, MAX_LEFT),   # t2 = left
         subu(T3, T0, T2), subu(T4, T3, T2),                                             # t3 = right, t4 = right - left
         sw(T2, 12, SP), sw(T3, 16, SP), sw(T4, 20, SP)]
    c += la(T5, FLAG) + [sw(T0, 0, T5)]
    # the stretched copy: scale (64 + extra) / 77, x = 134 + right - 44 * scale
    c += [mtc1(T0, 0), cvt_s_w(0, 0), mtc1(T3, 4), cvt_s_w(4, 4)]
    c += lif(T1, 1.0 / (END_W + MID_W)) + [mtc1(T1, 1), mul_s(1, 0, 1)] + lif(T1, MID_W / (END_W + MID_W)) + [mtc1(T1, 3), add_s(1, 1, 3),
          swc1(1, body + 0x150, S0)]
    c += lif(T1, MID_RIGHT) + [mtc1(T1, 3), mul_s(3, 1, 3)] + lif(T1, PILL_X + MID_RIGHT) + [mtc1(T1, 5), add_s(5, 5, 4), sub_s(3, 5, 3),
          swc1(3, body + 0x130, S0)]
    c += [move(A0, S0), jal(REBUILD), addiu(A1, S0, body)]
    c += [addiu(T1, S0, body + 0x80)] + la(T5, ALT) + [addiu(T6, ZERO, 16),
          lw(T7, 0, T1), sw(T7, 0, T5), addiu(T1, T1, 4), addiu(T5, T5, 4), addiu(T6, T6, -1), bnez(T6, -6), NOP]   # save its matrix
    # the normal copy, which is what the sprite stays as: scale 1, x = 90 - left
    c += [lui(T1, 0x3F80), sw(T1, body + 0x150, S0), lw(T2, 12, SP), mtc1(T2, 0), cvt_s_w(0, 0)]
    c += lif(T1, PILL_X) + [mtc1(T1, 1), sub_s(1, 1, 0), swc1(1, body + 0x130, S0)]
    # tags: x = 170 + right
    c += [lw(T3, 16, SP), mtc1(T3, 4), cvt_s_w(4, 4)] + lif(T1, TAG_X) + [mtc1(T1, 3), add_s(3, 3, 4)] + [swc1(3, OBJ(i) + 0x130, S0) for i in (8, 9, 10)]
    # name text: x = 99.75 + (right - left) / 2
    c += [lw(T4, 20, SP), mtc1(T4, 2), cvt_s_w(2, 2)] + lif(T1, 0.5) + [mtc1(T1, 3), mul_s(2, 2, 3)]
    c += lif(T1, TEXT_X) + [mtc1(T1, 12), add_s(12, 12, 2)] + lif(T1, ROW_Y) + [mtc1(T1, 13), mtc1(ZERO, 14),
          jal(SET_POS), lw(A0, 0x12E0, S0)]
    for i in (7, 8, 9, 10): c += [move(A0, S0), jal(REBUILD), addiu(A1, S0, OBJ(i))]
    c += [lw(A0, 0x12E0, S0), lw(A1, 8, SP), lw(RA, 0, SP), lw(S0, 4, SP), JR_RA, addiu(SP, SP, 32)]
    boss_at, name_at = CAVE, CAVE + 4 * len(boss); common_at = name_at + 4 * len(name)
    boss[2] = j(common_at)
    return boss + name + c, boss_at, name_at

beq = lambda rs, rt, label: ('b', 0x10000000 | rs << 21 | rt << 16, label)     # branches to a label, for link()
bne = lambda rs, rt, label: ('b', 0x14000000 | rs << 21 | rt << 16, label)

def link(prog):
    """Words of a routine written as instructions, label strings and (branch, label) pairs."""
    at = {}; n = 0
    for x in prog:
        if isinstance(x, str): at[x] = n
        else: n += 1
    out = []
    for x in prog:
        if isinstance(x, str): continue
        if isinstance(x, tuple): x = x[1] | (at[x[2]] - (len(out) + 1)) & 0xFFFF
        out.append(x)
    return out

def draw_routine():
    """Called in place of `sw a3,0x166c(v0)` in the box's draw loop (its delay slot, `sb t0,0x175a(v0)`,
    has run). There: s3 box, s1 pointer into the list of sprites to draw, s0 the display list (the
    sprite's two colour words are at 0 and 4), a0 sprite, a1 s0 + 8, a2 1, a3 sprite + 0x80,
    t0 the byte for 0x1175a, v0 0x10000, v1 0x80010000. All of these are as they were on return."""
    prog = [sw(A3, 0x166C, V0),                              # the replaced instruction
            addiu(T1, S3, OBJ(7)), bne(A0, T1, 'out'), NOP,  # only the plate's body
            *la(T1, FLAG), lw(T1, 0, T1), beq(T1, ZERO, 'out'), NOP,   # only when it has grown
            addiu(SP, SP, -16), sw(RA, 0, SP),
            *la(T1, ALT), sw(T1, 0x166C, V0), sh(A2, 0x1758, V0),      # draw with the saved matrix
            lw(T1, 0x30, A0), beq(T1, V1, 'a'), ori(A2, V0, 0x1640),
            jal(DRAW_B), NOP, beq(ZERO, ZERO, 'drawn'), NOP,
            'a', jal(DRAW_A), NOP,
            'drawn',                                          # v0 = end of what was written
            lw(T1, 0, S0), sw(T1, 0, V0), lw(T1, 4, S0), sw(T1, 4, V0),   # the colour words again
            addiu(A1, V0, 8),
            lw(A0, 0, S1), lui(V0, 1), lbu(T0, 0x128, A0), addiu(A3, A0, 0x80),
            sh(ZERO, 0x1758, V0), sw(A3, 0x166C, V0), sb(T0, 0x175A, V0),
            lui(V1, 0x8001), addiu(A2, ZERO, 1),
            lw(RA, 0, SP), addiu(SP, SP, 16),
            'out', JR_RA, NOP]
    return link(prog)

# --- long choice lists ------------------------------------------------------------------------
# A list of four or more choices (the Boss's help topics) is written into the box's second text
# with FUN_08867be0, which sets the text but not its alignment flags (text + 0x80); the drawing
# routine then reads those flags at every line break. Nothing ever sets them for this text, so
# they are whatever the memory held: zero in PPSSPP (all lines at the left), something else on a
# real PSP, where every line after the first came out centred and cut off. The call goes through
# four words placed after the draw routine, which clear the flags first.
LIST_CALL = (0x088B4ECC, 0x0C000000 | 0x08867BE0 >> 2)       # jal FUN_08867be0 (a0 = text, set in its delay slot; a1 = string)
def list_stub():
    import os
    test = int(os.environ.get('MM3T_LIST_FLAGS', '0'))       # test builds only: a value to store instead of zero
    head = [lw(V0, 0x12E0, S0)] + ([addiu(T0, ZERO, test), sw(T0, 0x110, V0)] if test else [sw(ZERO, 0x110, V0)])
    return head + [j(0x08867BE0), addiu(A0, V0, 0x90)]

# --- points on the Select Building screen -----------------------------------------------------
PTS_CODE = FONT_END - 0x5E0                    # two routines, up to 120 words
PTS_TEXT = FONT_END - 0x610                    # "Balance:", six places for the number, the coin; UTF-16
PTS_OBJ = FONT_END - 0x6A0                     # the text object, 0x90 bytes
PTS_PIX = FONT_END - 0x16A0                    # its pixel buffer, 256 x 32 at 4 bits = 0x1000 bytes
PTS_LABEL, PTS_DIGITS = 'Balance|', 6          # '|' is the font's colon with a space after it; points stop at 999999
PTS_BLANK = 0x88                               # a space as wide as a digit: the line keeps its width, the coin never moves
PTS_COIN = 0x87                                # the points coin with a little space before it
PTS_X, PTS_Y, PTS_SX, PTS_SY = 84.0, 263.0, 3.6, 1.0     # drawn 144 x 18, so the text starts at x = 12
MEMSET, TEXT_COLOUR, TEXT_SCALE, TEXT_CLEAR, TEXT_SET, TEXT_RENDER, TEXT_DRAW = 0x088228E0, 0x08866FFC, 0x08867044, 0x088670F8, 0x08867BE0, 0x0886796C, 0x088674B0
NUMBER, ELEMENT = 0x08868CAC, 0x0889DBB8       # (buffer, n, digits, 0 = spaces in front); (interface, id) -> element

xori = lambda rt, rs, imm: 0x38000000 | rs << 21 | rt << 16 | imm
def points_routines():
    T2, T3 = 10, 11
    digits = PTS_TEXT + 2 * len(PTS_LABEL); last = PTS_TEXT + 0x28          # last: the points the text shows now
    create = [addiu(SP, SP, -16), sw(RA, 0, SP), sw(S0, 4, SP),
              jal(TEXT_COLOUR), NOP,                                   # what the replaced call did
              *la(S0, PTS_OBJ), move(A0, S0), addiu(A1, ZERO, 0), jal(MEMSET), addiu(A2, ZERO, 0x90),
              lw(T0, 0xA0, S5), sw(T0, 0, S0),                          # the screen's font
              addiu(T0, ZERO, 256), sh(T0, 0x10, S0), addiu(T0, ZERO, 32), sh(T0, 0x12, S0), addiu(T0, ZERO, 128), sh(T0, 0x14, S0),
              *la(T0, PTS_PIX), sw(T0, 0x18, S0),
              lui(T0, 0x3F80), sw(T0, 0x5C, S0), sw(T0, 0x70, S0), sw(T0, 0x74, S0), sw(T0, 0x78, S0),
              addiu(T0, ZERO, -1), sw(T0, 0x40, S0),
              *la(T0, last), lui(T1, 0x8000), sw(T1, 0, T0),            # no number shown yet
              *lif(T0, PTS_SX), mtc1(T0, 12), *lif(T0, PTS_SY), mtc1(T0, 13), lui(T0, 0x3F80), mtc1(T0, 14), jal(TEXT_SCALE), move(A0, S0),
              *lif(T0, PTS_X), mtc1(T0, 12), *lif(T0, PTS_Y), mtc1(T0, 13), mtc1(ZERO, 14), jal(SET_POS), move(A0, S0),
              move(A0, S0), jal(TEXT_COLOUR), addiu(A1, ZERO, -1),
              lw(RA, 0, SP), lw(S0, 4, SP), JR_RA, addiu(SP, SP, 16)]
    draw = [addiu(SP, SP, -16), sw(RA, 0, SP), sw(S0, 4, SP), sw(S1, 8, SP),
            jal(TEXT_DRAW), NOP,                                        # what the replaced call did
            move(S1, V0),                                               # the display list so far
            *la(S0, PTS_OBJ), lw(T0, 0x18, S0), beq(T0, ZERO, 'out'), NOP,   # not set up yet: nothing to draw
            lw(A0, 4, S2), jal(ELEMENT), addiu(A1, ZERO, 10),           # the status panel
            beq(V0, ZERO, 'draw'), NOP, lw(T0, 0x304, V0), beq(T0, ZERO, 'draw'), NOP,
            lw(A1, 0x2C, T0),                                           # the points now
            *la(T2, last), lw(T3, 0, T2), beq(A1, T3, 'draw'), NOP,     # unchanged: the text is already right
            sw(A1, 0, T2),
            *la(A0, digits), addiu(A2, ZERO, PTS_DIGITS), jal(NUMBER), addiu(A3, ZERO, 0),      # six places, spaces in front
            *la(T0, digits), addiu(T1, ZERO, PTS_COIN), sh(T1, 2 * PTS_DIGITS, T0),             # the coin (the end of text after it is already there)
            'pad', lhu(T1, 0, T0), xori(T1, T1, 0x20), bne(T1, ZERO, 'padded'), addiu(T1, ZERO, PTS_BLANK),   # each space in front of the number
            sh(T1, 0, T0), beq(ZERO, ZERO, 'pad'), addiu(T0, T0, 2), 'padded',                  # becomes a blank as wide as a digit
            jal(TEXT_CLEAR), move(A0, S0),
            move(A0, S0), *la(A1, PTS_TEXT), jal(TEXT_SET), NOP,
            move(A0, S0), jal(TEXT_RENDER), addiu(A1, ZERO, 1),
            'draw', move(A0, S0), jal(TEXT_DRAW), move(A1, S1),
            move(S1, V0),
            'out', move(V0, S1), lw(RA, 0, SP), lw(S0, 4, SP), lw(S1, 8, SP), JR_RA, addiu(SP, SP, 16)]
    create, draw = link(create), link(draw)
    at_create = PTS_CODE; at_draw = at_create + 4 * len(create)
    hooks = [(0x088A57C4, 0x0E219BFF, jal(at_create), 'build menu set-up: colour of the title text'),
             (0x088A5C34, 0x0E219D2C, jal(at_draw), 'build menu drawing: draw the title text')]
    return create + draw, hooks

# (address, original word, hook): `lw a0,0x12e0(box)` before the name text is written; the delay slot (a1 = text) is kept
def hooks(boss_at, name_at):
    return [(0x088B4868, 0x8E4412E0, jal(boss_at), 'boss name'), (0x088B4A60, 0x8EA412E0, jal(name_at), 'resident name')]

# --- date text ----------------------------------------------------------------------------
MONTH_AT = FONT_END - 0x400                    # 48 words: routine, then a 9-character buffer
MONTH_BUF = MONTH_AT + 0xA8
GET_STRING = 0x0889DC24                        # (a0 strings, a1 offset) -> wide string
T2, T3, T4, T5, T6 = 10, 11, 12, 13, 14
lhu = lambda rt, off, base: 0x94000000 | base << 21 | rt << 16 | off
lbu = lambda rt, off, base: 0x90000000 | base << 21 | rt << 16 | off
sh = lambda rt, off, base: 0xA4000000 | base << 21 | rt << 16 | off
li = lambda rt, imm: addiu(rt, ZERO, imm)
div = lambda rs, rt: 0x0000001A | rs << 21 | rt << 16
mflo = lambda rd: 0x00000012 | rd << 11
mfhi = lambda rd: 0x00000010 | rd << 11

def month_routine():                           # called in place of GET_STRING, with a0 = panel (see MONTH_HOOKS)
    def two_digits(off):                       # t0 = value 0-99 -> two characters at off, off + 2
        return [div(T0, T3), mflo(T5), mfhi(T6), addiu(T5, T5, 0x30), sh(T5, off, T1), addiu(T6, T6, 0x30), sh(T6, off + 2, T1)]
    code = [addiu(SP, SP, -16), sw(RA, 0, SP),
            lw(T0, 0x304, A0), sw(T0, 4, SP),                           # the clock object
            jal(GET_STRING), lw(A0, 4, A0),                             # a0 = strings, as the replaced delay slots did
            lhu(T4, 0, V0),                                             # the season icon character
            0x3C000000 | T1 << 16 | MONTH_BUF >> 16, 0x34000000 | T1 << 21 | T1 << 16 | MONTH_BUF & 0xFFFF,
            lw(T2, 4, SP), li(T3, 10),
            li(T0, ord('Y')), sh(T0, 0, T1),
            lw(T0, 0xC, T2)] + two_digits(2) + [                        # year, 1-99
            li(T0, ord('/')), sh(T0, 6, T1), li(T0, ord('M')), sh(T0, 8, T1),
            lbu(T0, 0xB, T2), addiu(T0, T0, 1)] + two_digits(10) + [    # month counter 0-11 -> 1-12
            sh(T4, 14, T1), sh(ZERO, 16, T1),
            move(V0, T1), lw(RA, 0, SP), JR_RA, addiu(SP, SP, 16)]
    assert MONTH_AT + 4 * len(code) <= MONTH_BUF and MONTH_BUF + 18 <= DRAW_AT
    return code

# The season text is written in three places (panel set-up, a refresh, and the per-frame update).
# Each `jal GET_STRING` goes to the routine, and its delay slot, which loaded the strings object
# from the panel, now passes the panel itself in a0.
S1 = 17
MONTH_HOOKS = [(0x088A7DC4, 0x30420040, 0x30420050, 'update: season text also rewritten when the day changes')]
for site, slot_old, slot_new in ((0x088A7A94, 0x8C840004, NOP),            # lw a0,4(a0) -> nop (a0 is the panel)
                                 (0x088A7DF4, 0x8E440004, move(A0, S2)),   # lw a0,4(s2) -> move a0,s2
                                 (0x088A82C8, 0x8E240004, move(A0, S1))):  # lw a0,4(s1) -> move a0,s1
    MONTH_HOOKS += [(site, 0x0E227709, 0x0C000000 | MONTH_AT >> 2, 'season text: string built by the month routine'),
                    (site + 4, slot_old, slot_new, 'season text: panel passed in a0')]

if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'apply': sys.exit(__doc__)
    b = bytearray(open(sys.argv[2], 'rb').read())
    w = lambda va: struct.unpack_from('<I', b, va + DELTA)[0]
    code, boss_at, name_at = routine(); draw = draw_routine()
    if CAVE + 4 * len(code) > ALT: sys.exit('ERROR: name routine is %d words, room for %d; nothing written' % (len(code), (ALT - CAVE) // 4))
    stub = list_stub(); LIST_AT = DRAW_AT + 4 * len(draw)
    if LIST_AT + 4 * len(stub) > CAVE - 28: sys.exit('ERROR: draw routine and list stub are %d words, room for %d; nothing written' % (len(draw) + len(stub), (CAVE - 28 - DRAW_AT) // 4))
    size_word = w(FONT_STUB + 12)                       # ori a2,zero,size of the embedded font (font_tool.py)
    if size_word >> 16 != 0x3406: sys.exit('ERROR: no embedded font found; run font_tool.py with --custom first; nothing written')
    if FONT_AT + (size_word & 0xFFFF) > MONTH_AT: sys.exit('ERROR: the font reaches into the routine area; nothing written')
    patches = hooks(boss_at, name_at) + [(DRAW_HOOK[0], DRAW_HOOK[1], jal(DRAW_AT), 'draw loop: matrix pointer'),
                                         (LIST_CALL[0], LIST_CALL[1], jal(LIST_AT), 'long choice list: alignment flags cleared')]
    for at, words in ((CAVE, code), (DRAW_AT, draw), (LIST_AT, stub)):
        cur = [w(at + 4 * i) for i in range(len(words))]
        if any(cur) and cur != words: sys.exit('ERROR: routine area at %#x is not empty; nothing written' % at)
    if any(w(a) for a in range(ALT, FONT_END, 4)): sys.exit('ERROR: data area at %#x is not empty; nothing written' % ALT)
    for va, old, new, what in patches:
        if w(va) not in (old, new): sys.exit('ERROR: unexpected code at %#x: %08x (%s); nothing written' % (va, w(va), what))
    struct.pack_into('<%dI' % len(code), b, CAVE + DELTA, *code)
    struct.pack_into('<%dI' % len(draw), b, DRAW_AT + DELTA, *draw)
    struct.pack_into('<%dI' % len(stub), b, LIST_AT + DELTA, *stub)
    struct.pack_into('<%dI' % len(UNIT_COPY), b, CAVE - 28 + DELTA, *UNIT_COPY)
    for va, old, new, what in patches: struct.pack_into('<I', b, va + DELTA, new)
    open(sys.argv[2], 'wb').write(b)
    pts, pts_hooks = points_routines(); label = PTS_LABEL.encode('utf-16-le')
    if PTS_CODE + 4 * len(pts) > MONTH_AT: sys.exit('ERROR: points routines are %d words, room for %d; nothing written' % (len(pts), (MONTH_AT - PTS_CODE) // 4))
    if FONT_AT + (size_word & 0xFFFF) > PTS_PIX: sys.exit('ERROR: the font reaches into the points text area; nothing written')
    cur = [w(PTS_CODE + 4 * i) for i in range(len(pts))]
    if any(cur) and cur != pts: sys.exit('ERROR: routine area at %#x is not empty; nothing written' % PTS_CODE)
    for va, old, new, what in pts_hooks:
        if w(va) not in (old, new): sys.exit('ERROR: unexpected code at %#x: %08x (%s); nothing written' % (va, w(va), what))
    struct.pack_into('<%dI' % len(pts), b, PTS_CODE + DELTA, *pts)
    b[PTS_TEXT + DELTA:PTS_TEXT + DELTA + len(label)] = label
    for va, old, new, what in pts_hooks: struct.pack_into('<I', b, va + DELTA, new)
    m = month_routine()
    cur = [w(MONTH_AT + 4 * i) for i in range(len(m))]
    if any(cur) and cur != m: sys.exit('ERROR: routine area at %#x is not empty; nothing written' % MONTH_AT)
    for va, old, new, what in MONTH_HOOKS:
        if w(va) not in (old, new): sys.exit('ERROR: unexpected code at %#x: %08x (%s); nothing written' % (va, w(va), what))
    struct.pack_into('<%dI' % len(m), b, MONTH_AT + DELTA, *m)
    for va, old, new, what in MONTH_HOOKS: struct.pack_into('<I', b, va + DELTA, new)
    open(sys.argv[2], 'wb').write(b)
    print('name plate: routine of %d words at %#x, 2 calls redirected; draw routine of %d words at %#x, 1 instruction redirected' % (len(code), CAVE, len(draw), DRAW_AT))
    print('date text: routine of %d words at %#x, 3 calls redirected, 1 test widened' % (len(m), MONTH_AT))
    print('build menu points: routines of %d words at %#x, 2 calls redirected' % (len(pts), PTS_CODE))
    print('long choice list: %d words at %#x, 1 call redirected' % (len(stub), LIST_AT))
