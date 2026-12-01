# Ghidra-Rare notes: Falcon (NVIDIA Falcon)

This is the Ghidra-Rare fork of [marysaka/ghidra_falcon](https://github.com/marysaka/ghidra_falcon).
Ghidra-Rare tested it against envytools' `envydis` (MIT, run as a black box) and the envytools
Falcon documentation, and fixed what the tests found. Authors, upstream commit and the list of
changes are in [CREDITS.md](CREDITS.md); the upstream todo list and its status are in
[README.md](README.md). It targets Ghidra 12.1.4 and also builds on 12.1.3 and 12.2; prebuilt zips
are on the fork's Releases page.

## What it covers

| Language ID | envydis variant | Description |
|---|---|---|
| `falcon:LE:32:v0` | `-V fuc0` | Falcon v0 (G98-era units) |
| `falcon:LE:32:v3` | `-V fuc3` | Falcon v3 |
| `falcon:LE:32:v4` | `-V fuc4` | Falcon v4 |
| `falcon:LE:32:v5` | `-V fuc5 -F crypt` | Falcon v5 with the crypto coprocessor |
| `falcon:LE:32:v6` | `-V fuc6 -F crypt` | Falcon v6 with the crypto coprocessor |

- Every instruction envydis decodes for these variants, in envydis' syntax (with commas and without
  `$`).
- Semantics: sized (8/16/32-bit) ALU operations with the c/o/s/z flags in `csw`, shifts with carry,
  multiply, divide/modulo, bitfield `extr`/`extrs`/`ins`, `sext`, `xbit`, bit operations, every
  data addressing mode (`D[rN+imm]`, `D[rN+rM*size]`, `D[sp+imm]`, `D[sp+rN*size]`), stack
  `push`/`pop`/`mpush`/`mpop*`, calls and returns, conditional branches on flags and predicates,
  compare-and-branch, `setp`, I/O through an `io` address space. Pcodeops: see Known gaps.
- Spec files: cspec (arguments r10-r14, stack return address, as upstream), pspec (volatile I/O
  space), and the NVIDIA GR bootloader loader (Java).

## Testing

Requirements: Ghidra (`GHIDRA_INSTALL_DIR`; the suite links this directory in as
`Ghidra/Processors/Falcon`) and envytools: `test/build-oracles.sh <dir>` builds `envydis`,
`envyas` and the `test/slotdis.c` driver at a pinned commit.

```
test/run-tests.sh [workdir]          # compile, decode diff, every-entry test, emulator, faucon.asm
test/run-tests.sh [workdir] --real   # ... plus nouveau's falcon firmware
QUICK=1 test/run-tests.sh [workdir]  # the small 2-byte corpus (a few minutes instead of ~8)
```

## Results

### Decoding vs envydis

`test/gen_corpus.py` writes one instruction per 8-byte slot, 17,220,432 slots: every value of the
first three bytes with a random tail (16,777,216; Falcon's opcode, sub-opcode and register fields
all lie in bytes 0-2), every value of bytes 2-3 behind the crypto command prefixes `f5 3c/7c/bc/fc`
(262,144; the command is in byte 3), every value of the first two bytes with an all-zero and an
all-ones tail (131,072), and 50,000 random slots.

| Language | Exact | Semantic | Both invalid | Differences |
|---|---|---|---|---|
| v0 | 4,853,727 | 93,682 | 12,273,023 | 0 |
| v3 | 5,664,876 | 101,969 | 11,453,587 | 0 |
| v4 | 5,665,647 | 234,453 | 11,320,332 | 0 |
| v5 | 10,632,634 | 531,519 | 6,056,279 | 0 |
| v6 | 10,632,634 | 531,519 | 6,056,279 | 0 |

