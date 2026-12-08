#!/usr/bin/env python3
"""Screen-layout adjustments for English text: moves a few fixed text anchors in the executable.

  apply BOOT.BIN

Screens place their text objects from tables of 0x1C-byte entries (u16 width, u16 pad, u16 height,
u16 pad, float x, float y, float sx, float sy, u32 colour). The 256x32 text strip is drawn 216
pixels wide (84% size) and centred on x, so left-aligned text starts at x - 108 and a string that
measures W pixels in the font takes W * 0.84 on screen.

On the target panels the label and the value are separate texts. The value text begins with the
colon (":" + number padded to 4 + suffix), so the label has to end before the value's x - 108.
The originals left 95 pixels for the label; "Target Population" needs 132.
"""
import os, struct, sys
EXTRAS = os.environ.get('MM3T_EXTRAS', '1') != '0'     # False: the translation alone (patch_iso.py --plain), without the added town information
DELTA = -0x08803E4C
# (address of the float x, original, new, what)
MOVES = [
    # Map Select panel as seen in the game (table 0x0891D4B8, set up by FUN_088d4b2c, texts written
    # by FUN_088d3cf0 / FUN_088d2e48). Labels now start at x=16 and end at 148; the colon is at 157.
    (0x0891D4D4 + 8, 170.0, 124.0, 'Map Select: "Target Population" label, 46 pixels left'),
    (0x0891D4F0 + 8, 170.0, 124.0, 'Map Select: "Target Genre" label, 46 pixels left'),
    # Table 0x0891CA0C (set up by FUN_088d2818): the Tousouchuu Map Select panel ("Hunter :4",
    # "Escape time :7 min"; texts written by FUN_088ce7c0 / FUN_088ce994). Labels start at x=16;
    # "Escape time" ends at 103, so the values (which begin with the colon) start at 110.
    (0x0891CA28 + 8, 190.0, 124.0, 'Tousouchuu Map Select: first label'),
    (0x0891CA44 + 8, 190.0, 124.0, 'Tousouchuu Map Select: second label'),
    (0x0891CA60 + 8, 255.0, 218.0, 'Tousouchuu Map Select: first value'),
    (0x0891CA7C + 8, 255.0, 218.0, 'Tousouchuu Map Select: second value'),
    # Town Info (table 0x08920708, set up by FUN_088df544). Top rows: labels at x=240, values at
    # 335, the same 95 pixel spacing as Map Select; labels moved the same 46 pixels.
    (0x08920708 + 8, 240.0, 194.0, 'Town Info: "Target Population" label, 46 pixels left'),
    (0x08920724 + 8, 240.0, 194.0, 'Town Info: "Target Genre" label, 46 pixels left'),
    # Lower rows are drawn 144 wide (56% size), so text starts at x - 72. Values again begin with
    # the colon. On screen: "Population" ends at 76 (colon was at 58), "Households" at 223 (213),
    # "Daily Goods" at 165 (158), "Public Facilities" at 367 (338). Colons now 4 pixels after the
    # widest label of each column.
    (0x089207B0 + 8, 130.0, 152.0, 'Town Info: population value, 22 pixels right'),
    (0x089207CC + 8, 285.0, 298.0, 'Town Info: households value, 13 pixels right'),
    (0x089208C8 + 8, 230.0, 241.0, 'Town Info: tenant ratio, left column value 1, 11 pixels right'),
    (0x089208E4 + 8, 230.0, 241.0, 'Town Info: tenant ratio, left column value 2'),
    (0x08920900 + 8, 230.0, 241.0, 'Town Info: tenant ratio, left column value 3'),
    (0x0892091C + 8, 230.0, 241.0, 'Town Info: tenant ratio, left column value 4'),
    (0x08920938 + 8, 410.0, 443.0, 'Town Info: tenant ratio, right column value 1, 33 pixels right'),
    (0x08920954 + 8, 410.0, 443.0, 'Town Info: tenant ratio, right column value 2'),
    (0x08920970 + 8, 410.0, 443.0, 'Town Info: tenant ratio, right column value 3'),
    # Quarterly Report (table 0x0891E2D8): the same lower rows with the same labels at the same x,
    # each value text holding "before -> after". Values moved by the same amounts as on Town Info.
    (0x0891E348 + 8, 130.0, 152.0, 'Quarterly Report: population value, 22 pixels right'),
    (0x0891E364 + 8, 325.0, 338.0, 'Quarterly Report: households value, 13 pixels right'),
    (0x0891E460 + 8, 230.0, 241.0, 'Quarterly Report: tenant ratio, left column value 1, 11 pixels right'),
    (0x0891E47C + 8, 230.0, 241.0, 'Quarterly Report: tenant ratio, left column value 2'),
    (0x0891E498 + 8, 230.0, 241.0, 'Quarterly Report: tenant ratio, left column value 3'),
    (0x0891E4B4 + 8, 230.0, 241.0, 'Quarterly Report: tenant ratio, left column value 4'),
    (0x0891E4D0 + 8, 410.0, 443.0, 'Quarterly Report: tenant ratio, right column value 1, 33 pixels right'),
    (0x0891E4EC + 8, 410.0, 443.0, 'Quarterly Report: tenant ratio, right column value 2'),
    (0x0891E508 + 8, 410.0, 443.0, 'Quarterly Report: tenant ratio, right column value 3'),
]

