# How the sponge is proved

`keccak_permute` was proved to be FIPS 202's KECCAK-f on the 1600 bits of the state. This
page is about the rest: the sponge (`KeccakState` and its methods) and the one-shot functions
of `sha3`, proved against the twin's `SPONGE` (`fips202/specs/Fips202.antt`).

## The claims

The one-shot functions cite the twin directly:

```rattle
pub fn sha3_256(data: &[u8], output: &mut [u8; 32])
    ensures { output.new ≡ fips.sha3_256 data.now }

pub fn shake256(data: &[u8], output: &mut [u8])
    ensures { output.new ≡ fips.shake256 data.now (length output.old) }
```

and likewise `sha3_224`, `sha3_384`, `sha3_512` and `shake128`.

The streaming state is described by three predicates of `sha3/specs/State.antt`:

- `specs.Absorbed st m`: `st` has absorbed the message `m` and not yet padded it;
- `specs.Squeezed st m j`: `st` has padded `m` and given the first `j` bytes of its output;
- `specs.Holds st m j`: either, with `j = 0` while absorbing.

The output itself is `specs.output R p m n` (`sha3/specs/Sponge.antt`), the first `n` bytes of
FIPS 202's KECCAK[c] with c = 1600 − 8R on the bits of `m` and the domain bits of the padding
byte `p` (01 for SHA-3's `0x06`, 1111 for SHAKE's `0x1f`):

```antt
output R p m n = bitsToBytes (KECCAK (b - 8 * R) (bytesToBits m ++ domain p) (8 * n))
```

The contracts, from `sha3/src/lib.rt` and `sha3/src/sponge.rt`:

| Function | Ensures |
|---|---|
| `KeccakState::sha3_224()` … `shake256()` | `specs.Absorbed result []`, and its rate and padding byte: 144, 136, 104, 72 with 6 for SHA-3; 168, 136 with 31 for SHAKE |
| `reset(&mut self)` | `specs.Absorbed self.new []` (and the index is 0, the mode absorbing) |
| `append(&mut self, data)` | for every `m`, `specs.Absorbed self.old m → specs.Absorbed self.new (m ++ data.now)`; for every `m`, `j`, `specs.Squeezed self.old m j → specs.Absorbed self.new data.now` |
| `extract(&mut self, output, wipe)` | for every `m`, `j`, `specs.Holds self.old m j → output.new ≡ drop j (specs.output self.old.input_block_size self.old.padding_value m (j + length output.old))`; `specs.Holds self.old m j → wipe ≡ false → specs.Squeezed self.new m (j + length output.old)`; `wipe ≡ true → specs.Absorbed self.new []` |

Each method also ensures that the rate and the padding byte are kept. So `append` after
`extract` without a wipe starts a new message, as SymCrypt's comment says, and `extract`
called again goes on with the same output stream. On a SHA-3 state, `extract` of the digest's
size, starting at output position zero (a new, reset or wiped state, or one only appended to
since), gives the digest; longer, it gives more of KECCAK[c], which is not SHA-3.

`sha3/specs/Lemmas/Output.antt` proves, from the twin alone:

```antt
output-at : … → j < n → get_or (output R p m n) j 0 ≡ out_byte R (absorbed R p m) j
output-prefix : … → take a (output R p m (a + c)) ≡ output R p m a
output-sha3_256 : (m : List ℕ) → output 136 6 m 32 ≡ sha3_256 m
output-shake256 : (m : List ℕ) (n : ℕ) → output 136 31 m n ≡ shake256 m n
```

and the same for the other four functions. `output-prefix` is what joins several `extract`
calls into one stream. Since one crate cannot import another's `proofs/`, these lemmas are in
`specs/`, where a program that uses `sha3` can cite them.

### Using the stream from another proved program

A program that hashes several slices without joining them, as Ed448 hashes
`dom4 ‖ R ‖ A ‖ M`, goes:

1. `let mut st = KeccakState::shake256();` gives `Absorbed st []`, rate 136 and padding 31.
2. Each `st.append(x)` turns `Absorbed st m` into `Absorbed st (m ++ x)`, so after slices `a`,
   `b` and `c` it has `Absorbed st ((([] ++ a) ++ b) ++ c)`, and the rate and padding byte are
   still 136 and 31.
3. `st.extract(&mut out, true)` with `Holds st m 0` (the left case) gives
   `out ≡ drop 0 (output 136 31 m (0 + 114))`, which is `shake256 m 114` by
   `Rattle.sha3.specs.Lemmas.Output.output-shake256`. The program needs `//fips202` among its
   dependencies to name `shake256`.

## How it is proved

The proof has three layers.

**The byte sponge is the twin's sponge** (`sha3/specs/Lemmas/Output.antt`). The twin works on
bit strings: `SPONGE` pads `N = bytesToBits m ++ domain p` with `pad10*1`, absorbs `r`-bit
blocks with `SPONGE_absorb`, and squeezes with `SPONGE_squeeze`, which has fuel. The proof
shows:

