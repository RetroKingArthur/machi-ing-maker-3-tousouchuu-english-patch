#!/usr/bin/env python3
"""Decrypt the game's executable (the "~PSP" EBOOT.BIN on the disc) in plain Python.

  python3 tools/eboot_decrypt.py EBOOT.BIN OUT.BIN

tools/patch_iso.py calls this by itself; nothing has to be installed and no emulator is needed.

The method is the PSP's own, as documented by the open-source emulators (this follows PPSSPP's
Core/ELF/PrxDecrypter.cpp, "type 2", and ext/libkirk/kirk_engine.c; both GPL). Only what this
one game needs is here: its tag (0xD91612F0), AES-128 in CBC mode with a zero start block, and
SHA-1 for the header check. The result is the same file PPSSPP writes with its "Dump decrypted
EBOOT.BIN on game boot" option, byte for byte."""
import hashlib, struct, sys

TAG = 0xD91612F0
SEED = bytes.fromhex('9E20E1CDD788DEC0319B10AFC5B87323')        # this tag's seed
VAULT = bytes.fromhex('115A5D20D53A8DD39CC5AF410F0F186F')       # the stored key the tag names (number 0x5D)
MASTER = bytes.fromhex('98C940975C1D10E87FE60EA3FD03A8BA')      # unwraps the per-file key (decryption command 1)

# ---- AES-128, decryption only ----
def _tables():
    sbox = [0] * 256; p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80: q ^= 0x09
        x = q ^ ((q << 1 | q >> 7) & 0xFF) ^ ((q << 2 | q >> 6) & 0xFF) ^ ((q << 3 | q >> 5) & 0xFF) ^ ((q << 4 | q >> 4) & 0xFF)
        sbox[p] = x ^ 0x63
        if p == 1: break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox): inv[v] = i
    def mul(a, b):
        r = 0
        while b:
            if b & 1: r ^= a
            a = ((a << 1) ^ 0x11B) if a & 0x80 else a << 1; b >>= 1
        return r
    t = [[0] * 256 for _ in range(4)]                  # inverse S-box and inverse MixColumns in one look-up
    for x in range(256):
        s = inv[x]; w = (mul(s, 14) << 24) | (mul(s, 9) << 16) | (mul(s, 13) << 8) | mul(s, 11)
        for k in range(4): t[k][x] = ((w >> (8 * k)) | (w << (32 - 8 * k))) & 0xFFFFFFFF
    return sbox, inv, t, mul
SBOX, INV, T, _mul = _tables()

def _round_keys(key):
    """Round keys for the equivalent inverse cipher, as 11 lists of 4 big-endian words."""
    w = list(struct.unpack('>4I', key)); rc = 1
    for i in range(4, 44):
        t = w[i - 1]
        if i % 4 == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (SBOX[t >> 24] << 24) | (SBOX[(t >> 16) & 255] << 16) | (SBOX[(t >> 8) & 255] << 8) | SBOX[t & 255]
            t ^= rc << 24; rc = _mul(rc, 2)
        w.append(w[i - 4] ^ t)
    rk = [w[4 * r:4 * r + 4] for r in range(10, -1, -1)]
    for r in range(1, 10):                              # middle rounds: through inverse MixColumns
        rk[r] = [T[0][SBOX[v >> 24]] ^ T[1][SBOX[(v >> 16) & 255]] ^ T[2][SBOX[(v >> 8) & 255]] ^ T[3][SBOX[v & 255]] for v in rk[r]]
    return rk