# Build menu list (FUN_088a5328, re-applied by FUN_088a37bc when it scrolls): six rows of five
# texts (name, "Size", size, "Points", cost), placed from u16 x,y pairs at 0x08914A10, rows 32
# pixels apart. Kanji fill their cell, Latin capitals sit in its lower part, so the English looked
# low in the bars and descenders ran past the bottom edge. Every row text moves up 3 pixels.
LIST_AT, LIST_ROWS, LIST_TEXTS, LIST_Y0, LIST_PITCH, LIST_UP = 0x08914A10, 6, 5, 85, 32, 3
SHORTS = [(LIST_AT + r * 4 * LIST_TEXTS + k * 4 + 2, LIST_Y0 + LIST_PITCH * r, LIST_Y0 + LIST_PITCH * r - LIST_UP,
           'build menu row %d text %d: y' % (r, k)) for r in range(LIST_ROWS) for k in range(LIST_TEXTS)]

# Build menu list: "Size: 2x2" and the cost as a price, "1500" followed by the points coin (font
# character 0x86). The list asks for two strings of our own (ui.json, marked "added"): "Size:"
# (0x530) and the coin (0x57C), which takes the place of the word "Points". The plain "Size" and
# "Points" are shared with screens that add their own colon. A text starts 33 pixels left of its x.
# "Size:" stays at 237 and the size moves from 277 to 272 (both moved again further down, for the
# opening hours). The cost stays right-aligned and now ends at 400 (was 412); the coin follows at 403.
SHORTS += [(LIST_AT + r * 4 * LIST_TEXTS + 2 * 4, 310, 321 if EXTRAS else 305, 'build menu row %d: size value x' % r) for r in range(LIST_ROWS)]
SHORTS += [(LIST_AT + r * 4 * LIST_TEXTS + 3 * 4, 345, 436, 'build menu row %d: coin x (was the "Points" label)' % r) for r in range(LIST_ROWS)]
SHORTS += [(LIST_AT + r * 4 * LIST_TEXTS + 4 * 4, 340, 328, 'build menu row %d: cost x' % r) for r in range(LIST_ROWS)]
BUILD_LABELS = [(0x088A5354, 0x2405052C, 0x24050530, 'build menu list: "Size:" (added string)'),
                (0x088A5364, 0x24050578, 0x2405057C, 'build menu list: the coin (added string)'),
                # Building detail, "Points: 1500": its own "Points" without the trailing space the shared one has
                (0x088A0EE4, 0x24050578, 0x24050580, 'building detail: "Points" (added string)')]

