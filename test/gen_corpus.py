#!/usr/bin/env python3
"""Decode corpus for the Falcon differential: one instruction per 8-byte slot (the longest Falcon
instruction is 6 bytes; envydis needs the trailing bytes of an incomplete one).
  gen_corpus.py <out.bin> [random-slots] [seed] [--quick]
Full corpus (default), 17,222,416 slots plus the random ones:
  1. every value of the first three bytes, each with a random 5-byte tail (16,777,216). Falcon
     decodes its opcode, sub-opcode and register fields from bytes 0-2, so every encoding of those
     bytes is decoded once, whatever the don't-care bits in them are;
  2. every value of bytes 2-3 behind the four crypto command prefixes f5 3c/7c/bc/fc (262,144):
     the coprocessor command is selected by byte 3;
  3. every value of the first two bytes with an all-zero and an all-ones tail (131,072);
  4. <random-slots> fully random slots (default 50000).
--quick: the old corpus, every value of the first two bytes with four tails (all-zero, all-ones,
two random: 262,144) and the random slots. It cannot reach most don't-care bits of byte 2 and
the crypto commands of byte 3."""
import random
import sys

args = [a for a in sys.argv[1:] if a != "--quick"]
quick = len(args) != len(sys.argv) - 1
out = args[0]
nrand = int(args[1]) if len(args) > 1 else 50000
rnd = random.Random(int(args[2]) if len(args) > 2 else 1)
n = 0
with open(out, "wb") as f:
    if quick:
        for w in range(0x10000):
            for t in (bytes(6), b"\xff" * 6, rnd.randbytes(6), rnd.randbytes(6)):
                f.write(bytes([w & 0xff, w >> 8]) + t)
                n += 1
    else:
        for hi in range(0x100):
            buf = bytearray()
            for lo in range(0x10000):
                buf += bytes([lo & 0xff, lo >> 8, hi]) + rnd.randbytes(5)
            f.write(buf)
            n += 0x10000
        for b1 in (0x3c, 0x7c, 0xbc, 0xfc):
            buf = bytearray()
            for w in range(0x10000):
                buf += bytes([0xf5, b1, w & 0xff, w >> 8]) + rnd.randbytes(4)
            f.write(buf)
            n += 0x10000
        for w in range(0x10000):
            for t in (bytes(6), b"\xff" * 6):
                f.write(bytes([w & 0xff, w >> 8]) + t)
                n += 1
    for _ in range(nrand):
        f.write(rnd.randbytes(8))
        n += 1
print(f"{n} slots -> {out}")