- padding at the byte level is `pad10*1` with the domain bits: `bytesToBits (padded R p m)`,
  with `padded R p m = m ++ padding R p (length m % R)`, is the twin's padded string
  (`sponge-padded`). The padding byte carries the domain bits and the first 1, and the last
  byte's bit 7 is the final 1, on the same byte when one byte of the block is left;
- absorbing the bits of whole byte blocks is `absorb`, a block at a time
  (`SPONGE_absorb-bytes`), since `take (8a)` and `drop (8a)` of `bytesToBits B` are the bits of
  `take a B` and `drop a B`;
- with enough fuel, bit `i` of `SPONGE_squeeze` is bit `i mod r` of the state after `i / r` more
  permutations (`squeeze-stream`), so byte `j` of the output is byte `j mod R` of the state after
  `j / R` of them (`out_byte`), and `output R p m n` has `n` bytes (`output-length`). Longer
  outputs extend shorter ones because no byte's value depends on `n`.

**What a state holds** (`sha3/specs/State.antt`). The lanes stand for 1600 bits through
keccak's `to_bits`. `Absorbing R s k m` says that the whole blocks of `m` before its last `k`
bytes are absorbed, and those `k` bytes are XORed into the first `8k` bits:

```antt
to_bits s ≡ xin (absorb R zeros (take (length m - k) m) ((length m - k) / R)) (drop (length m - k) m)
```

with `k ≤ R`, so that a full block may wait for its permutation. `Squeezing R s k j S` says that
`j` bytes of output from `S` are given, `k` of them from the current block:
`to_bits s ≡ iterate ((j - k) / R) S`, with `j - k` a whole number of blocks.

**Each step of the code** (`sha3/proofs/Lanes.antt`, then `Methods.antt` and `OneShot.antt`
for the goals):

- XORing a byte `v` into byte `k` of the lanes, as `append_byte` and `append_bytes` do
  (`state[k / 8] ^= v << 8 (k % 8)`), absorbs `v` (`absorb-byte`); XORing the little-endian
  lane of eight bytes, as `append_lanes` does, absorbs the eight (`absorb-lane`). Both are one
  lemma about bits (`absorb-xor`): the bits of the new lanes are those of the old with the
  bytes XORed in at byte `k`;
- `apply_padding`'s two XORs (the padding byte at byte `k`, `1 << 63` into the block's last
  lane) absorb `padding R p k` (`absorb-pad`);
- a full block, permuted, is absorbed (`absorb-flush`), by `keccak_permute`'s contract and
  `absorb-snoc`, which adds one block at the end of `absorb`;
- after padding, the state is where squeezing starts (`squeeze-start`); reading byte `k + z`
  of the lanes, as `extract_byte` and `store_lane` do, gives output byte `j + z`
  (`squeeze-read`, by `byte_of-to_bits`); and a used-up block, permuted, goes on with the next
  (`squeeze-flush`).

The loops carry these relations for every message at once: an invariant such as
`(m : List ℕ) → Absorbing R args.state args.index m → Absorbing R state index (m ++ take i data)`
needs no ghost variable for the message. `append` carries two, one for a state that was
absorbing (whose message goes on) and one for a state that was squeezing (which `reset`
empties first). `extract` carries `Holds` of the state on entry to `Squeezing` now, and the
bytes written so far.

## Planted bugs

Each of these is memory-safe and changes the output. With the functional contracts,
`bazel build //sha3` refuses every one (checked by hand, then reverted):

| Bug | Where the build stops |
|---|---|
| `extract_byte` reads the next byte of the lane (`8 * ((index + 1) % 8)`) | `extract_byte`'s contract (`result ≡ byte_of state index`) |
| `reset` leaves the lanes as they are (no `wipe`) | `reset`'s `Absorbed self.new []` |
| The padding's final bit at bit 62 of the last lane, not 63 | `apply_padding`'s proof (`absorb-pad`) |
| SHA-3's padding byte set to SHAKE's `0x1f` | The SHA-3 constructors' padding byte, so the SHA-3 one-shots too |
| `append_bytes` shifts each byte one byte up (`8 * ((state_index + i + 1) % 8)`) | `append_bytes`'s loop invariant |
| `load_lane` swaps its first two bytes | `load_lane`'s contract |
| `extract` goes on from a used-up block without permuting it | `extract`'s first loop invariant |
| `extract_lanes` skips a lane after it permutes (index 8 instead of 0) | `extract_lanes`'s loop invariant |

The first two were checked against the safety proof alone, as published at 15f6bf6, and built
there: the tests caught the first, and only the state-reuse requests of `tests/differential.py`
caught the second. The others were not checked against that revision, and some of them, such as
the lane skipped after a permutation, may break the safety proof's own invariants
(`lane_index * 8 ≡ state_index`) as well; they show what the functional proof refuses, not
what it adds over the safety proof.

## What is not proved

- That `wipe` or `Drop` clears memory in a way that survives optimization. Rattle makes no such
  claim, and nothing tests it.
- `init` and `zero_append_block` (both crate-private and unused by the public hashing path) have
  no functional contract.
- The test driver promises nothing about what it prints. The tests check that it prints what
  the proved functions give.
- Timing. Rattle makes no claims about it.