**Don't-care bits.** envydis decodes an instruction whose bits outside its table masks are set and
prints them as `[unknown: ...]` after it (`fd 8f 25` is `or $r8 $r15 [unknown: 00 00 20]`, 3 bytes);
the module decodes these the same way, with the same length, and the differential counts them as
decoded (`slotdis -U`). Until issue
[#3](https://github.com/aleph-void/Ghidra-Rare/issues/3) the module pinned such bits to zero and
the differential counted envydis' `[unknown: ...]` decodes as invalid, so both sides agreed on
rejecting them; the old 2-byte corpus (`gen_corpus.py --quick`: every value of the first two bytes
with four tails) also could not reach most of byte 2. On the full corpus the old module rejected
592,014 v5 slots that envydis decodes, missed four indirect crypto commands (`cirnd`, `cichmod`,
`cisigcmp`, `cisigclr`) and accepted the `ie2`/`is2` flags on v0 (they are v4+).

"Exact" maps envydis' syntax (`$r0`, blank separators, `add b32`, `$flags`) to the module's
(`r0`, commas, `add_b32`, `csw`), drops envydis' branch-target label tags and `+0x0` offsets;
"semantic" additionally canonicalises numbers.

**Every-entry test** (`CoverageCheck.java`): all constructors of every language are reached (v0
196, v3 223, v4 228, v5 and v6 327).

### Emulator

`test/emu_tests.py` holds 42 cases for v3+ (run on v5 and v6) and 6 for v0, assembled once with
envyas (`test/emu/cases*.txt`), with expectations worked out from the envytools documentation:
add/adc/sub/sbb with carry, overflow and zero, 8/16-bit operations keeping the high bits, shifts
with the carry out and the size-masked count, `shlc`, `neg`, `not`, `cmp`/`cmpu`/`cmps`, `mulu`/
`muls`, logic flags, `extr`/`extrs`/`ins`, `sext`, `xbit`, `bset`/`bclr`, push/pop, call/ret,
conditional branches, loads/stores of each size, `mpush`/`mpop`, `hswap`, `setp` with a predicate
branch, `div`/`mod`, I/O write/read, and the v0 flag rules (`and`, `shl`, `xbit`, `movf`). Result:
all pass on v5, v6 and v0, and the deliberately wrong expectation of each set is reported.

### Real code

`test/real-binaries.sh` downloads nouveau's falcon firmware images (Linux v6.12, MIT; the
envyas-built images nouveau ships as C headers) by pinned URL and SHA-256 and checks (1) a linear
sweep: every address of envydis' linear disassembly decoded by both tools, and (2) a flow-based
import from the entry at 0 with auto-analysis and decompilation of every function.

| Image | Language | Linear sweep vs envydis | Functions | Bad instr. / errors | Decompiled |
|---|---|---|---|---|---|
| pmu/gt215.fuc3 | v3 | 1,131 agree (1 at the image end) | 1 | 0 / 0 | 1 / 1 |
| gr/hubgf100.fuc3 | v3 | 1,016 (1 at the image end) | 26 | 0 / 0 | 26 / 26 |
| pmu/gf119.fuc4 | v4 | 1,051 | 1 | 0 / 0 | 1 / 1 |
| gr/hubgk208.fuc5 | v5 | 891 (1 at the image end) | 24 | 0 / 0 | 24 / 24 |
| gr/hubgm107.fuc5 | v5 | 891 (1 at the image end) | 24 | 0 / 0 | 24 / 24 |
| gr/gpcgm107.fuc5 | v5 | 719 | 19 | 0 / 0 | 19 / 19 |

The PMU images dispatch through a process table held in DMEM (indirect calls), so flow analysis
from the entry reaches only the start-up code; the linear sweep covers all of them. The image-end
difference is envydis reporting `[incomplete]` for the padding byte at the end of the image.
Upstream's own test program `data/testing/faucon.asm`, assembled with envyas, decodes identically
(38 instructions). The GR bootloader loader was checked on a synthetic header around a nouveau
image (`test/LoaderCheck.java`); no freely licensed NVIDIA bootloader file exists.

## Known gaps

- **Pcodeops for state outside the core**: the crypto coprocessor commands (`c*`, `ci*`, its
  registers are modelled but the operations are not specified anywhere public), transfers
  (`xcld`, `xdld`, `xdst`, `xcwait`, `xdwait`, `xdfence`), TLB operations (`itlb`, `ptlb`,
  `vtlb`), `sleep`, `trap`, `exit`, interrupt-enable side effects. They are DMA engines, the MMU,
  the security engine and the interrupt controller.
- **`mpush`/`mpop` order**: no public documentation; the module pushes r0..rN (rN at the lowest
  address) and pops them back, which is what nouveau's prologues/epilogues need, unverified on
  hardware.
- **Calling convention**: the upstream cspec (r10-r14 arguments) is kept; nouveau's hand-written
  firmware does not follow a single convention, so it is unverified.
- **No ELF opinion or DWARF map**: Falcon code is not distributed as ELF and no compiler emits DWARF
  for it.
- Decompiler: memory reads implied by pcodeops are invisible to the decompiler (upstream todo); the
  I/O space being plain volatile memory now removes most such pcodeops.
- **Undefined opcodes stay invalid.** envydis decodes the opcode values its tables do not define
  (`OOPS` rows) as `???` with a length, so its linear sweep walks over data; the module leaves them
  undecoded, as Ghidra expects: flow analysis stops at a bad instruction instead of running
  through bytes of a guessed length.

## Unverified

- Hardware behaviour: everything follows the envytools documentation; there is no simulator.
- The v6-only opcodes `fa/7` and `fe/5` are unknown to envydis and stay undecoded.
- No freely licensed v0/v4 crypto or v6 code was available; v0 and v6 are covered by the decode
  differential and the emulator only.

## Confirmed reference-tool bugs

None found in envydis.