# Shop item list (FUN_088b3bcc; the price is the number followed by the letter P, drawn lower in
# the bar than the item's name, as in the original). The P is now the points coin with a little space before it (font character 0x87).
SHOP = [(0x088B3D5C, 0x24020050, 0x24020087, 'shop list: points coin after the price (was the letter P)'),
        # The count above the list (FUN_088b3a2c, also on the Items screen): "Items: 05/32". The label is a
        # string of our own with a colon (0x48; "Items" at 0x44 is also the command menu's label), and the
        # count is written with a leading zero (formatter mode 1), so the centred line keeps its width
        # and does not jump sideways when the count reaches 10.
        (0x088B3A54, 0x24050044, 0x24050048, 'item count line: "Items:" (added string)'),
        (0x088B3AA0, 0x00003821, 0x24070001, 'item count line: leading zero')]

# Status panel, points row: a coin after the figure, like the person after the population and the
# percent sign after the popularity. The panel's first text (table 0x08915A2C) was the "year" label
# of the old date, unused since the date became one text; it now shows the coin (string 0x460) and
# takes the place, size and colour of the other two unit texts, one row down. The points figure
# (numbers table 0x08915AF0, 8 digit places from x=395) moves left so it ends where the
# population figure does. The game caps points at 999999: six digits start at 403, the label ends at 397.
# The three unit texts start at x=493.5, 495 and 495 (person, percent sign, coin; the first two were
# at 492): half pixels, set from measurements on screen so the gap is the same in each row. Each figure
# ends the same distance before its unit: population and popularity move 4 right (422 to 426), the
# points figure ends where they do (x=390, measured on screen); 4 pixels between a figure and its unit. The three labels get a colon: strings of our own
# ("Population:" 0x47C, "Popularity:" 0x484, "Points:" 0x48C), since the plain words are shared
# with other screens.
MOVES += [(0x08915A2C + 0x08, 424.0, 495.0, 'status panel: coin text x (was the year label)'),
          (0x08915A64 + 0x08, 492.0, 493.5, 'status panel: person after the population, x'),
          # the three labels a tenth narrower (width scale 1.8 to 1.62; x 402 to 398 keeps their left edge, a text
          # is scaled about its middle), so the largest figures, 9999 and 999999, clear the colons
          (0x08915A48 + 0x10, 1.7999999523162842, 1.6200000047683716, 'status panel: "Population:" label width scale'),
          (0x08915A48 + 0x08, 402.0, 398.0, 'status panel: "Population:" label x'),
          (0x08915A80 + 0x10, 1.7999999523162842, 1.6200000047683716, 'status panel: "Popularity:" label width scale'),
          (0x08915A80 + 0x08, 402.0, 398.0, 'status panel: "Popularity:" label x'),
          (0x08915AB8 + 0x10, 1.7999999523162842, 1.6200000047683716, 'status panel: "Points:" label width scale'),
          (0x08915AB8 + 0x08, 402.0, 398.0, 'status panel: "Points:" label x'),
          (0x08915A9C + 0x08, 492.0, 495.0, 'status panel: percent sign after the popularity, x (one more: it is narrower than the two icons, so this centres it under them)'),
          (0x08915A2C + 0x0C, 20.0, 60.0, 'status panel: coin text y'),
          (0x08915A2C + 0x10, 2.0, 1.7999999523162842, 'status panel: coin text width scale'),
          (0x08915A2C + 0x14, 1.0, 0.8999999761581421, 'status panel: coin text height scale')]
SHORTS += [(0x08915B58, 395, 390, 'status panel: points figure x'),
           (0x08915B30, 422, 426, 'status panel: population figure x'),
           (0x08915B44, 422, 426, 'status panel: popularity figure x')]
PANEL = [(0x088A7B94, 0x24050478, 0x2405047C, 'status panel: "Population:" (added string)'),
         (0x088A7BEC, 0x24050480, 0x24050484, 'status panel: "Popularity:" (added string)'),
         (0x088A7C68, 0x24050578, 0x2405048C, 'status panel: "Points:" (added string)'),
         (0x08915A2C + 0x18, 0xFF010101, 0xFFFFFFFF, 'status panel: coin text colour (white, as the other unit texts)'),
         # the date's colour (dark, or red on some days) was also given to the year label, in two places: not to the coin
         (0x088A7D70, 0x0E219BFF, 0x00000000, 'status panel: the coin keeps its colour (date colour update)'),
         (0x088A8380, 0x0E219BFF, 0x00000000, 'status panel: the coin keeps its colour (date colour set-up)')]