def cbc_decrypt(key, data):
    """AES-128-CBC with a zero start block. A last part shorter than 16 bytes is decrypted as a
    full block read from what follows it in 'data' and cut to length (as the reference does)."""
    rk = _round_keys(key); T0, T1, T2, T3 = T; inv = INV
    n = len(data); full = -(-n // 16) * 16; data = bytes(data) + bytes(full - n)
    words = struct.unpack('>%dI' % (full // 4), data); out = []
    p0 = p1 = p2 = p3 = 0
    k0 = rk[0]; mid = rk[1:10]; kl = rk[10]
    for i in range(0, full // 4, 4):
        c0, c1, c2, c3 = words[i:i + 4]
        s0 = c0 ^ k0[0]; s1 = c1 ^ k0[1]; s2 = c2 ^ k0[2]; s3 = c3 ^ k0[3]
        for k in mid:
            t0 = T0[s0 >> 24] ^ T1[(s3 >> 16) & 255] ^ T2[(s2 >> 8) & 255] ^ T3[s1 & 255] ^ k[0]
            t1 = T0[s1 >> 24] ^ T1[(s0 >> 16) & 255] ^ T2[(s3 >> 8) & 255] ^ T3[s2 & 255] ^ k[1]
            t2 = T0[s2 >> 24] ^ T1[(s1 >> 16) & 255] ^ T2[(s0 >> 8) & 255] ^ T3[s3 & 255] ^ k[2]
            s3 = T0[s3 >> 24] ^ T1[(s2 >> 16) & 255] ^ T2[(s1 >> 8) & 255] ^ T3[s0 & 255] ^ k[3]
            s0, s1, s2 = t0, t1, t2
        out.append(((inv[s0 >> 24] << 24) | (inv[(s3 >> 16) & 255] << 16) | (inv[(s2 >> 8) & 255] << 8) | inv[s1 & 255]) ^ kl[0] ^ p0)
        out.append(((inv[s1 >> 24] << 24) | (inv[(s0 >> 16) & 255] << 16) | (inv[(s3 >> 8) & 255] << 8) | inv[s2 & 255]) ^ kl[1] ^ p1)
        out.append(((inv[s2 >> 24] << 24) | (inv[(s1 >> 16) & 255] << 16) | (inv[(s0 >> 8) & 255] << 8) | inv[s3 & 255]) ^ kl[2] ^ p2)
        out.append(((inv[s3 >> 24] << 24) | (inv[(s2 >> 16) & 255] << 16) | (inv[(s1 >> 8) & 255] << 8) | inv[s0 & 255]) ^ kl[3] ^ p3)
        p0, p1, p2, p3 = c0, c1, c2, c3
    return struct.pack('>%dI' % len(out), *out)[:n]

assert cbc_decrypt(bytes(range(16)), bytes.fromhex('69c4e0d86a7b0430d8cdb78070b4c55a')) == bytes.fromhex('00112233445566778899aabbccddeeff'), 'AES self-test'

def xor(a, b): return bytes(x ^ y for x, y in zip(a, b))

def decrypt(prx):
    """The encrypted EBOOT.BIN -> the decrypted file (same length; the program is its first
    'elf size' bytes, the rest is left over from the encrypted file, as in PPSSPP's dump)."""
    if prx[:4] == b'\x7fELF': return bytes(prx)                        # already decrypted
    if prx[:4] != b'~PSP': raise ValueError('not a PSP executable (no "~PSP" at the start)')
    tag = struct.unpack_from('<I', prx, 0xD0)[0]
    if tag != TAG: raise ValueError('encryption tag %08X: only %08X (this game) is handled' % (tag, TAG))
    if any(prx[0xD4:0xD4 + 0x58]): raise ValueError('unexpected data in the header')
    seed = b''.join(bytes([i]) + SEED[1:] for i in range(9)); xorbuf = cbc_decrypt(VAULT, seed)
    ident, sha, meta, head = prx[0x140:0x150], prx[0x12C:0x140], prx[0xB0:0xC0], prx[:0x80]
    kirk = prx[0x80:0xB0] + prx[0xC0:0xD0]
    blob = ident + sha + kirk; blob = cbc_decrypt(VAULT, blob[:0x60]) + blob[0x60:]
    ident, sha, kirk = blob[:0x10], blob[0x10:0x24], blob[0x24:0x64]
    check = hashlib.sha1(prx[0xD0:0xD4] + xorbuf[:0x10] + bytes(0x58) + ident + kirk + meta + head).digest()
    if check != sha: raise ValueError('the header check failed: the file is damaged or not this game')
    keys = xor(cbc_decrypt(VAULT, xor(kirk, xorbuf[0x10:0x50])), xorbuf[0x50:0x90])       # the command-1 header's first 0x40 bytes
    size, offset = struct.unpack_from('<II', meta, 0)
    key = cbc_decrypt(MASTER, keys[:0x20])[:16]
    out = bytearray(prx)
    out[0x40:0xD0] = keys + bytes(0x20) + struct.pack('<I', 1) + bytes(12) + meta + bytes(16)        # what the reference leaves in its buffer
    out[0xD0:0x150] = head
    assert len(out) == len(prx)
    start = 0x40 + 0x90 + offset
    plain = cbc_decrypt(key, bytes(out[start:start + -(-size // 16) * 16]))
    out[:len(plain)] = plain
    if out[:4] != b'\x7fELF': raise ValueError('decryption did not give an executable')
    return bytes(out)

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    open(sys.argv[2], 'wb').write(decrypt(open(sys.argv[1], 'rb').read())); print('wrote', sys.argv[2])
