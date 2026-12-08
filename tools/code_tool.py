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
    reached (it is not rebuilt when the player comes back from placing a building).

4. Employment on the popup of a home, employees on the popup of the Office Building.
Walking up to a building shows a small popup. For a house (FUN_088dd590) it has two lines, the
kind of house and "Miyazawa  At Home"; for an apartment block, complex or condo, and for the
Office Building (all in FUN_088ddbac), only the name; for a shop (FUN_088dcfc8) the name, a
status word and "Employees: 2/4 Customers: 0/3". All of that is as the game has it. What this
tool adds is on a second bubble under it (section 10); this section, 5, 8 and 9 say what.
Homes: "Employment: n/m Residents: r/c". r is the people living there and c how many the home
takes (the building table's figure for one family, times its families); m is those who look for work (the test of the
game's own job search, FUN_088825b0: resident type 9-20 and bit 2 of the flags at +3 clear)
and n is how many of those have a workplace (+10 not zero; a resident only takes one less than
40 squares from home). A home where nobody looks for work, or an empty one, has no such line.
Office Building: "Employees: n/m", the people who have their workplace there and the places it has
(the building table's figure for a floor, times its floors).
Shops and other workplaces: "Jobs: n/m", the people who have their workplace there (the record's
+0x12) and the jobs of its type (+0x92). The game's own "Employees: 2/4" counts the staff who
are inside at that moment, so it says 0/4 after hours with every job taken; this one counts
the people who hold the jobs. "Jobs" is the string of section 9.
A resident is a record of 0x18 bytes (town + 0x4F054, 0xC00 of them: type at +2, 0 = unused;
home at +8 and workplace at +10, both building numbers); a building is a record of 0x1C bytes
(town + 0x10054, kind in its first byte, the number of people working there at +0x12). A block
of flats is one record per family and an Office Building one per floor: the one on the map,
and the others chained from it by the number at +0xC (FUN_08890bc0, FUN_088919bc), each the
home of its own family or the workplace of its own tenant, so the count goes along the chain
('count' in jobs_routine).
"Employment" is a string of our own in ui.json (offset 1360); "Employees" (0x54C) and
"Residents" (0x540) are the game's.
The part of FUN_088dcfc8 that counts for and writes the shops' own line (0x088DD184-0x088DD4A8,
201 words: the building's number worked out twice, the same number-writing code four times
over) is replaced by a shorter version of itself, which leaves room for the second bubble's
routine after it and lends it the label and number writing ('item'). The shops' line is
unchanged.

5. How far a workplace is from the home the player last walked up to.
A resident takes a job only at a workplace less than 40 squares from home, measured as the job
search does (FUN_088738dc): the two records' x (+4) and z (+8) are subtracted, each difference
is cut to a whole number, and the two sizes are added. The second bubble of a workplace (a
building whose type has jobs, +0x92) ends its first line with that figure for the last home
whose popup was shown: "9-23  Jobs: 2/2  Home: 23/40". Every record of a block of flats or
an Office Building is at the same place, so the one on the map serves for all.
  - 'count', when it counts for a home, also notes the home: the town and the record, in two
    words of our own (LATCH). Nothing is noted for the Office Building.
  - 'home' appends two spaces and "Home|d/40" where a line is being written. It shows nothing
    unless the town noted is the town of this popup (so nothing before a home is visited, or
    in another town) and the record noted is still a home (kind 6-15: after another save is
    loaded in the same town object it may be some other building, or none).
  - Numbers on these lines may have three digits (the map is 128 squares each way).
"Home" is a string of our own in ui.json (offset 1372).
Room: 'home' and its two words take the place of FUN_0886afb0 (35 words), which is the same,
byte for byte, as FUN_0886b03c next to it and was used only through one pointer in a table of
states (0x0892525C; the table's other entries already point to the twin), now pointing to the
twin.

6. Free homes and open jobs on Town Info.
On a row of their own above "Population" and "Households" the screen shows three more
figures: "Unemployed: u" (residents who look for work and have none; "Employed: e", those who
have work, is under it on the row of "Population"), "Free Homes: v" (homes no family lives in; a block of flats is one home per family)
and "Open Jobs: o" (jobs nobody holds, at all the town's workplaces together). The screen's
texts are an array of 23 (0x90 bytes each); it is made 31, a label and a value for each figure (five numbers change: the room asked
for, and the counts where the texts are constructed, drawn and freed), and FUN_088dee18, which
fills the screen a step at a time and had the same code seven times for the seven lines of the
"Tenant Ratio" table, is replaced by a shorter version of itself whose idle step 1 counts and
makes the eight texts (info_routine). The labels are strings of our own in ui.json (1172, 1184, 1188, 1192).

7. Workplaces in reach blink green while the popup of a home is open.
A building whose people are unhappy blinks red. The game does it with a light: every building
type keeps a number that goes from 0 up to 255 and back, once every two units of the town's
time (type + 0xBC; + 0xC0 the same twice as fast; FUN_0888e7dc sets both every frame for every
type of home, shop and office, unhappy or not, so all of them are in step). The drawing
function of homes and shops (FUN_0888e42c; flats FUN_0889080c) reads the meter in the building's
record (+0x15: from 100 the slow number, from 200 the fast one), puts the number in the list
twice as the red of a colour, for the ambient and the diffuse colour of light 0 (GE commands
0x8F and 0x90), draws the building's model, and then puts the town's own two colours back (a
block of words the town's lighting code keeps: how many at 0x089325A4, where at 0x089325A8).
So the building goes from black to red and back under a light of its own.
The same is done here in green, for the workplaces a resident of the home could take: while
the popup of a home is on the screen, every building of kind 16 and up whose type has jobs
(+0x92) and whose record is less than 40 squares from the home's (measured as in section 5)
is drawn under a green light of the slow number. It stops when the popup closes.
All buildings are drawn from one place, the loop at the end of FUN_08870498, which calls the
drawing function of the building's type (through the table of the type's functions, +0x78):
a0 type, a1 record, a2 the display list, a3 the loop's notes, t0 the town; it returns where
the list has got to. That call goes through 'green'. For a building that is not to blink it
jumps straight on to the drawing function, which returns to the loop: nothing is different.
For one that is, it puts the two colour words in the list, calls the drawing function with
the list moved on by them, makes sure the function's second word (lighting on or off; a
building with its night lights on is drawn with lighting off, and for an unhappy one the game
turns it on) says on, and copies the town's block of colours to the end of the list, as the
game does after a red building. A workplace whose own meter is at 100 or more keeps the game's
red on its main model (the function sets that colour after ours, and the town's after it) and
has the green only on the model drawn before it (type + 0x98, one that types of a size share).
The popup is known from 'count' (section 4), which also notes the popup object when it
notes a home; the popup keeps the record it shows at +0x1B0 (0 when closed), its town at
+0x20 and, like every part of the interface, flags at +0x14 (bit 2 set while it is up: a menu
hides the popup without closing it). Green is shown when the town noted is the one being
drawn, the popup is up and showing the record noted, and that record is still a home.
The number moves in every frame of walking about town (FUN_0886c874 -> FUN_088712b0 ->
FUN_0888459c), popup or not; it stands still during a conversation, as the red does.
Only the squares around the player are drawn (at most 20 by 20), so only workplaces near enough to be
on the screen can be seen blinking.
Room: FUN_088784c0 (120 words), which nothing calls, jumps or points to (a routine that
inserts into a list; the game has its instructions in line elsewhere). The last word is the
popup noted.

8. How happy a home is.
A building counts its residents' complaints (record + 0x15, 0-255: no road in front, no job, no
school or shop in reach...) and blinks red from 100, faster from 200. The second bubble of a
home shows that count, the other way up and in hundredths: "Happy: 78%" (100% none; the red
starts at 60% and quickens at 21%). A block of flats shows the worst of its families.
'mood' (mood_routine) writes it; it lives in the 76 words FUN_088dee18 no longer needs
(section 6). "Happy" is a string of our own in ui.json (offset 1388).
What the complaints are is on a line of its own under that. A home's record keeps a set of flags (+0x18,
16 bits) beside the count: a complaint sets its flag (FUN_08885914, which also adds to the
count) and the flag is cleared when the need is met (FUN_088857f0). Each has a short word:
  bit 0   Door    the square in front of the entrance is not grass, sidewalk or road
                  (FUN_0888ef20 gives 0; record flag 0x40 at +3 clear)
  bit 1   Road    it is grass: no sidewalk or road there (flag 0x40 set, 0x80 clear)
  bit 2   Job     someone looks for work and no workplace less than 40 squares away has room
  bit 3-5 School  no nursery school, elementary school, junior high or high school in
                  reach for a child of that age (resident types 1-2, 3-4, 5-8), one word for all
  bit 6   Police  no Police Box within 40 squares, Police Station within 50, Police HQ within 60
  bit 7   Fire    no Fire Station within 50, Rescue Facility within 60
  bit 8   Clinic  a resident who set out for a Clinic or Hospital found none within 40
  bit 9   Shop    the same for a shop for daily goods (the Supermarket, the convenience stores,
                  the Boutique...: the 16 types whose list of groups has group 5)
  bit 10  Noise   a factory at work within 20 squares
(bits 8 and 9 are set through the table of trips at 0x08901764, purposes 10 and 5, which are
also the numbers of the groups of buildings searched; bit 15 marks a home that has just
stopped blinking.) The line is "Require|Police, Shop": a label, then the words in that order
with ", " between them, for a block of flats those of all its families together. A home with
no flag set has no such line. The line holds 32 characters: a word that is not the last must
end by the 30th character, and when one does not fit, " +" stands for it and the rest
("Require|School, Police, Clinic +"); at least three words are always shown, at most four.
The game sets a flag only while the count is under 100, so a home that is already blinking
may have a complaint that is not named.
The words are one string of ours in ui.json (offset 1336), one word for each bit from 0 up
with '/' between them (so nothing for bits 4 and 5); "Require" is another (offset 1352).
'needs' writes the line: it begins in the place of FUN_088dd53c (21 words), a name-only popup
that nothing calls, jumps or points to (FUN_088ddbac has its instructions in line), and goes
on after 'mood'.

9. Opening hours, and what a building holds, before it is built.
A building type has an opening and a closing hour (type + 0x94 and + 0x95, from the building
table). The game's own test (FUN_08886170) reads them so: the same hour twice is always open;
otherwise open from the first up to the second, which may be past midnight (17 and 3) or
midnight itself (0). They were shown nowhere. They are written as "9-17", "17-24" (a closing
hour of 0), "17-3", or "24h" for always open; for the types of the Select Building screen's
tabs other than Housing (category 2-7, type + 0x89), so parks and car parks say "24h" too.
  - The second bubble of a shop, a workplace or the Office Building begins with them
    ("9-23  Jobs: 2/2"): 'extra' of section 10 calls 'hours' here.
  - A row of the Select Building list (FUN_088a354c) had "2x2" in its third text. The call
    that sets it goes through 'list', which adds the hours and the figures of the detail
    screen (FUN_088e958c, FUN_088e9470), as that screen has them:
      a home          "2x2  Fam|1  Res|4"       families (+0x91), residents of one family (+0x92)
      anything else   "4x3  9-17   Jobs|4"      hours, employees (+0x92; nothing if there are none;
                                                for the Office Building those of one floor)
    Between the parts are a space and a blank as wide as a digit (font character 0x88), and
    hours shorter than five characters are filled up with such blanks when "Jobs" follows,
    so the parts of the rows are under each other. A row whose building is still locked
    ("??????") shows the same, as it shows the size. "Fam", "Res" and "Jobs" are strings of
    our own in ui.json (offsets 1340, 1348, 1380). lay_tool.py makes that text twice as wide
    (256) and moves it and "Size:" to the left; the price is where it was.
A row is built in a buffer of our own (22 characters), which the game reads when it
draws the text straight after the call.
Room: FUN_088a37bc, which scrolls that list, copies the rows' texts in loops, and before a
loop has the same copy written out eight rows at a time, for when more than eight rows are
to be copied. The list has six rows, so those parts never ran. Two of them are used: the
routine is in one (110 words, 0x088A3960-0x088A3B18) and the buffer at the start of another
(69 words from 0x088A3BD8; the rest of it holds 'count' of section 4). The branch in front of
each, which skipped it for eight rows or fewer, now always skips it (the loop after it copies
any number), and nothing else jumps or points into either.

10. The second bubble of the building popup.
The popup (FUN_088ddbac fills it, FUN_088dde50 draws it) is one plate and three texts, always
at the same place at the top of the screen: the plate's middle at (240, 42), from the table at
0x089200D4. The plate is a sprite whose model is 182 by 24; the popup makes it 1, 2 or 3 lines
high through its y scale (popup + 0x194; the sprite is at popup + 0x40, its x and y at + 0x170
and + 0x174, its matrix at + 0xC0), and the lines are 20 apart around its middle.
Everything this tool adds to the popup is on a second plate under the first, drawn with the
same sprite, with one to three lines of its own; the first is left exactly as the game makes it.
    a house, flats     "Happy|78%"                          (section 8)
                       "Require|Road, Job"                  (section 8; only if a complaint flag is set)
                       "Employment|3/4 Residents|5/8"       (section 4; only if someone looks for work)
    a shop, workplace  "9-23  Jobs|2/2  Home|23/40"         (sections 9, 4, 5; each part only if it applies)
    Office Building    "9-17  Home|23/40"
                       "Employees|12/16"
    anything else      a line if it has hours (a park: "24h"), or no second bubble at all
  - The popup's texts are an array of three (0x90 bytes each, popup + 0x2C). It is made six:
    eight numbers change, the room asked for and the count where the texts are constructed
    (FUN_088de3b4), made and cleared (FUN_088ddbac), drawn (FUN_088dde50) and freed (twice
    in FUN_088dd87c, once in FUN_088ddb04). So the game itself makes the three new texts like the
    others, clears them whenever the popup is filled again, draws them (a text with no line
    is not drawn) and frees them when the popup closes.
  - Filling: the last thing FUN_088ddbac does to a popup is to call FUN_0889e308, which builds
    the plate's matrix. That call goes through 'extra' (in jobs_routine), which writes the
    lines (one at a time on its stack; 'line' gives each to the next text and has it drawn
    into the texture), and then, if there is a line ('place'): puts the plate where the second
    one belongs, y = y + 12 * (lines of the first + lines of the second) + 2 and that many
    lines high, has FUN_0889e308 build the matrix, saves it (ALT2, 16 words), puts the plate
    back, and sets the new texts' positions (the first half a line above the middle of the
    second plate for each line after it, the others a line apart below it). It ends in the call it replaced, so the plate is as the game
    leaves it.
  - Drawing: FUN_088dde50 draws the plate and then calls the function that starts the texts.
    That call goes through 'plate': if the fourth text has a line, the plate's colour words
    are put in the list again and the plate is drawn once more with the saved matrix, as
    the dialogue box's name plate is in section 1. The texts follow, all six.