# Help text blocks (move-in wish list, item list, complaints list: FUN_088a9c6c, 0x088AF958,
# FUN_088b2558). Each is a 512x512 text drawn 400x270 at (240,156), so letters came out 1.5 times
# as wide as tall, with a 64 pixel left margin and left-aligned lines. Now drawn 310x306 (one
# size, 60%), no margin, every line centred (alignment flag 4 added to 0x20).
# A text's on-screen size is sx * 40 by sy * 18 (FUN_08867044).
HELP = [0x088A9FE8, 0x088AF958, 0x088B26B8]
# Date on the status panel (tables 0x08915A2C texts, 0x08915AF0 numbers, set up by FUN_088a8598).
# It was a year number, the label "year", and a season character. code_tool.py now writes the
# whole date, "Y01/M04" and the season icon, into the season text. That text starts at the left
# of the panel (in line with the three rows below) and is drawn 80 x 22.5 (letters about the height
# of the clock digits, 97 texture pixels of text = 61 on screen, ending 2 short of the clock).
# The year number object is still updated but sits off the screen; the label string is a space.
MOVES += [(0x08915AD4 + 8, 450.0, 403.0, 'status panel: date text starts at the left of the panel'),
          (0x08915AD4 + 0x14, 1.0, 1.25, 'status panel: date text height scale')]
SHORTS += [(0x08915AF0 + 4, 0x170, 0x300, 'status panel: year number object off the screen (the date text shows the year)')]
CODE = [w for a in HELP for w in (
    (a + 0x00, 0x3C024120, 0x3C0240F8, 'help text: width scale 10.0 -> 7.75'),
    (a + 0x08, 0x3C024170, 0x3C024188, 'help text: height scale 15.0 -> 17.0'),
    (a + 0x28, 0x24060040, 0x24060000, 'help text: left margin 64 -> 0'),
    (a + 0x78, 0x24060020, 0x24060024, 'help text: lines centred'))]

# Command menu label (the blue pill naming the selected command; object at +0x1448, created at
# 0x088AD4EC, filled by FUN_088ab7dc). It was a 128 pixel wide text drawn 80 across, enough for
# five kanji. Now a 256 wide text drawn 140 across: letters 12.5% narrower, room for 139 pixels of
# text in the same pill, which is "Remove Building", the widest label.
CODE += [(0x088AD4F4, 0x24060080, 0x24060100, 'command label: text width 128 -> 256'),
         (0x088AD500, 0x3C024000, 0x3C024060, 'command label: width scale 2.0 -> 3.5')]

# Confirmation dialog (class built by FUN_088a76d4; five messages, among them "This will end the
# game..."). Its two set-up routines draw the 512x512 message text 408x281 (scales 10.2 and 15.6),
# 1.45 times wider than tall. Now 310x306 like the help text blocks. Lines were already centred.
for a in (0x088A692C, 0x088A6C8C):
    CODE += [(a + 0x00, 0x3C024123, 0x3C0240F8, 'confirmation text: width scale 10.2 -> 7.75'),
             (a + 0x04, 0x34423333, 0x34420000, 'confirmation text: width scale, low half'),
             (a + 0x0C, 0x3C024179, 0x3C024188, 'confirmation text: height scale 15.6 -> 17.0'),
             (a + 0x10, 0x3442999A, 0x34420000, 'confirmation text: height scale, low half')]

# Speaker name in the dialogue box: the text object was 256 texture pixels wide, drawn 160 wide.
# A romanised name of about 21 letters is wider than that and lost its last letter at the edge of
# the texture. Twice the texture width and twice the drawn width keep the letters the same size.
CODE += [(0x088B67FC, 0x24060100, 0x24060200, 'speaker name: text width 256 -> 512'),
         (0x088B680C, 0x3C024080, 0x3C024100, 'speaker name: width scale 4.0 -> 8.0')]

