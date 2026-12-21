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

Each bug below is an exact patch in `tests/mutations.py`, which writes only to a disposable copy
of the repository and refuses this checkout; `tests/replant.py` applies each in turn there,
builds the targets that must refuse it, and, for a bug in the code that keeps memory safety,
builds the driver there with `proved = False` and runs the tests on it. The results below were
measured on 21 December 2026 in a disposable worktree at `6c8fc1d` (the code of `3acc2ba`), with
`RATTLE_CPUS` set so that each Bazel command took the CPU lock; the raw results, one JSON line
per bug, are in [plants-remeasured.jsonl](plants-remeasured.jsonl), and the copy was removed
afterwards. To rerun:

```sh
git worktree add --detach ../rattle-sha3-plant && cp user.bazelrc ../rattle-sha3-plant/
python3 -I tests/replant.py ../rattle-sha3-plant results.jsonl S1 S2 S3 S4 S5 S6 S7 S8 S9 K1 K2 T1 D1
```

**Every bug fails its build.** The tests are `kats.py` (8,084 requests), `differential.py`
seeds 1 and 2 (4,000 requests each) and `protocol.py`, whose well-formed groups also hash.

| Bug | Where the build stops | Tests on the driver built without proofs |
|---|---|---|
| S1 `extract_byte` reads the next byte of the lane (`8 * ((index + 1) % 8)`) | `//sha3`: `sponge-extract_byte`, goal `returns-clause-byte` (`result ≡ byte_of state index`) left open | kats 2,396 of 8,084 pass; differential 2,067 and 2,059 of 4,000; protocol 2 failures |
| S2 `reset` leaves the lanes as they are (no `wipe`) | `//sha3`: `sponge-impl-KeccakState-reset-returns-clause-absorbed` (reset's `Absorbed self.new []`; `Methods.antt:58`) | **kats all pass** (they never reuse a state); differential 2,825 and 2,811; protocol 2 failures |
| S3 the padding's final bit at bit 62 of the last lane, not 63 | `//sha3`: `sponge-impl-KeccakState-apply_padding-returns-clause-pads` (`absorb-pad`; `Methods.antt:312`) | kats 0 pass; differential 1 and 0; protocol 122 failures |
| S4 SHA-3's padding byte set to SHAKE's `0x1f` | `//sha3`: the four SHA-3 constructors, goal `returns-clause-variant` (padding byte 6), so the SHA-3 one-shots too | kats 6,364; differential 1,322 and 1,341; protocol 120 failures |
| S5 `append_bytes` shifts each byte one byte up (`8 * ((state_index + i + 1) % 8)`) | `//sha3`: `sponge-impl-KeccakState-append_bytes-loop-i-preserved` (its loop invariant; `Methods.antt:76`) | kats 3,216; differential 403 and 406; protocol 121 failures |
| S6 `load_lane` swaps its first two bytes | `//sha3`: `sponge-load_lane-returns` (its contract; `Methods.antt:49`) | kats 562; differential 377 and 360; protocol 1 failure |
| S7 `extract` goes on from a used-up block without permuting it (its first check resets the index but no longer permutes) | `//sha3`: `extract`'s loop invariants, first `sponge-impl-KeccakState-extract-loop-rem_result_len-init` (`Methods.antt:403`), and three more | kats 8,079 (5 fail); differential 3,978 and 3,980; **protocol passes** |
| S8 `extract_lanes` skips a lane after it permutes (state index 8 and lane index 1, not 0) | `//sha3`: `sponge-impl-KeccakState-extract_lanes-loop-i-preserved` (`omega` finds a state that breaks it, with the state index 8; `Methods.antt:330`) | kats 7,075; differential 3,174 and 3,188; protocol 1 failure |
| S9 `append`'s first loop no longer counts down the bytes left, so it can read past the data (memory safety) | `//sha3`: `sponge-impl-KeccakState-append`, goal `loop-rem_data_len-smaller` (the loop's measure), and the answer of its invariant | not run: a driver without proofs would have undefined behaviour |
| K1 ρ's offset for lane (2, 0) made 63, not 62, in the code and its code twin alike | `//keccak`: `rho-bits-explicit` (`Steps.antt:58`): the code twin's ρ is no longer FIPS 202's | kats 0; differential 1 and 0; protocol 122 failures |
| K2 ι's last round constant made `0x8000000080008009`, in the code and its code twin alike | `//keccak`: `iota-constant` (`Steps.antt:108`): the constant is no longer Algorithm 6's | kats 0; differential 1 and 0; protocol 122 failures |
| T1 the twin's pad10*1 one zero short (`(m + 1) % x` for `(m + 2) % x`), the code unchanged | `//fips202/kats:fips202_kats`: all 23 KATs refused; `//sha3`: `padLen` (`sha3/specs/Lemmas/Output.antt:448`), on which `sponge-padded` rests | not run: the code is unchanged |
| D1 the driver without its check that hex has an even length | `//cli:sha3cli`: `text-unhex`, goal `loop-i-init` (the invariant that keeps `text[i + 1]` in bounds) | not run: memory safety |

S1 to S8 are the functional bugs of the earlier campaign, by hand, now exact patches. That
campaign checked the first two against the safety proof alone, as published at `15f6bf6`, where
both built: the tests caught the first, and only the state-reuse requests of
`tests/differential.py` caught the second, as they still do (S2 passes every KAT). The other six
were measured here against the current revision only. Some of them, such as the lane skipped
after a permutation, may break the safety proof's own invariants (`lane_index * 8 ≡
state_index`) as well: they show what the current proofs refuse, not what the functional proof
adds over the safety proof. No bug here is caught by the tests and not the build; S2 and S7 are
the ones the tests see least.

## What is not proved

- That `wipe` or `Drop` clears memory in a way that survives optimization. Rattle makes no such
  claim, and nothing tests it.
- `init` and `zero_append_block` (both crate-private and unused by the public hashing path) have
  no functional contract.
- The test driver promises nothing about what it prints. The tests check that it prints what
  the proved functions give.
- Timing. Rattle makes no claims about it.