The second plate ends at y = 140 at most (a house: two lines above, three below; three and
three would end at 152); the screen is 272.
Room: 'extra' and 'plate' after the shops' line (section 4); 'line' just below the points text;
'count' after the list's buffer (section 9); 'mood' where it was (section 8); 'place' in the
place of FUN_08835374 (51 words), which is the same, byte for byte, as FUN_088352a8 before it
and which nothing calls, jumps or points to, and for its last part and the matrix the spare
words after the green routine (section 7)."""
import os, struct, sys
EXTRAS = os.environ.get('MM3T_EXTRAS', '1') != '0'     # False: the translation alone (patch_iso.py --plain)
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
slt = lambda rd, rs, rt: 0x0000002A | rs << 21 | rt << 16 | rd << 11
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

# --- jobs on the popup of a home ----------------------------------------------------------------
JOBS_AT, JOBS_END = 0x088DD184, 0x088DD4A8     # the counting and line-writing part of FUN_088dcfc8, replaced whole
JOBS_SHA1 = '9c76e585813cb88d88010cca815a93c812b77609'     # of the 201 words as font_tool.py --latin leaves them (ASCII ':' '/' and a space for the separator)
JOBS_SEP = (0x088DD378, 0x240330FB, 0x24030020)        # li v1,separator: middle dot, or a space after font_tool.py --latin
JOBS_NONE = 0x088DD51C                         # FUN_088dcfc8: nothing to show on the third line
STAFF_IN, GUESTS_IN = 0x088E93EC, 0x088E9360   # (town, first person in the building, building number) -> staff, others in it now
EMPLOYMENT, EMPLOYEES, RESIDENTS = 1360, 0x54C, 0x540     # label strings: ours (ui.json, "added"), the game's two
OFFICE = 16                                    # the Office Building's kind
STRCPY = 0x08868C0C                            # (to, from) -> characters copied, terminator not written
LINE = 96                                      # the shops' line on the stack of FUN_088dcfc8
# The second bubble of the popup (section 10).
BUBBLE_HOOK = (0x088DDDD0, 0x0C000000 | REBUILD >> 2)      # FUN_088ddbac: jal REBUILD when the popup has been filled (a0 popup; delay slot a1 = its plate)
TEXT_BEGIN = 0x08867884                        # (display list) -> display list: the settings for drawing texts
PLATE_HOOK = (0x088DE058, 0x0C000000 | TEXT_BEGIN >> 2)    # FUN_088dde50: jal TEXT_BEGIN when the plate has been drawn (a0 the list, s1 popup)
BUBBLE_MORE = 3                                # lines of the second bubble: the popup's texts are 3 + 3
BUBBLE_TEXTS = [(0x088DE3FC, 0x240401C0, 0x24040370, 'room for the texts: 0x10 + 6 * 0x90'),       # the popup's texts: 3 -> 6
                (0x088DE41C, 0x24080003, 0x24080006, 'texts constructed'),
                (0x088DDCB8, 0x2A820003, 0x2A820006, 'texts made'),
                (0x088DDCDC, 0x2A220003, 0x2A220006, 'texts cleared'),
                (0x088DE07C, 0x2A630003, 0x2A630006, 'texts drawn'),
                (0x088DD8C8, 0x2A420003, 0x2A420006, 'texts freed (the building entered)'),
                (0x088DD96C, 0x2A420003, 0x2A420006, 'texts freed (the popup closed)'),
                (0x088DDB34, 0x2A220003, 0x2A220006, 'texts freed (the player walked away)')]
# The calls on the first bubble that earlier versions of this tool sent through routines of ours: they must be the game's own.
BUBBLE_OWN = [(0x088DD024, [jal(0x08867B20)], 'FUN_088dcfc8: the name'), (0x088DD134, [jal(0x08867B20)], 'FUN_088dcfc8: the status word'),
              (0x088DD5E8, [jal(0x08867B20)], 'FUN_088dd590: the name'), (0x088DD794, [jal(0x0886796C)], 'FUN_088dd590: the second line'),
              (0x088DDD38, [jal(0x08867B20), 0x24060024, 0x8EA4002C, jal(0x0886796C)], 'FUN_088ddbac: the name alone'),
              (0x088DDD88, [0x3C023F80, 0xAEA20190, 0xAEA20194, 0xAEA20198, 0x8EA4002C, 0x24C50068, 0x0E219EC8, 0x24060024,
                            0x8EA4002C, 0x0E219E5B, 0x24050001, 0x24020001, 0x10000004, 0xA2A201B8], 'FUN_088ddbac: the name alone, second copy')]
BUBBLE_FRAME, BUBBLE_LINE = 128, 48            # the stack of 'extra'; where on it a line is written (36 characters)
assert BUBBLE_FRAME % 16 == 0                  # the game keeps sp a multiple of 16: the functions called from 'extra' store vectors on
                                               # their stack (sv.q), which a real PSP refuses at any other address (PPSSPP does not mind)
PLATE_LINE, TEXT_PITCH, BUBBLE_GAP = 24.0, 20.0, 2.0       # the plate's height for one line (its model is 182 by 24); a line; between the two plates
HOME, HOME_LIMIT = 1372, 40                    # label string of ours (ui.json, "added"); the job search's limit
HOME_AT, HOME_TWIN = 0x0886AFB0, 0x0886B03C    # FUN_0886afb0 (35 words), the same as FUN_0886b03c
HOME_WORDS = 35
HOME_POINTER = (0x0892525C, HOME_AT, HOME_TWIN)        # the only use of FUN_0886afb0: an entry in a table of states
LATCH = HOME_AT + 4 * (HOME_WORDS - 2)         # two words: the home's record, the town it belongs to
GREEN_AT, GREEN_WORDS = 0x088784C0, 120        # FUN_088784c0, unused (section 7)
GREEN_POPUP = GREEN_AT + 4 * (GREEN_WORDS - 1) # one word: the popup object that showed the home at LATCH
ALT2 = GREEN_AT + 4 * 80                       # the second plate's matrix (16 words), in the spare words after the green routine (76 of 120)
assert ALT2 % 16 == 0                          # see ALT
PLACE2_AT, PLACE2_WORDS = GREEN_AT + 4 * 96, 23        # the second half of 'place', after the matrix
NEEDS_AT, NEEDS_WORDS, NEEDS_SHA1 = 0x088DD53C, 21, 'ff3a05f1ee9d653c40415f3079309b1aedba4e74'      # FUN_088dd53c, an unused name-only popup (FUN_088dcf74 is the same): the start of 'needs'
REQUIRE = 1352                                 # label string of ours (ui.json, "added")
HOMES = (6, 10)                                # kinds of home: the first, how many
hi16 = lambda addr: (addr + 0x8000) >> 16 & 0xFFFF     # for lui, when the low half is used as a signed offset
lo16 = lambda addr: addr & 0xFFFF
lwc1 = lambda ft, off, base: 0xC4000000 | base << 21 | ft << 16 | off
trunc_w_s = lambda fd, fs: 0x4600000D | fs << 11 | fd << 6
mfc1 = lambda rt, fs: 0x44000000 | rt << 16 | fs << 11
xor = lambda rd, rs, rt: 0x00000026 | rs << 21 | rt << 16 | rd << 11
or_ = lambda rd, rs, rt: 0x00000025 | rs << 21 | rt << 16 | rd << 11
S5, S6 = 21, 22
movz = lambda rd, rs, rt: 0x0000000A | rs << 21 | rt << 16 | rd << 11       # rd = rs if rt is zero
srl_ = lambda rd, rt, sa: 0x00000002 | rt << 16 | rd << 11 | sa << 6
TEXT_FLAGS, TEXT_MOVE = 0x08867B20, 0x0886706C  # (text, string, flags): set a string; (f12 x, f13 y, f14 z, a0 text): move by
S3 = 19
T7, T8, T9, S4, AT = 15, 24, 25, 20, 1
lh = lambda rt, off, base: 0x84000000 | base << 21 | rt << 16 | off & 0xFFFF
addu = lambda rd, rs, rt: 0x00000021 | rs << 21 | rt << 16 | rd << 11
sltu = lambda rd, rs, rt: 0x0000002B | rs << 21 | rt << 16 | rd << 11
sltiu = lambda rt, rs, imm: 0x2C000000 | rs << 21 | rt << 16 | imm & 0xFFFF
andi = lambda rt, rs, imm: 0x30000000 | rs << 21 | rt << 16 | imm
bltz = lambda rs, label: ('b', 0x04000000 | rs << 21, label)
call = lambda label: ('jal', label)

def link_at(prog, base):
    """link() for a routine at a known address, which may also call its own labels."""
    at = {}; n = 0
    for x in prog:
        if isinstance(x, str): at[x] = n
        else: n += 1
    return link([jal(base + 4 * at[x[1]]) if isinstance(x, tuple) and x[0] == 'jal' else x for x in prog])

def jobs_routine():
    """-> the words for JOBS_AT..JOBS_END, the addresses of its labels, and the four parts kept
    elsewhere: [(address, words, room in words)] for 'line', 'count', 'place' and its second half.
    The shops' line. On entry (as in the original): s0 popup (town at +0x20, strings at +4), s4
    the building's record, s3 = s2 = 0, sp+172 and sp+168 the limits of the two counts (0 = not
    shown), sp+164 and sp+160 the offsets of their labels. On exit the line is at sp+96. s1
    (free here, as in the original) is the building's number, then where the next character
    goes; sp+32..43 (number buffers in the original) hold what 'item' must keep across its calls.
    'extra' fills the second bubble (section 10). It is entered in place of the call of REBUILD
    at the end of FUN_088ddbac, when the game has filled the popup: s5 popup, s6 the building's
    record; s0-s4 are free there (the function only restores them afterwards). It ends in that
    call. Throughout: s0 popup, s1 where the next character goes, s2 the building's type, s3
    how many lines the second bubble has so far (the next goes to the fourth text, the fifth,
    the sixth), s4 the return address of 'line', 'mood' and 'needs'.
    Its stack: 0, 4 residents and room for them, then the plate's own place and height; 8 where
    the second plate is; 12 the text of 'line'; 24 for 'mood'; 32..43 for 'item'; 44 ra;
    48..119 the line being written (36 characters; the longest are 32).
    'line' ends the line and, unless it is empty, gives it to the next text and draws it into
    the texture, so the place can be used for the next line; spaces in front are left out.
    'count': a3 the building's record, v1 what to count: 0 a house, 1 a block of flats (along
    the chain), 2 the Office Building (its floors' staff) -> t6 n, t7 m, a2 residents, v0 room
    for residents. For a home it notes the record and the town at LATCH and the popup at
    GREEN_POPUP. It calls nothing and uses at, a0, a3, t0-t9.
    'plate' is entered from the popup's drawing function (FUN_088dde50) in place of the call
    that starts the texts, when the plate has been drawn: a0 the display list, s1 popup. If the
    fourth text has a line it draws the plate again with the matrix saved at ALT2.
    A building type is found as the game does: town -> types -> table at +0xC -> [kind]; +0x92 is its
    "Employees" figure (people in one family for a home, jobs on one floor for the Office Building)."""
    line_at, count_at, place_at, place2_at = LINE_AT, COUNT_AT, PLACE_AT, PLACE2_AT
    _, hours_at, _ = hours_routine()
    blank = lambda: [sh(V1, 0, S1), sh(V1, 2, S1), addiu(S1, S1, 4)]       # two spaces between the parts of a line (v1 = 0x20)
    prog = [lw(A0, 0x20, S0), lui(AT, 1), ori(AT, AT, 0x54), addu(AT, A0, AT),
            subu(V0, S4, AT), li(V1, 0x1C), div(V0, V1), mflo(S1),      # the building's number
            lw(V0, 172, SP), beq(V0, ZERO, 'guests'), lh(A1, 14, S4),
            jal(STAFF_IN), move(A2, S1),
            move(S3, V0),
            'guests', lw(V0, 168, SP), beq(V0, ZERO, 'any'), lw(A0, 0x20, S0),
            lh(A1, 14, S4), jal(GUESTS_IN), move(A2, S1),
            move(S2, V0),
            'any', lw(V0, 172, SP), lw(V1, 168, SP), addu(V0, V0, V1), bne(V0, ZERO, 'line'), lui(V1, 0x3F80),
            j(JOBS_NONE), NOP,
            'line', sw(V1, 400, S0), sw(V1, 408, S0), lui(V0, 0x4040), sw(V0, 404, S0),     # the plate: three lines high
            addiu(S1, SP, LINE),
            lw(A3, 172, SP), beq(A3, ZERO, 'second'), lw(A1, 164, SP),
            call('item'), move(A2, S3),
            'second', lw(A3, 168, SP), beq(A3, ZERO, 'end'), lw(V0, 172, SP),
            beq(V0, ZERO, 'alone'), li(V1, 0x20),                       # a space between the two (font_tool.py's separator)
            sh(V1, 0, S1), addiu(S1, S1, 2),
            'alone', lw(A1, 160, SP), call('item'), move(A2, S2),
            'end', j(JOBS_END), sh(ZERO, 0, S1),
            # label a1, then "|a2/a3"
            'item', sw(RA, 32, SP), sw(A2, 36, SP), sw(A3, 40, SP),
            jal(GET_STRING), lw(A0, 4, S0),
            move(A0, S1), jal(STRCPY), move(A1, V0),
            sll(V0, V0, 1), addu(S1, S1, V0),
            lw(A2, 36, SP), lw(A3, 40, SP), lw(RA, 32, SP),
            li(V1, 0x7C), sh(V1, 0, S1), addiu(S1, S1, 2),
            'number', li(T9, 100), move(T8, ZERO),                      # one to three digits: hundreds and tens
            'digit', div(A2, T9), mflo(V0), mfhi(A2),
            or_(T8, T8, V0), beq(T8, ZERO, 'skip'), addiu(V0, V0, 0x30),        # are written once a digit is not zero,
            sh(V0, 0, S1), addiu(S1, S1, 2),
            'skip', li(V1, 10), bne(T9, V1, 'digit'), move(T9, V1),
            addiu(A2, A2, 0x30), sh(A2, 0, S1), bltz(A3, 'done'), addiu(S1, S1, 2),     # the ones always
            li(V0, 0x2F), sh(V0, 0, S1), addiu(S1, S1, 2),              # '/', then the limit
            move(A2, A3), beq(ZERO, ZERO, 'number'), li(A3, -1),
            'done', JR_RA, NOP,
            # --- the second bubble ---
            'extra', addiu(SP, SP, -BUBBLE_FRAME), sw(RA, 44, SP), move(S0, S5), addiu(S1, SP, BUBBLE_LINE), li(S3, 0),
            lw(T0, 0x20, S0), lw(T2, 0, T0), lw(T2, 0xC, T2), lbu(T8, 0, S6), sll(T9, T8, 2), addu(T2, T2, T9), lw(S2, 0, T2),    # the type
            addiu(T8, T8, -HOMES[0]), sltiu(T2, T8, HOMES[1]), beq(T2, ZERO, 'work'), NOP,
            jal(MOOD_AT), move(T0, S6),                                 # a home: "Happy|78%" (t8 is still its kind less 6),
            jal(NEEDS_AT), NOP,                                         # "Require|Road, Job"; each gives its line to a text
            lbu(V1, 0, S6), slti(V1, V1, 10), xori(V1, V1, 1),          # kinds 6-9 a house, 10-15 a block of flats
            jal(count_at), move(A3, S6),
            beq(T7, ZERO, 'place'), sw(A2, 0, SP),                      # nobody looks for work: no such line
            sw(V0, 4, SP), move(A2, T6), move(A3, T7), call('item'), li(A1, EMPLOYMENT),        # "Employment|n/m"
            li(V1, 0x20), sh(V1, 0, S1), addiu(S1, S1, 2),
            lw(A2, 0, SP), lw(A3, 4, SP), call('item'), li(A1, RESIDENTS),                      # " Residents|r/c"
            beq(ZERO, ZERO, 'last'), NOP,
            'work', move(T0, S2), move(T1, S1), jal(hours_at['hours']), li(T5, 0),             # anything else: " 9-23", if it has hours
            move(S1, T1),
            lbu(A3, JOBS_OF_TYPE, S2), beq(A3, ZERO, 'first'), lbu(T1, 0, S6),                 # no jobs: no more
            xori(T1, T1, OFFICE), beq(T1, ZERO, 'far'), li(V1, 0x20),
            *blank(), lbu(A2, 0x12, S6), call('item'), li(A1, JOBS),    # a shop: "Jobs|2/2", the people who hold a job there
            'far', jal(HOME_AT), move(A3, S6),                          # "Home|d/40", if a home has been noted
            'first', jal(line_at), NOP,
            lbu(T1, 0, S6), xori(T1, T1, OFFICE), bne(T1, ZERO, 'place'), li(V1, 2),
            jal(count_at), move(A3, S6),                                # the Office Building: all its floors
            beq(T7, ZERO, 'place'), move(A2, T6),
            move(A3, T7), call('item'), li(A1, EMPLOYEES),              # "Employees|n/m"
            'last', jal(line_at), NOP,
            'place', j(place_at), NOP,
            # --- the second plate, drawn ---
            'plate', lw(T0, 0x2C, S1), lw(T0, 3 * 0x90 + 0x1C, T0), bne(T0, ZERO, 'two'), lw(T1, 0x1A0, S1),
            j(TEXT_BEGIN), NOP,                                         # no fourth text: as it was
            'two', addiu(SP, SP, -16), sw(RA, 0, SP),
            sll(T2, T1, 8), srl(T2, T2, 8), lui(T3, 0x5500), or_(T2, T2, T3), sw(T2, 0, A0),   # the plate's colour and alpha again, as
            srl(T1, T1, 24), lui(T3, 0x5800), or_(T1, T1, T3), sw(T1, 4, A0),                  # the function put them before the plate
            addiu(A1, A0, 8),
            lui(V0, 1), *la(T1, ALT2), sw(T1, 0x166C, V0), li(T1, 1), sh(T1, 0x1758, V0),      # the saved matrix
            ori(A2, V0, 0x1640), jal(DRAW_A), addiu(A0, S1, 0x40),      # (the popup's plate is always of the kind FUN_0883a3f4 draws: FUN_088de1d8 makes it so)
            move(A0, V0), lw(RA, 0, SP), j(TEXT_BEGIN), addiu(SP, SP, 16)]
    line = link(['line', move(S4, RA), sh(ZERO, 0, S1), addiu(A1, SP, BUBBLE_LINE - 2),
            'lead', addiu(A1, A1, 2), lhu(T0, 0, A1), xori(T1, T0, 0x20), beq(T1, ZERO, 'lead'), addiu(S1, SP, BUBBLE_LINE),    # spaces in front
            beq(T0, ZERO, 'lined'), lw(A0, 0x2C, S0),                   # nothing written: no line
            sll(T0, S3, 7), sll(T1, S3, 4), addu(A0, A0, T0), addu(A0, A0, T1), addiu(A0, A0, 3 * 0x90),      # the fourth text, and on
            sw(A0, 12, SP), jal(TEXT_FLAGS), li(A2, 0x24),
            lw(A0, 12, SP), jal(TEXT_RENDER), li(A1, 1),
            addiu(S3, S3, 1),
            'lined', jr(S4), NOP])
    count = link(['count', slti(T9, V1, 2), lw(T0, 0x20, S0), lui(T8, hi16(LATCH)), beq(T9, ZERO, 'noted'), lui(AT, 1),
            sw(A3, lo16(LATCH), T8), sw(T0, lo16(LATCH + 4), T8),       # a home: the last one the player walked up to
            lui(T2, hi16(GREEN_POPUP)), sw(S0, lo16(GREEN_POPUP), T2),  # and the popup that shows it (section 7)
            'noted', ori(AT, AT, 0x54), addu(AT, T0, AT),               # the town's buildings
            lbu(A0, JOBS_OF_TYPE, S2),                                  # the figure for one family or floor
            move(T6, ZERO), move(T7, ZERO), move(A2, ZERO), move(V0, ZERO),     # n, m, residents, room for residents
            'unit', slti(T2, V1, 2), bne(T2, ZERO, 'people'), subu(T1, A3, AT),
            lbu(T8, 0x12, A3), addu(T6, T6, T8),                        # an office floor: the people working there, of its places
            beq(ZERO, ZERO, 'chain'), addu(T7, T7, A0),
            'people', li(T3, 0x1C), div(T1, T3), mflo(T1),              # this record's number
            addu(V0, V0, A0),
            lui(T4, 4), addiu(T4, T4, -0x1000), addu(T4, AT, T4),       # the first resident, town + 0x4F054
            li(T5, 0xC00),
            'person', lh(T8, 8, T4), bne(T8, T1, 'next'), lbu(T8, 2, T4),      # lives here (type 0: an unused record),
            sltu(T9, ZERO, T8), addu(A2, A2, T9),
            addiu(T8, T8, -9), sltiu(T8, T8, 12), beq(T8, ZERO, 'next'), lbu(T9, 3, T4),   # is of a type that works (9-20)
            andi(T9, T9, 2), bne(T9, ZERO, 'next'), lh(T9, 10, T4),     # and is not one who stays at home
            addiu(T7, T7, 1), sltu(T9, ZERO, T9), addu(T6, T6, T9),
            'next', addiu(T5, T5, -1), bne(T5, ZERO, 'person'), addiu(T4, T4, 0x18),
            'chain', beq(V1, ZERO, 'counted'), lh(T1, 0xC, A3),         # flats, floors: the next record
            sll(T8, T1, 5), sll(T9, T1, 2), subu(T8, T8, T9),
            bne(T1, ZERO, 'unit'), addu(A3, T8, AT),
            'counted', JR_RA, NOP])
    # The plate is 24 high a line and the lines are 20 apart.
    assert all(f32(x) & 0xFFFF == 0 for x in (PLATE_LINE / 2, BUBBLE_GAP, TEXT_PITCH / 2))
    place = link(['place', beq(S3, ZERO, 'none'), mtc1(S3, 1),                 # no line: no second bubble
            cvt_s_w(1, 1),                                              # its lines, 1.0 to 3.0
            lw(T4, 0x174, S0), lw(T5, 0x194, S0), sw(T4, 0, SP), sw(T5, 4, SP),        # the plate's y and height (in lines)
            mtc1(T4, 4), mtc1(T5, 0), add_s(2, 0, 1),
            lui(T0, f32(PLATE_LINE / 2) >> 16), mtc1(T0, 3), mul_s(2, 2, 3),           # half of both plates' heights,
            lui(T0, f32(BUBBLE_GAP) >> 16), mtc1(T0, 3), add_s(2, 2, 3), add_s(2, 2, 4),       # the gap: the second plate's y
            swc1(2, 0x174, S0), swc1(1, 0x194, S0), swc1(2, 8, SP),
            move(A0, S0), jal(REBUILD), addiu(A1, S0, 0x40),            # the plate's matrix as it would be there,
            addiu(T1, S0, 0xC0), *la(T5, ALT2), addiu(T6, T5, 64),
            'copy', lw(T7, 0, T1), addiu(T1, T1, 4), addiu(T5, T5, 4), bne(T5, T6, 'copy'), sw(T7, -4 & 0xFFFF, T5),      # saved;
            lw(T4, 0, SP), lw(T5, 4, SP), sw(T4, 0x174, S0), j(place2_at), sw(T5, 0x194, S0),      # and the plate as it was
            'none', lw(RA, 44, SP), move(A0, S5), addiu(A1, S5, 0x40), j(REBUILD), addiu(SP, SP, BUBBLE_FRAME)])   # the replaced call
    none_at = place_at + 4 * (len(place) - 5)
    place2 = link([lwc1(13, 8, SP), lwc1(12, 0x170, S0), mtc1(ZERO, 14),
            addiu(T1, S3, -1), mtc1(T1, 1), cvt_s_w(1, 1), lui(T0, f32(TEXT_PITCH / 2) >> 16), mtc1(T0, 2), mul_s(1, 1, 2),
            sub_s(13, 13, 1), add_s(3, 2, 2),                           # the first line: half a line up for each line after it
            lw(A0, 0x2C, S0), addiu(A0, A0, 3 * 0x90), li(T1, BUBBLE_MORE),
            'text', jal(SET_POS), NOP,                                  # (it changes no register)
            add_s(13, 13, 3), addiu(T1, T1, -1), bne(T1, ZERO, 'text'), addiu(A0, A0, 0x90),      # the next a line below
            j(none_at), NOP])
    code = link_at(prog, JOBS_AT)
    where = lambda label: JOBS_AT + 4 * [x for x in prog if not isinstance(x, str) or x == label].index(label)
    assert len(code) <= (JOBS_END - JOBS_AT) // 4, len(code)
    parts = [(line_at, line, LINE_WORDS), (count_at, count, COUNT_WORDS), (place_at, place, PLACE_WORDS), (place2_at, place2, PLACE2_WORDS)]
    for at_, words, room in parts: assert len(words) <= room, (hex(at_), len(words), room)
    return code + [NOP] * ((JOBS_END - JOBS_AT) // 4 - len(code)), {x: where(x) for x in ('extra', 'plate', 'item')}, parts

def home_routine(at):
    """-> the words for HOME_AT: 'home', then the two words at LATCH.
    s1 where the next character of a line goes, a3 the record of the building under the
    player, s0 the popup; sp+32..43 free for 'item' (at['item']), which writes the label and
    the numbers and returns to the caller. Uses a1-a3, v0, v1, t0-t3, t8, t9, f0, f1."""
    home = link([lui(T9, hi16(LATCH)), lw(T0, lo16(LATCH), T9), lw(T2, lo16(LATCH + 4), T9), lw(T1, 0x20, S0),
                 bne(T1, T2, 'none'), li(A2, 0),                        # noted in this town (never: both words are zero)
                 lbu(T2, 0, T0), addiu(T2, T2, -HOMES[0]), sltiu(T2, T2, HOMES[1]), beq(T2, ZERO, 'none'), li(T3, 2),      # and still a home
                 'axis', lwc1(0, 4, A3), lwc1(1, 4, T0), sub_s(0, 0, 1), trunc_w_s(0, 0), mfc1(T1, 0),      # x, then z: the difference as a whole number,
                 sra(T2, T1, 31), xor(T1, T1, T2), subu(T1, T1, T2), addu(A2, A2, T1),                      # its size, added up
                 addiu(A3, A3, 4), addiu(T3, T3, -1), bne(T3, ZERO, 'axis'), addiu(T0, T0, 4),
                 li(V1, 0x20), sh(V1, 0, S1), sh(V1, 2, S1), addiu(S1, S1, 4),      # two spaces, "Home|d/40"
                 li(A1, HOME), j(at['item']), li(A3, HOME_LIMIT),
                 'none', JR_RA, NOP])
    assert len(home) <= HOME_WORDS - 2, len(home)
    return home + [NOP] * (HOME_WORDS - 2 - len(home)) + [0, 0]

# --- Town Info: free homes and open jobs ---------------------------------------------------
INFO_AT, INFO_END = 0x088DEE18, 0x088DF2C4     # FUN_088dee18, replaced whole (299 words)
INFO_SHA1 = '8e06e8f7f52b0fd677d4cdde994d418c12f2344d'     # of the 299 words as font_tool.py --latin leaves them (ASCII ':' and '%')
INFO_TEXTS = 23                                # text objects of the screen (0x90 bytes each, at screen + 0x28); two are added
INFO_COUNTS = [(0x088DFCC8, 0x24040D00, 0x24041180, 'room for the texts: 0x10 + 31 * 0x90'),
               (0x088DFCE8, 0x24080017, 0x2408001F, 'texts constructed'),
               (0x088DF88C, 0x2A230017, 0x2A23001F, 'texts drawn'),
               (0x088DF2FC, 0x2A220017, 0x2A22001F, 'texts freed'),
               (0x088DFA50, 0x2A420017, 0x2A42001F, 'texts freed (second place)')]
FREE_HOMES, OPEN_JOBS, UNEMPLOYED, EMPLOYED = 1172, 1184, 1188, 1192       # label strings of ours (ui.json, "added")
JOBLESS_AT, JOBLESS_WORDS, JOBLESS_SHA1 = 0x088DCF74, 21, 'ff3a05f1ee9d653c40415f3079309b1aedba4e74'     # FUN_088dcf74: an unused name-only popup (FUN_088dd53c is another copy: section 8)
INFO_ROOM = 223                                # words of FUN_088dee18's place for info_routine; the rest is section 8's
INFO_ROW_Y, INFO_LABEL_X, INFO_PITCH, INFO_VALUE_X = 140.0, 100, 140, (152, 298, 438, 438)     # three on a row of their
# own above "Population" and "Households" (y 160; the targets above are at 80 and 110), made the same way: a label and
# a value text "|nnnn" (the colon and the number in four places). Labels at the x of "Population", then every 140
# (240 is "Households"); values at the x of the population and households values (lay_tool.py), the third 58 after
# its label as the households value is, so the colons and numbers of the two rows are in line. The fourth figure
# goes under the third, on the row of "Population" and "Households".
INFO_LOW_Y = 160.0
assert f32(INFO_ROW_Y) & 0xFFFF == 0 and f32(INFO_LOW_Y) & 0xFFFF == 0
INFO_TOP, INFO_END_FILL, TEXT_NEW, TEXT_SET_PLAIN, NUMBER_PAD = 0x088DECC8, 0x088DE6C8, 0x08867C90, 0x08867BE0, 0x08868CAC
INFO_LABELS = [0x4D4, 0x4DC, 0x4E8, 0x4F4, 0x4FC, 0x508, 0x510]        # Housing ... Public Facilities
swc1_ = lambda ft, off, base: 0xE4000000 | base << 21 | ft << 16 | off

def info_routine():
    """FUN_088dee18 fills the Town Info screen a step at a time (screen + 0x60C: 0 the top rows,
    1 nothing, 2 the "Tenant Ratio" title, 3-9 one line of the table each, 10 the targets,
    then 0x10 = done). The seven table steps were the same code seven times; here they are one,
    and step 1 makes six more texts (a label and a value each), a row above "Population" and "Households":
      "Free Homes|v"    the homes no family lives in (a home is a house or one flat of a block;
                        the record's family number, +0x10, is 0);
      "Open Jobs|o"     the jobs nobody holds: every workplace's jobs (its type's "Employees" figure,
                        +0x92, for each record of kind 16 and up: an Office Building floor is a
                        record) less the people working there (+0x12).
      "Unemployed|u"    the residents who look for work and have none (the test of the job
                        search: type 9-20, bit 2 of the flags at +3 clear, workplace +10 zero),
                        counted by 'jobless' in FUN_088dcf74's place.
    s0 the screen (strings +4, town +0x1C, texts +0x28, font +0x2C), s1 the step, s2 the table
    line, or which of the three new figures. Stack: 56..67 "|nnn%" or "|nnnn", 64.. see below."""
    K, PUT_A0, PUT_RA, EXTRA_RA, MAKE_RA, MAKE_TEXT, VALUES, X = 72, 76, 80, 84, 88, 92, 96, 124     # VALUES: four words, 96..111
    f = lambda reg, x, fr: [*lif(reg, x), mtc1(reg, fr)]
    prog = [addiu(SP, SP, -144), sw(RA, 136, SP), sw(S0, 132, SP), sw(S1, 128, SP), sw(S2, 116, SP),
            move(S0, A0), lw(S1, 0x60C, A0),
            bne(S1, ZERO, 'one'), addiu(V1, S1, -1),
            jal(INFO_TOP), NOP,                                         # 0: "Population", "Households" and their figures
            beq(ZERO, ZERO, 'next'), NOP,
            'one', bne(V1, ZERO, 'two'), addiu(V1, S1, -2),
            call('extra'), NOP,                                         # 1: the two new texts
            beq(ZERO, ZERO, 'next'), NOP,
            'two', bne(V1, ZERO, 'table'), li(A1, 0x49C),
            call('label'), li(A0, 8 * 0x90),                            # 2: "Tenant Ratio"
            beq(ZERO, ZERO, 'next'), NOP,
            'table', addiu(S2, S1, -3), sltiu(T1, S2, 7), beq(T1, ZERO, 'ten'), sll(T3, S2, 1),
            ('la', T2, 'labels'), addu(T2, T2, T3), lhu(A1, 0, T2),     # 3-9: a label,
            sll(T4, S2, 7), sll(T5, S2, 4), addu(T4, T4, T5), sw(T4, K, SP),
            call('label'), addiu(A0, T4, 9 * 0x90),
            addu(T0, S0, S2), lbu(A1, 0x611, T0),                       # and its share: "|nnn%"
            li(V0, 0x7C), sh(V0, 56, SP), addiu(A0, SP, 58), li(A2, 3), jal(NUMBER_PAD), move(A3, ZERO),
            li(V0, 0x25), sh(V0, 64, SP), sh(ZERO, 66, SP),
            lw(T4, K, SP), addiu(A0, T4, 16 * 0x90), call('put'), addiu(A1, SP, 56),
            beq(ZERO, ZERO, 'next'), NOP,
            'ten', li(T0, 10), bne(S1, T0, 'ret'), NOP,
            jal(INFO_END_FILL), move(A0, S0),                           # 10: the targets; then done
            li(S1, 15),
            'next', addiu(S1, S1, 1), sw(S1, 0x60C, S0),
            'ret', lw(RA, 136, SP), lw(S0, 132, SP), lw(S1, 128, SP), lw(S2, 116, SP), JR_RA, addiu(SP, SP, 144),
            # text at a0 (from the first) = string a1 (an offset), drawn into its texture
            'label', sw(RA, PUT_RA, SP), sw(A0, PUT_A0, SP),
            jal(GET_STRING), lw(A0, 4, S0),
            move(A1, V0), lw(A0, PUT_A0, SP), lw(RA, PUT_RA, SP),
            # text at a0 = string at a1
            'put', sw(RA, PUT_RA, SP), lw(V0, 0x28, S0), addu(A0, V0, A0), sw(A0, PUT_A0, SP),
            jal(TEXT_SET_PLAIN), NOP,
            lw(A0, PUT_A0, SP), jal(TEXT_RENDER), li(A1, 1),
            lw(RA, PUT_RA, SP), JR_RA, NOP,
            # a new small text at a0 (from the first), its middle at x = a1, on the new row
            'new', sw(RA, MAKE_RA, SP), lw(V0, 0x28, S0), addu(A0, V0, A0), sw(A0, MAKE_TEXT, SP),
            mtc1(A1, 0), cvt_s_w(0, 0), swc1_(0, X, SP),
            lw(A1, 0x2C, S0), li(A2, 256), jal(TEXT_NEW), li(A3, 32),                # as the screen's own small texts are made
            lw(A0, MAKE_TEXT, SP), *f(V0, 3.6, 12), lui(V0, 0x3F80), mtc1(V0, 13), jal(TEXT_SCALE), mtc1(V0, 14),
            lw(A0, MAKE_TEXT, SP), lwc1(12, X, SP), lui(V0, f32(INFO_ROW_Y) >> 16), slti(T0, S2, 3), bne(T0, ZERO, 'row'), mtc1(V0, 13),
            lui(V0, f32(INFO_LOW_Y) >> 16), mtc1(V0, 13),              # the fourth figure: the row below
            'row', jal(SET_POS), mtc1(ZERO, 14),
            lw(A0, MAKE_TEXT, SP), jal(TEXT_COLOUR), li(A1, -1),
            lw(RA, MAKE_RA, SP), JR_RA, NOP,
            # step 1: count, and make the row's six texts
            'extra', sw(RA, EXTRA_RA, SP),
            lw(T0, 0x1C, S0), jal(JOBLESS_AT), move(V1, ZERO), sw(V0, VALUES + 8, SP),          # the town; its residents without work,
            subu(V1, V1, V0), sw(V1, VALUES + 12, SP),                  # and with
            lw(T1, 0, T0), lw(T1, 0xC, T1),                             # its building types
            lui(AT, 1), ori(AT, AT, 0x54), addu(T2, T0, AT), li(T3, 0x2400),        # its building records
            move(A2, ZERO), move(T6, ZERO), move(T7, ZERO),
            'record', lbu(T4, 0, T2),
            addiu(T5, T4, -HOMES[0]), sltiu(T5, T5, HOMES[1]), beq(T5, ZERO, 'work'), lh(T8, 0x10, T2),
            sltiu(T8, T8, 1), beq(ZERO, ZERO, 'counted'), addu(A2, A2, T8),         # a home; free if no family
            'work', sltiu(T5, T4, OFFICE), bne(T5, ZERO, 'counted'), sll(T4, T4, 2),
            addu(T4, T1, T4), lw(T4, 0, T4), lbu(T5, 0x92, T4), lbu(T8, 0x12, T2),
            addu(T7, T7, T5), addu(T6, T6, T8),                         # a workplace: its jobs, those taken
            'counted', addiu(T3, T3, -1), bne(T3, ZERO, 'record'), addiu(T2, T2, 0x1C),
            subu(T6, T7, T6), sw(A2, VALUES, SP), sw(T6, VALUES + 4, SP),
            move(S2, ZERO),                                             # s2: which of the three
            'figure', sll(T0, S2, 8), sll(T1, S2, 5), addu(T0, T0, T1), sw(T0, K, SP),      # two texts each: 2 * 0x90 on
            li(T1, 2), slt(T3, S2, T1), movn(T1, S2, T3),               # the fourth is in the third's column
            li(T3, INFO_PITCH), mult(T1, T3), mflo(T1),
            addiu(A0, T0, INFO_TEXTS * 0x90), call('new'), addiu(A1, T1, INFO_LABEL_X),     # the label,
            ('la', T2, 'names'), sll(T3, S2, 1), addu(T2, T2, T3), lhu(A1, 0, T2),
            lw(T0, K, SP), call('label'), addiu(A0, T0, INFO_TEXTS * 0x90),
            lw(T0, K, SP), ('la', T2, 'values'), sll(T3, S2, 1), addu(T2, T2, T3), addiu(A0, T0, (INFO_TEXTS + 1) * 0x90), call('new'), lhu(A1, 0, T2),
            li(V0, 0x7C), sh(V0, 56, SP), sll(T3, S2, 2), addu(T3, SP, T3), lw(A1, VALUES, T3),     # and "|nnnn" as the row below has it
            addiu(A0, SP, 58), li(A2, 4), jal(NUMBER_PAD), move(A3, ZERO),
            sh(ZERO, 66, SP),
            lw(T0, K, SP), addiu(A0, T0, (INFO_TEXTS + 1) * 0x90), call('put'), addiu(A1, SP, 56),
            addiu(S2, S2, 1), slti(T0, S2, 4), bne(T0, ZERO, 'figure'), NOP,
            lw(RA, EXTRA_RA, SP), JR_RA, NOP,
            'names', FREE_HOMES | OPEN_JOBS << 16, UNEMPLOYED | EMPLOYED << 16,
            'values', INFO_VALUE_X[0] | INFO_VALUE_X[1] << 16, INFO_VALUE_X[2] | INFO_VALUE_X[3] << 16,
            'labels', *[INFO_LABELS[i] | (INFO_LABELS[i + 1] if i + 1 < len(INFO_LABELS) else 0) << 16 for i in range(0, len(INFO_LABELS), 2)]]
    at = {}; n = 0
    for x in prog:
        if isinstance(x, str): at[x] = INFO_AT + 4 * n
        else: n += 2 if isinstance(x, tuple) and x[0] == 'la' else 1
    flat = []
    for x in prog:
        if isinstance(x, tuple) and x[0] == 'la': flat += la(x[1], at[x[2]])
        else: flat.append(x)
    code = link_at(flat, INFO_AT)
    assert len(code) <= INFO_ROOM, len(code)
    return code

def jobless_routine():
    """-> the words for JOBLESS_AT: t0 the town -> v0 the residents who look for work and have none,
    and adds all who look for work to v1 (the caller clears it). Uses at, t2-t5; keeps t0."""
    code = link([lui(AT, 5), addiu(AT, AT, -0xFAC), addu(T2, T0, AT), li(T3, 0xC00), move(V0, ZERO),      # the first resident, town + 0x4F054
                 'person', lbu(T4, 2, T2), addiu(T4, T4, -9), sltiu(T4, T4, 12), beq(T4, ZERO, 'next'), lbu(T5, 3, T2),
                 andi(T5, T5, 2), bne(T5, ZERO, 'next'), lh(T5, 10, T2),
                 sltiu(T5, T5, 1), addu(V0, V0, T5), addiu(V1, V1, 1),
                 'next', addiu(T3, T3, -1), bne(T3, ZERO, 'person'), addiu(T2, T2, 0x18),
                 JR_RA, NOP])
    assert len(code) <= JOBLESS_WORDS, len(code)
    return code + [NOP] * (JOBLESS_WORDS - len(code))

# --- workplaces in reach blink green while the popup of a home is open -------------------------
GREEN_SHA1 = '896bbc6505cbbd89198d33470a9a9133e798ce05'     # of FUN_088784c0's 120 words
GREEN_HOOK = (0x08871138, 0x0320F809)          # FUN_08870498: jalr t9, the drawing function of the building's type (delay slot: move t0,s5)
LIGHT_COUNT, LIGHT_BLOCK = 0x089325A4, 0x089325A8      # the town's own light colours as list words: how many, where
JOBS_OF_TYPE, PULSE, SHOWN, POPUP_TOWN = 0x92, 0xBC, 0x1B0, 0x20       # type: "Employees" figure, the slow blink number; popup: record shown, town
POPUP_STATE, POPUP_ON = 0x14, 4                # popup: the interface's flags for it; the one the game itself tests to see if it is up (FUN_08866e84 with 2)
blez = lambda rs, label: ('b', 0x18000000 | rs << 21, label)
JALR_T9, JR_T9 = 0x0320F809, 0x03200008

def green_routine():
    """-> the words for GREEN_AT (the last is GREEN_POPUP, zero), and how many are the routine.
    Entered from the loop that draws the buildings in place of `jalr t9`: a0 the building's
    type, a1 its record, a2 the display list, a3 the loop's notes, t0 the town, t9 the type's
    drawing function, ra back in the loop. Either jumps to t9 with all of these untouched, or
    calls it with a2 moved on by two words and returns to the loop itself with v0 the end of
    the list. Uses at, v1, t1-t8, f0, f1 before the call and v0, t1-t4 after it (the loop keeps
    nothing in those), 16 bytes of stack for ra and the list; writes only to the list."""
    assert LIGHT_BLOCK - LIGHT_COUNT == 4 and lo16(LIGHT_COUNT) < 0x7FFC
    prog = [lbu(T1, 0, A1), lui(T8, hi16(LATCH)), sltiu(T1, T1, OFFICE), bne(T1, ZERO, 'plain'),       # a road, a park, a home: as it was
            lbu(T1, JOBS_OF_TYPE, A0), beq(T1, ZERO, 'plain'),          # a building with no jobs: as it was
            lw(T2, lo16(LATCH + 4), T8), bne(T2, T0, 'plain'),          # no home noted in this town (never: the word is zero)
            lw(V1, lo16(LATCH), T8),                                    # the home noted
            lui(T7, hi16(GREEN_POPUP)), lw(T7, lo16(GREEN_POPUP), T7),  # the popup noted with it (so not zero here)
            lw(T3, POPUP_TOWN, T7), bne(T3, T0, 'plain'), lw(T3, SHOWN, T7),
            bne(T3, V1, 'plain'),                                       # the popup is closed or shows something else
            lw(T2, POPUP_STATE, T7), andi(T2, T2, POPUP_ON), beq(T2, ZERO, 'plain'),      # or is hidden (a menu is up)
            lbu(T2, 0, V1), addiu(T2, T2, -HOMES[0]), sltiu(T2, T2, HOMES[1]), beq(T2, ZERO, 'plain'),      # the record noted is still a home
            li(T3, 2), move(T4, A1), li(T5, 0),
            'axis', lwc1(0, 4, T4), lwc1(1, 4, V1), sub_s(0, 0, 1), trunc_w_s(0, 0), mfc1(T1, 0),     # x, then z: the difference as a whole number,
            sra(T2, T1, 31), xor(T1, T1, T2), subu(T1, T1, T2), addu(T5, T5, T1),                     # its size, added up
            addiu(T4, T4, 4), addiu(T3, T3, -1), bne(T3, ZERO, 'axis'), addiu(V1, V1, 4),
            slti(T5, T5, HOME_LIMIT), beq(T5, ZERO, 'plain'),           # too far for a resident of that home
            lbu(T1, PULSE, A0), sll(T1, T1, 8),                         # the blink number, as the green of a colour
            lui(T2, 0x8F00), or_(T2, T2, T1), sw(T2, 0, A2),            # light 0: ambient colour,
            lui(T2, 0x9000), or_(T2, T2, T1), sw(T2, 4, A2),            # diffuse colour
            addiu(A2, A2, 8),
            addiu(SP, SP, -16), sw(RA, 0, SP), JALR_T9, sw(A2, 4, SP),  # the building, drawn as ever after those two words
            lw(T1, 4, SP), lw(RA, 0, SP), addiu(SP, SP, 16),
            lw(T2, 4, T1), lui(T3, 0x1700), bne(T2, T3, 'lit'), ori(T3, T3, 1),      # its second word, if it is "lighting off",
            sw(T3, 4, T1),                                              # becomes "lighting on"
            'lit', lui(T1, hi16(LIGHT_COUNT)), lw(T3, lo16(LIGHT_COUNT), T1), lw(T2, lo16(LIGHT_BLOCK), T1),
            blez(T3, 'done'), NOP,
            'copy', lw(T4, 0, T2), addiu(T2, T2, 4), sw(T4, 0, V0), addiu(T3, T3, -1), bne(T3, ZERO, 'copy'), addiu(V0, V0, 4),       # the town's own colours again
            'done', JR_RA, NOP,
            'plain', JR_T9, NOP]
    code = link(prog)
    assert len(code) <= GREEN_WORDS - 1, len(code)
    return code + [NOP] * (GREEN_WORDS - len(code)), len(code)

# --- how happy a home is, on the popup's second bubble --------------------------------------------
MOOD_AT, MOOD_WORDS = 0x088DF194, 76           # what FUN_088dee18 no longer needs (after info_routine's 223 words)
assert MOOD_AT + 4 * MOOD_WORDS == INFO_END and MOOD_AT == INFO_AT + 4 * INFO_ROOM
MOOD_LINE, MOOD_MORE = 32, 2                   # characters: a line of the popup; what " +" takes
HAPPY = 1388                                   # label string of ours (ui.json, "added")
NEEDS = 1336                                   # string of ours (ui.json, "added"): a word for each complaint flag from bit 0 up, '/' between them
PLACE_AT, PLACE_TWIN, PLACE_WORDS = 0x08835374, 0x088352A8, 51         # FUN_08835374, unused; FUN_088352a8 is the same: 'place' (section 10)
NEEDS_SCHOOL, NEEDS_SHOWN = 0x30, 0x7CF        # complaint flags: bits 4 and 5 are shown as bit 3 (a school); the bits that have a word
mult = lambda rs, rt: 0x00000018 | rs << 21 | rt << 16
movn = lambda rd, rs, rt: 0x0000000B | rs << 21 | rt << 16 | rd << 11       # rd = rs if rt is not zero

def mood_routine(at):
    """-> the words for MOOD_AT and for NEEDS_AT. Both are called by 'extra' (jobs_routine) for a
    home, write a line where s1 is, and end in 'line' (LINE_AT), which gives it to the next
    text and returns to the caller. s0 popup; s4 keeps ra; on the caller's stack 24 the flags,
    32..43 for 'item' (at['item']), which writes a label and a number.
    'mood' (MOOD_AT; t0 the building's record, t8 its kind less 6) writes "Happy|n%":
    n = (255 - m) * 100 / 255, m the record's count of complaints (+0x15: the building blinks
    red from 100, faster from 200, so from 60% and 21% down); for a block of flats the worst of
    its families' records (chained at +0xC, as the red blinking takes it, FUN_0889080c). It
    leaves the complaint flags (+0x18; for a block of flats those of all its records).
    'needs' (NEEDS_AT, after 'mood'; it goes on into the words after 'mood' here) writes
    "Require|" and the word for each flag that is set, taken from the string NEEDS, with ", "
    between them; nothing at all, and no line, if no flag is set. A word must end within
    MOOD_LINE characters, and MOOD_MORE sooner if a flag is left after it; when one does not
    fit, " +" is written over the ", " before it and that is the end. One character may be
    written past MOOD_LINE before the length is looked at, and a separator after that; the
    caller's line has room (BUBBLE_FRAME)."""
    assert BUBBLE_LINE + 2 * (MOOD_LINE + 3) <= BUBBLE_FRAME
    prog = ['mood', move(S4, RA), lui(AT, 1),
            lw(T4, 0x20, S0), ori(AT, AT, 0x54), addu(T4, T4, AT),      # the town's buildings
            move(A2, ZERO), move(A3, ZERO),
            'family', lbu(T5, 0x15, T0), lhu(T6, 0x18, T0), or_(A3, A3, T6),      # every family's complaint flags,
            sltu(T6, A2, T5), movn(A2, T5, T6),                         # the most complaints
            sltiu(T7, T8, 4), bne(T7, ZERO, 'worst'), lh(T5, 0xC, T0),  # a house (kinds 6-9) is one record
            beq(T5, ZERO, 'worst'), sll(T6, T5, 5),
            sll(T7, T5, 2), subu(T6, T6, T7), beq(ZERO, ZERO, 'family'), addu(T0, T4, T6),
            'worst', andi(T7, A3, NEEDS_SCHOOL), sltu(T7, ZERO, T7), sll(T7, T7, 3), or_(A3, A3, T7),      # any school: bit 3
            andi(A3, A3, NEEDS_SHOWN), sw(A3, 24, SP),
            li(T5, 255), subu(A2, T5, A2), li(T6, 100), mult(A2, T6), mflo(A2), div(A2, T5), mflo(A2),
            li(A1, HAPPY), jal(at['item']), li(A3, -1),                 # "Happy|n"
            li(T3, 0x25), sh(T3, 0, S1), addiu(S1, S1, 2),              # "%"
            'end', j(LINE_AT), move(RA, S4),                            # the line goes to its text
            # t6 the flags not yet looked at (bit 0: the one this word is for), v0 the next character of the words,
            # t9 where a word must end if more follow
            'word', beq(T6, ZERO, 'end'), srl(T2, T6, 1),
            sltiu(T2, T2, 1), sll(T2, T2, 2), addu(T4, T9, T2),        # t4: where this word must end (the last may use the whole line)
            andi(T7, T6, 1), sll(T7, T7, 1), move(T5, S1),             # flag clear: the word is written and not kept
            'char', lhu(T3, 0, V0), addiu(V0, V0, 2), beq(T3, ZERO, 'end'), xori(T2, T3, 0x2F),       # the end of the words; '/' the end of this one
            beq(T2, ZERO, 'sep'), sh(T3, 0, S1),                       # (the '/' is written too, and then written over)
            addu(S1, S1, T7), sltu(T2, T4, S1), beq(T2, ZERO, 'char'), NOP,
            addiu(S1, T5, -2 * MOOD_MORE), li(T3, 0x20), sh(T3, 0, S1), li(T3, 0x2B), sh(T3, 2, S1),      # too long: " +" over the ", " before it
            beq(ZERO, ZERO, 'end'), addiu(S1, S1, 2 * MOOD_MORE),
            'sep', srl(T6, T6, 1), beq(T6, ZERO, 'end'), li(T3, 0x2C),  # more follow: ", " (kept if this word was)
            sh(T3, 0, S1), li(T3, 0x20), sh(T3, 2, S1), sll(T7, T7, 1), beq(ZERO, ZERO, 'word'), addu(S1, S1, T7)]
    needs = link([lw(T6, 24, SP), bne(T6, ZERO, 'some'), move(S4, RA),
            JR_RA, NOP,                                                 # no flag: no line
            'some', li(A1, REQUIRE), li(A2, 0), jal(at['item']), li(A3, -1),   # "Require|0",
            addiu(S1, S1, -2),                                          # without the 0 ('item' always writes a number)
            lw(A0, 4, S0), jal(GET_STRING), li(A1, NEEDS),              # v0: the words
            lw(T6, 24, SP), j(MOOD_AT + 4 * [x for x in prog if not isinstance(x, str) or x == 'word'].index('word')),
            addiu(T9, SP, BUBBLE_LINE + 2 * (MOOD_LINE - MOOD_MORE))])
    assert len(needs) <= NEEDS_WORDS, len(needs)
    assert MOOD_MORE == 2
    code = link(prog)
    assert len(code) <= MOOD_WORDS, len(code)
    return code + [NOP] * (MOOD_WORDS - len(code)), needs + [NOP] * (NEEDS_WORDS - len(needs))

# --- opening hours on popups, hours and figures on the Select Building list --------------------
HOURS_AT, HOURS_WORDS = 0x088A3960, 110        # FUN_088a37bc: the copy of the rows written out eight at a time, never run (section 9)
HOURS_SHA1 = '54dd5b66aea42e9a91f6bdc39dd67b2d45ec5f6e'     # of those 110 words
HOURS_SKIP = (0x088A3958, 0x1420006F, 0x1000006F)      # bnez at -> b: eight rows or fewer (always) go to the loop at 0x088A3B18
HOURS_LIST_HOOK = (0x088A36C8, 0x0C000000 | TEXT_SET >> 2)         # FUN_088a354c: jal TEXT_SET for the size (a0 the row's third text, a1 sp + 32: "2x2")
HOURS_BUF, HOURS_BUF_WORDS, HOURS_BUF_SHA1 = 0x088A3BD8, 69, '585ae7efe0df66229ef15c1aaa564c3103e30d9e'      # a second such part: the buffer is its first words
HOURS_BUF_SKIP = (0x088A3BD0, 0x14200046, 0x10000046)  # bnez at -> b: on to the loop at 0x088A3CEC
HOURS_ROOM = 22                                # characters of the buffer: a row's "4x3  17-24  Jobs|26" is 19
COUNT_AT = HOURS_BUF + 4 * ((2 * HOURS_ROOM + 3) // 4); COUNT_WORDS = HOURS_BUF_WORDS - (2 * HOURS_ROOM + 3) // 4     # 'count' (section 10), after the buffer
LINE_AT, LINE_WORDS = PTS_PIX - 4 * 28, 28     # 'line' (section 10), just below the points text
FAM, RES, JOBS = 1340, 1348, 1380              # label strings of ours (ui.json, "added")
OPEN_HOUR, CLOSE_HOUR, CATEGORY, FAMILIES, PER_FAMILY = 0x94, 0x95, 0x89, 0x91, 0x92      # of a building type (PER_FAMILY is also its employees)
HOURS_BLANK = 0x88                             # the blank as wide as a digit (PTS_BLANK)

def hours_routine():
    """-> the words for HOURS_AT, {'list': address, 'hours': address}.
    'list' is entered in place of TEXT_SET in the loop that fills the rows: a1 the size as text
    (on the caller's stack), s0 the type, s1 the row (its third text at +0x3C), s5 the screen
    (strings at +4). It builds the row's text in the buffer and goes on to TEXT_SET with it.
    It uses only registers a called function may change, and no stack: t9 keeps ra, t8 the ra
    of 'hours' and 'item', t1 is where the next character goes, t5 the second character of a
    gap (0: a space alone), t0 the type, v0 where the hours' column ends.
    'hours' (t0 the type, t1 where to write, t5 as above; also called by 'extra' of
    jobs_routine) writes nothing unless the type's category is 2-7; it uses at, v1, a3,
    t2-t4, t6-t8. GET_STRING changes v0, v1 and at."""
    assert len('4x3  17-24  Jobs|26') + 1 <= HOURS_ROOM
    prog = [
            'list', move(T9, RA), li(T5, HOURS_BLANK), *la(T1, HOURS_BUF),
            call('copy'), move(T0, S0),                                # "2x2"
            call('hours'), addiu(V0, T1, 2 * (2 + 5)),                 # the gap and the hours; five characters' room for them
            lbu(T2, CATEGORY, S0), li(T3, 1), bne(T2, T3, 'work'), lbu(A2, PER_FAMILY, S0),
            li(A1, FAM), call('item'), lbu(A2, FAMILIES, S0),          # a home: "Fam|1", "Res|4"
            li(A1, RES), beq(ZERO, ZERO, 'last'), lbu(A2, PER_FAMILY, S0),
            'work', beq(A2, ZERO, 'set'), li(T2, HOURS_BLANK),         # nobody works there: no more
            'pad', sltu(T3, T1, V0), beq(T3, ZERO, 'last'), li(A1, JOBS),      # blanks up to the end of the hours' column, then "Jobs|4"
            sh(T2, 0, T1), beq(ZERO, ZERO, 'pad'), addiu(T1, T1, 2),
            'last', call('item'), NOP,
            'set', sh(ZERO, 0, T1), *la(A1, HOURS_BUF), lw(A0, 0x3C, S1), j(TEXT_SET), move(RA, T9),
            # the string at a1 to t1, which is left at its end
            'copy', lhu(T2, 0, A1), addiu(A1, A1, 2), sh(T2, 0, T1), bne(T2, ZERO, 'copy'), addiu(T1, T1, 2),
            JR_RA, addiu(T1, T1, -2),
            # a space, and the blank if t5 has it
            'gap', li(V1, 0x20), sh(V1, 0, T1), beq(T5, ZERO, 'gapped'), addiu(T1, T1, 2),
            sh(T5, 0, T1), addiu(T1, T1, 2),
            'gapped', JR_RA, NOP,
            # the hours of the type t0, after a gap; nothing for a home or what is not a building of the list
            'hours', lbu(T2, CATEGORY, T0), addiu(T2, T2, -2), sltiu(T2, T2, 6), beq(T2, ZERO, 'told'), move(T8, RA),
            call('gap'), lbu(T4, OPEN_HOUR, T0),
            lbu(A3, CLOSE_HOUR, T0), bne(T4, A3, 'from'), li(T2, 0x2D),        # "9", then "-"
            li(T4, 24), li(T2, 0x68),                                  # the same hour twice: "24", then "h"
            'from', call('number'), NOP,
            sh(T2, 0, T1), addiu(T1, T1, 2),
            li(AT, 0x2D), bne(T2, AT, 'told'), li(T4, 24),
            call('number'), movn(T4, A3, A3),                          # the closing hour, midnight as 24
            'told', jr(T8), NOP,
            # t4, 0-99, as one or two digits
            'number', li(T3, 10), div(T4, T3), mflo(T6), mfhi(T7), beq(T6, ZERO, 'ones'), addiu(T6, T6, 0x30),
            sh(T6, 0, T1), addiu(T1, T1, 2),
            'ones', addiu(T7, T7, 0x30), sh(T7, 0, T1), JR_RA, addiu(T1, T1, 2),
            # a gap, the string of ours at offset a1, the colon with its space, the number a2
            'item', move(T8, RA), call('gap'), NOP,
            jal(GET_STRING), lw(A0, 4, S5),
            call('copy'), move(A1, V0),
            li(T2, 0x7C), sh(T2, 0, T1), addiu(T1, T1, 2),
            move(T4, A2), beq(ZERO, ZERO, 'number'), move(RA, T8)]
    code = link_at(prog, HOURS_AT)
    where = lambda label: HOURS_AT + 4 * [x for x in prog if not isinstance(x, str) or x == label].index(label)
    assert len(code) <= HOURS_WORDS and 2 * HOURS_ROOM <= 4 * HOURS_BUF_WORDS, len(code)
    return code + [NOP] * (HOURS_WORDS - len(code)), {x: where(x) for x in ('list', 'hours')}, len(code)
jr = lambda rs: 0x00000008 | rs << 21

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
    if not EXTRAS: sys.exit(0)                          # the translation alone: none of the added town information (sections 4 to 10)
    import hashlib
    # Sections 4 to 10: everything is looked at first, then written.
    area = lambda va, n: [w(va + 4 * i) for i in range(n)]
    sha1 = lambda words: hashlib.sha1(struct.pack('<%dI' % len(words), *words)).hexdigest()
    used = lambda words: len(words) - next((i for i, x in enumerate(words[::-1]) if x), len(words))
    jobs, at, parts = jobs_routine(); n_jobs = (JOBS_END - JOBS_AT) // 4
    (line_at, line, _), (count_at, count, _), (place_at, place, _), (place2_at, place2, _) = parts
    home = home_routine(at); mood, needs = mood_routine(at)
    info = info_routine(); n_info = (INFO_END - INFO_AT) // 4; jobless = jobless_routine()
    green, n_green = green_routine()
    green[(place2_at - GREEN_AT) // 4:(place2_at - GREEN_AT) // 4 + len(place2)] = place2      # the spare words after it: the matrix (zero) and half of 'place'
    hours, hours_at, n_hours = hours_routine(); buf_words = (2 * HOURS_ROOM + 3) // 4
    buf = [0] * buf_words + count + [NOP] * (COUNT_WORDS - len(count))                          # the list's buffer, then 'count'
    place += [NOP] * (PLACE_WORDS - len(place))
    for va, own, what in BUBBLE_OWN:
        if area(va, len(own)) != own: sys.exit('ERROR: unexpected code at %#x (%s; a BOOT.BIN from an older version of this tool?); nothing written' % (va, what))
    cur = area(JOBS_AT, n_jobs)
    if cur != jobs:
        if w(JOBS_SEP[0]) not in JOBS_SEP[1:]: sys.exit('ERROR: unexpected code at %#x: %08x (building popup); nothing written' % (JOBS_SEP[0], w(JOBS_SEP[0])))
        cur[(JOBS_SEP[0] - JOBS_AT) // 4] = JOBS_SEP[2]
        if sha1(cur) != JOBS_SHA1: sys.exit('ERROR: unexpected code at %#x (building popup); nothing written' % JOBS_AT)
    if FONT_AT + (size_word & 0xFFFF) > line_at: sys.exit('ERROR: the font reaches into the popup routine at %#x; nothing written' % line_at)
    if area(line_at, LINE_WORDS) not in ([0] * LINE_WORDS, line + [0] * (LINE_WORDS - len(line))): sys.exit('ERROR: routine area at %#x is not empty; nothing written' % line_at)
    if area(HOME_AT, HOME_WORDS) not in (area(HOME_TWIN, HOME_WORDS), home): sys.exit('ERROR: unexpected code at %#x (the copy of FUN_0886b03c); nothing written' % HOME_AT)
    if w(HOME_POINTER[0]) not in HOME_POINTER[1:]: sys.exit('ERROR: unexpected pointer at %#x: %08x; nothing written' % (HOME_POINTER[0], w(HOME_POINTER[0])))
    cur = area(JOBLESS_AT, JOBLESS_WORDS)
    if cur != jobless and sha1(cur) != JOBLESS_SHA1: sys.exit('ERROR: unexpected code at %#x (room for the count of residents without work); nothing written' % JOBLESS_AT)
    cur_info = area(INFO_AT, n_info)
    if cur_info[:len(info)] != info and sha1(cur_info) != INFO_SHA1: sys.exit('ERROR: unexpected code at %#x (Town Info); nothing written' % INFO_AT)
    cur = area(GREEN_AT, GREEN_WORDS)
    if cur[:-1] != green[:-1] and sha1(cur) != GREEN_SHA1: sys.exit('ERROR: unexpected code at %#x (room for the green blink); nothing written' % GREEN_AT)
    if w(GREEN_HOOK[0]) not in (GREEN_HOOK[1], jal(GREEN_AT)): sys.exit('ERROR: unexpected code at %#x: %08x (building drawing); nothing written' % (GREEN_HOOK[0], w(GREEN_HOOK[0])))
    cur = area(MOOD_AT, MOOD_WORDS)
    if cur != mood and (cur_info[:len(info)] == info and any(cur)): sys.exit('ERROR: routine area at %#x is not empty; nothing written' % MOOD_AT)
    cur = area(NEEDS_AT, NEEDS_WORDS)
    if cur != needs and sha1(cur) != NEEDS_SHA1: sys.exit('ERROR: unexpected code at %#x (unused name-only popup); nothing written' % NEEDS_AT)
    if area(PLACE_AT, PLACE_WORDS) not in (area(PLACE_TWIN, PLACE_WORDS), place): sys.exit('ERROR: unexpected code at %#x (the copy of FUN_088352a8); nothing written' % PLACE_AT)
    cur = area(HOURS_AT, HOURS_WORDS)
    if cur != hours and sha1(cur) != HOURS_SHA1: sys.exit('ERROR: unexpected code at %#x (room for the opening hours); nothing written' % HOURS_AT)
    cur = area(HOURS_BUF, HOURS_BUF_WORDS)
    if cur[buf_words:] != buf[buf_words:] and sha1(cur) != HOURS_BUF_SHA1: sys.exit('ERROR: unexpected code at %#x (room for the buffer of the opening hours); nothing written' % HOURS_BUF)
    words = INFO_COUNTS + BUBBLE_TEXTS + [
        (HOURS_SKIP[0], HOURS_SKIP[1], HOURS_SKIP[2], 'list scrolling: the part never run is skipped'),
        (HOURS_BUF_SKIP[0], HOURS_BUF_SKIP[1], HOURS_BUF_SKIP[2], 'list scrolling: the second part never run is skipped'),
        (HOURS_LIST_HOOK[0], HOURS_LIST_HOOK[1], jal(hours_at['list']), 'FUN_088a354c: the size on a row of the list'),
        (BUBBLE_HOOK[0], BUBBLE_HOOK[1], jal(at['extra']), 'FUN_088ddbac: the popup filled'),
        (PLATE_HOOK[0], PLATE_HOOK[1], jal(at['plate']), 'FUN_088dde50: the plate drawn')]
    for va, old, new, what in words:
        if w(va) not in (old, new): sys.exit('ERROR: unexpected code at %#x: %08x (%s); nothing written' % (va, w(va), what))
    for va, block in ((JOBS_AT, jobs), (line_at, line), (HOME_AT, home), (JOBLESS_AT, jobless), (GREEN_AT, green), (MOOD_AT, mood), (NEEDS_AT, needs),
                      (PLACE_AT, place), (HOURS_AT, hours), (HOURS_BUF, buf)):
        struct.pack_into('<%dI' % len(block), b, va + DELTA, *block)
    struct.pack_into('<%dI' % INFO_ROOM, b, INFO_AT + DELTA, *(info + [NOP] * (INFO_ROOM - len(info))))
    struct.pack_into('<I', b, HOME_POINTER[0] + DELTA, HOME_TWIN)
    struct.pack_into('<I', b, GREEN_HOOK[0] + DELTA, jal(GREEN_AT))
    for va, old, new, what in words: struct.pack_into('<I', b, va + DELTA, new)
    open(sys.argv[2], 'wb').write(b)
    print('building popup: %d of %d words at %#x rewritten (the shops\' line, and the second bubble: %d words at %#x, %d at %#x, %d at %#x, %d at %#x, a matrix at %#x), 2 calls redirected, %d numbers changed'
          % (used(jobs), n_jobs, JOBS_AT, len(line), line_at, len(count), count_at, used(place), place_at, len(place2), place2_at, ALT2, len(BUBBLE_TEXTS)))
    print('distance from the last home: %d words at %#x (1 pointer moved to its twin)' % (HOME_WORDS, HOME_AT))
    print('Town Info: free homes, open jobs, residents without and with work, %d of %d words at %#x rewritten, %d numbers changed' % (len(info), n_info, INFO_AT, len(INFO_COUNTS)))
    print('green blink: routine of %d words at %#x (of %d, the last one the popup noted), 1 call redirected' % (n_green, GREEN_AT, GREEN_WORDS))
    print('home happiness and complaints: routine of %d words at %#x and %d at %#x' % (used(mood), MOOD_AT, used(needs), NEEDS_AT))
    print('opening hours: routine of %d words at %#x (of %d) and a buffer of %d at %#x, 1 call redirected, 2 branches made unconditional' % (n_hours, HOURS_AT, HOURS_WORDS, buf_words, HOURS_BUF))