# Tousouchuu Map Select, unit after the escape time. The game appended ONE character of the unit
# string (the kanji for "minutes") and a terminator. " min" is five, so the three places now call
# a 7-word copy routine (v0 = unit string, a1 = where it goes; copies up to and including the
# terminator). It is written by code_tool.py, into the unused end of the draw-routine area that code_tool.py owns
# (0x08911EE0, 64 words, 41 used). The text buffers on the stack have room (30 bytes or more).
UNIT_COPY = 0x08911FC4           # written by code_tool.py (UNIT_COPY there), after the font is in place
JAL_COPY = 0x0C000000 | UNIT_COPY >> 2
for at, disp in ((0x088CE92C, 0x28), (0x088CEB44, 0x50)):
    old = (0x94430000, 0x00101040, 0x005D1021, 0xA4430000 | disp, 0x26020001, 0x00021040, 0x005D1021, 0xA4400000 | disp)
    new = (0x00102840,           # sll   a1,s0,1
           0x00BD2821,           # addu  a1,a1,sp
           JAL_COPY,
           0x24A50000 | disp,    # addiu a1,a1,disp   (delay slot)
           0, 0, 0, 0)
    CODE += [(at + 4 * i, o, n, 'Tousouchuu Map Select: whole unit string after the time') for i, (o, n) in enumerate(zip(old, new))]
CODE += [(0x088CEC08, 0x94420000, JAL_COPY, 'Tousouchuu Map Select: whole unit string after "?"'),
         (0x088CEC0C, 0xA7A20014, 0x27A50014, 'addiu a1,sp,0x14 (delay slot)'),
         (0x088CEC10, 0xA7A00016, 0x00000000, 'nop')]

CODE += BUILD_LABELS + SHOP + PANEL

# Build menu list, the text after "Size:". code_tool.py (its section 9) adds the opening hours and the
# figures of the detail screen to it: "4x3  17-24  Jobs: 26" is the longest, 189 pixels in the font,
# and the text was 128 wide. It is now 256 wide and drawn 144 across instead of 72 (scale 1.8 to 3.6),
# so the letters keep their size, 9/16 of the font's. A text is centred on its x. The block sits against
# the price: "Size:" moves 20 to the left and now starts at 218 (the longest name, "W.House+Garden", ends
# at 154); what follows it starts at 249 (x 321; it was at 269, x 305) and ends at 356 at most. The price
# is not touched: its five digits start at 364 at the earliest and end at 400.
if EXTRAS:
  SHORTS += [(LIST_AT + r * 4 * LIST_TEXTS + 1 * 4, 270, 250, 'build menu row %d: "Size:" x' % r) for r in range(LIST_ROWS)]
  CODE += [(0x088A5528, 0x24060080, 0x24060100, 'build menu list: size text width 128 -> 256'),
           (0x088A5534, 0x3C023FE6, 0x3C024066, 'build menu list: size text width scale 1.8 -> 3.6 (the low half, 0x6666, is the same)')]

if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'apply': sys.exit(__doc__)
    b = bytearray(open(sys.argv[2], 'rb').read()); bad = []
    for va, old, new, what in MOVES:
        cur = struct.unpack_from('<f', b, va + DELTA)[0]
        if cur not in (old, new): bad.append('unexpected value at %#x: %r (%s)' % (va, cur, what))
    for va, old, new, what in SHORTS:
        cur = struct.unpack_from('<H', b, va + DELTA)[0]
        if cur not in (old, new): bad.append('unexpected value at %#x: %r (%s)' % (va, cur, what))
    for va, old, new, what in CODE:
        cur = struct.unpack_from('<I', b, va + DELTA)[0]
        if cur not in (old, new): bad.append('unexpected code at %#x: %08x (%s)' % (va, cur, what))
    if bad:
        for x in bad: print('ERROR:', x)
        sys.exit('%d problem(s); nothing written' % len(bad))
    for va, old, new, what in MOVES: struct.pack_into('<f', b, va + DELTA, new)
    for va, old, new, what in SHORTS: struct.pack_into('<H', b, va + DELTA, new)
    for va, old, new, what in CODE: struct.pack_into('<I', b, va + DELTA, new)
    open(sys.argv[2], 'wb').write(b)
    print('layout: %d text anchors moved, %d code words changed' % (len(MOVES) + len(SHORTS), len(CODE)))
