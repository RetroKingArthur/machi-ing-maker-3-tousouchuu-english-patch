"""Swap the O and X buttons inside the game (western layout: X confirms, O cancels).

  apply  BOOT.BIN        patch in place; run after ui_tool.py (uses the last free words beside it)

FUN_08836e70 is the only reader of the controller. It derives "held", "previous" and
"pressed" from the button word of the first sample (pad+4). The patch routes both of its
paths through a small routine that returns that word with bits 13 (O) and 14 (X) exchanged.
The raw sample buffer itself is left as the PSP delivered it."""
import struct, sys

DELTA = -0x8803E4C
ROUTINE = 0x0889B21C            # 8 unused words after the interface-string lookup
ROUTINE_CODE = [0x8E050004,     # lw   a1,4(s0)        button word
                0x00050842,     # srl  at,a1,1
                0x00250826,     # xor  at,at,a1
                0x30212000,     # andi at,at,0x2000    1 if O and X differ
                0x00011840,     # sll  v1,at,1
                0x00230825,     # or   at,at,v1        0x6000 if they differ
                0x03E00008,     # jr   ra
                0x00A12826]     # xor  a1,a1,at        (delay slot) exchange the two bits
JAL = 0x0C000000 | (ROUTINE >> 2)
SITES = [                        # (address, original word, new word)
    (0x08836F30, 0x8E030004, JAL),          # first read:  lw v1,4(s0)      -> jal routine
    (0x08836F38, 0xAE030088, 0xAE050088),   #              sw v1,0x88(s0)   -> sw a1,0x88(s0)
    (0x08836F40, 0xAE030084, 0xAE050084),   #              sw v1,0x84(s0)   -> sw a1,0x84(s0)
    (0x08836F7C, 0x8E050004, JAL),          # every frame: lw a1,4(s0)      -> jal routine
]
UNCHANGED = [(0x08836F34, 0xAE000080),      # sw zero,0x80(s0): becomes the first jal's delay slot
             (0x08836F80, 0x8E040084)]      # lw a0,0x84(s0):   becomes the second jal's delay slot

if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'apply': sys.exit(__doc__)
    b = bytearray(open(sys.argv[2], 'rb').read()); bad = []
    w = lambda va: struct.unpack_from('<I', b, va + DELTA)[0]
    for va, old, new in SITES:
        if w(va) not in (old, new): bad.append('unexpected code at %#x: %08x' % (va, w(va)))
    for va, word in UNCHANGED:
        if w(va) != word: bad.append('unexpected code at %#x: %08x' % (va, w(va)))
    cave = [w(ROUTINE + 4 * i) for i in range(8)]
    if cave not in ([0] * 8, ROUTINE_CODE): bad.append('space at %#x is not free' % ROUTINE)
    if bad:
        for x in bad: print('ERROR:', x)
        sys.exit('%d problem(s); nothing written' % len(bad))
    struct.pack_into('<8I', b, ROUTINE + DELTA, *ROUTINE_CODE)
    for va, old, new in SITES: struct.pack_into('<I', b, va + DELTA, new)
    open(sys.argv[2], 'wb').write(b)
    print('controller: O and X exchanged in the game (%d code words)' % (8 + len(SITES)))
