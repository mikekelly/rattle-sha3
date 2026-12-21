# Claims: what is proved, and what is only tested

This is the full statement of what [rattle-sha3](../README.md) claims: what the claims cover,
the claims table, the tests and planted bugs, and what a reader has to trust. How the sponge's
proof goes, and what is not proved, is in [PROOFS.md](PROOFS.md).

## What the claims cover

Each library below passes Rattle's proof check and declares no axioms. In Rattle, a library's
contracts are proved of its MIR, and some checks run only on a whole program, so they count
once a proved program uses them (the threat model's
["Unlinked libraries"](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md#known-holes)).
The test driver, `cli/sha3cli`, is such a program. It calls every public function of `sha3`,
and gets a verdict. Its MIR is proved with the libraries' contracts holding at every call it
makes, and its executable refines its MIR (Rattle's
[backend theorem](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/refinement/README.md): every fair run of the
executable corresponds to a fair run of its MIR, unless the process is killed). Rattle's
[guarantee](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md#what-a-verified-build-guarantees)
is that every run of the executable has no undefined behavior, for any input (it may still
abort if it runs out of a resource such as stack). That executable is the one that the tests
run. The driver itself promises nothing about what it prints, since printing is outside its
contracts; the tests check that it prints what the proved functions give.

The claims count the same way for any other proved Rattle program that calls these
libraries. Rust or C code that calls them links a build for which Rattle checks no proof.

## The claims

| Claim | Status | Where |
|---|---|---|
| `keccak::keccak_permute` computes FIPS 202's KECCAK-f[1600] on the 1600 bits of the state: `to_bits p_state.new ≡ fips.KECCAK_f (to_bits p_state.old)` | **Proved** | `keccak/src/lib.rt`, `keccak/proofs/` |
| Each step of Keccak-f (θ, ρ, π, χ, ι, a round) computes its lane-level code twin, and so FIPS 202's step on the bits | **Proved** | `keccak/specs/Keccak.antt`, `keccak/proofs/Steps.antt` |
| SymCrypt's 24 ι round constants equal the round constants that FIPS 202 builds in Algorithm 6 from Algorithm 5's bits rc(t), as 64-bit numbers. The ρ step, with SymCrypt's table of offsets, equals FIPS 202's ρ (Algorithm 2), which fixes the 24 offsets that it uses. Entry 0, for lane (0, 0), is never used, since that lane is not rotated | **Proved**, by computation in the step lemmas | `keccak/proofs/Steps.antt` |
| All of `keccak` and `sha3` is `#[total]`: no panic, every index in bounds, no overflow, every loop terminates. `KeccakState` keeps its invariants (the rate is a whole number of lanes below 200 bytes, the index stays within the rate, and the padding byte is SHA-3's or SHAKE's) | **Proved** | `sha3/src/sponge.rt`, `sha3/proofs/` |
| The one-shot functions compute the twin's byte-level functions, for every input: `sha3_224(data, output)` ensures `output.new ≡ fips.sha3_224 data.now`, and likewise `sha3_256`, `sha3_384` and `sha3_512`; `shake128(data, output)` ensures `output.new ≡ fips.shake128 data.now (length output.old)`, and likewise `shake256` | **Proved** | `sha3/src/lib.rt`, `sha3/proofs/OneShot.antt` |
| The streaming sponge. `KeccakState::sha3_256()` (and the other five constructors) ensures `specs.Absorbed result []`, with its rate and padding byte (`136` and `6`; SHAKE's is `31`). `reset` ensures `specs.Absorbed self.new []`. `append(data)` ensures `specs.Absorbed self.old m → specs.Absorbed self.new (m ++ data.now)` for every `m`, and, after squeezing without a wipe, `specs.Squeezed self.old m j → specs.Absorbed self.new data.now`. `extract(output, wipe)` ensures `specs.Holds self.old m j → output.new ≡ drop j (specs.output self.old.input_block_size self.old.padding_value m (j + length output.old))`, and `specs.Squeezed self.new m (j + length output.old)` unless `wipe`, and `specs.Absorbed self.new []` if `wipe`. All of them keep the rate and the padding byte | **Proved** | `sha3/src/sponge.rt`, `sha3/specs/`, `sha3/proofs/` |
| `specs.output R p m n`, defined as `bitsToBytes (KECCAK (1600 − 8R) (bytesToBits m ++ domain p) (8n))`, for every rate R and padding byte p that `KeccakState`'s invariants allow (0 < R < 200, R a multiple of 8, p = 6 or 31; `output-length` needs only the rate conditions, `output-at` also j < n), has `n` bytes, and its byte `j` is byte `j mod R` of the absorbed, padded message's state after `j / R` more permutations (`output-length`, `output-at`), so longer outputs extend shorter ones (`output-prefix`). At the six variants' rates and padding bytes it is the twin's `sha3_224` … `shake256` (`output-sha3_256 : output 136 6 m 32 ≡ sha3_256 m`, `output-shake256 : output 136 31 m n ≡ shake256 m n`, …) | **Proved** | `sha3/specs/Lemmas/Output.antt` |
| The twin (FIPS 202 in AnTT, transliterated from SymCrypt's Lean spec) gives NIST's answers on 23 CAVP vectors: all six functions, the empty message, messages one byte below or at the rate (docs/SPEC-REVIEW.md lists which), past two blocks, up to 547 bytes, and SHAKE256 output past one block | **Proved**, by `refl`: AnTT's kernel runs the twin, in the crate `//fips202/kats:fips202_kats`, which `bazel build //...` checks | `fips202/kats/specs/Cavp.antt` |
| The twin says what FIPS 202 says | **Reviewed** line by line | [docs/SPEC-REVIEW.md](SPEC-REVIEW.md) |
| The test driver's MIR meets the contract of every call it makes into `sha3` and `keccak`, and every run of its executable, which refines that MIR, has no undefined behavior, for any input | **Proved**: the driver's verdict | `cli/` |

## Tests and planted bugs

The tests are:

- `tests/kats.py`: all 4,042 NIST CAVP byte-oriented vectors for the six functions (ShortMsg,
  LongMsg and, for SHAKE, VariableOut). Each goes through the one-shot function, and again
  through a new `KeccakState`, with the message split into 1 to 5 random pieces (some empty)
  for separate `append` calls and the SHAKE output split into separate `extract` calls. That
  makes 8,084 requests, and all pass.
- `tests/differential.py`: random messages against Python's `hashlib` (OpenSSL), with random
  pieces, and SHAKE squeezes that start mid-lane, end on lane and block boundaries, cross
  blocks or are empty. Each request is hashed by the one-shot function, by a new
  `KeccakState`, or by a state that was used before and then wiped by `extract`, left
  squeezing (so `append` starts a new hash), or `reset`. 4,000 requests per seed, and all
  agree.
- `tests/protocol.py`: the driver's protocol (the header of `cli/src/main.rt`). 112 malformed
  requests, among them a field missing or extra, an unknown mode or function, hex of odd
  length or with a digit that is not hex, `-` inside CHUNKS, two spaces, a leading or trailing
  space, a carriage return, `once` with several chunks, `once` SHAKE without exactly one output
  size, a SHA-3 request with OUTPUT, and output sizes that are empty, signed, not decimal or
  10^9 and over, each stop the driver with exit status 2 after it has answered the request
  before; 5 lines that are not valid UTF-8 each stop it with exit status 1, likewise; 6 groups
  of well-formed edge cases (empty lines, upper- and mixed-case hex, `-` and an empty CHUNKS in
  every mode, SHAKE sizes with leading zeros or of 0, a SHAKE stream with no sizes, a
  100,000-byte SHAKE256 output, a missing final newline, empty input) are answered as Python's
  `hashlib` says. 0 failures.
- Planted bugs, as exact patches in `tests/mutations.py`, applied only to a disposable copy and
  re-measured there by `tests/replant.py` (21 December 2026, at the code of `3acc2ba`). Every
  one fails its build: the eight memory-safe bugs in the sponge that change the output (S1 to
  S8: a wrong byte offset in `extract_byte`, a `reset` that leaves the state uncleared, the
  padding's last bit at bit 62 of its lane instead of 63, SHA-3's padding byte set to SHAKE's
  `0x1f`, a byte shifted into the next byte's place in `append_bytes`, two bytes swapped in
  `load_lane`, `extract` going on from a used-up block without permuting it, `extract_lanes`
  skipping a lane after it permutes), one that breaks memory safety (S9), two in Keccak-f
  planted in the code and its code twin alike, so that only the proof against FIPS 202 sees
  them (a ρ offset, an ι constant), one in the twin's padding (refused by all 23 KATs of
  `//fips202/kats:fips202_kats` and by the sponge's proof), and the driver without its check
  that hex has an even length (its verdict fails, since `unhex` could then read past the end).
  Built without proofs, every code bug that keeps memory safety also fails some test; the
  `reset` bug fails only the differential tests' state-reuse requests, and the unpermuted block
  fails 5 KAT requests and 22 and 20 differential ones. [docs/PROOFS.md](PROOFS.md) has the
  table, with the declaration that refuses each.

Nothing tests that `wipe` or `Drop` clears memory. Rattle makes no claim that a wipe survives
optimization.

## What to trust

To believe the proved claims, read:

- the contracts in `keccak/src/lib.rt`, and the public contracts in `sha3/src/lib.rt` and
  `sha3/src/sponge.rt`;
- the twin, `fips202/specs/Fips202.antt`, against FIPS 202 ([docs/SPEC-REVIEW.md](SPEC-REVIEW.md)
  is our reading of it);
- in `keccak/specs/Keccak.antt`, the representation: `lane` near the top, and `lane_bits`,
  `to_bits` and `to_state` at the end. They say which of FIPS 202's 1600 bits each bit of each
  lane is;
- for the streaming claims, `output` and `domain` in `sha3/specs/Sponge.antt` (one line each),
  and the statements of `output-prefix` and the six `output-*` lemmas in
  `sha3/specs/Lemmas/Output.antt`. `Absorbed`, `Squeezed` and `Holds` (`sha3/specs/State.antt`)
  need no trust for a program that starts from a constructor or `reset`: they are what the
  methods hand on to each other, and the program's claim is about `output`;
- for the safety claims, the contracts and ghost fields in `sha3/src/sponge.rt`. The public API
  (`append`, `extract`, `reset`, the constructors and the one-shot functions) has no
  preconditions. The `requires` clauses are on crate-private steps, and are proved at every
  call.

Nothing else in `specs/` or `proofs/` needs reading, since AnTT checks it. Rattle's AnTT, which
checks every crate here, the known answers of `fips202/kats/` included, runs with AnTT's
built-in `nat` extension, which computes on natural numbers natively, and so does the twin's
standalone AnTT project (`fips202/antt-project.json`). That is part of what you trust,
especially for the KATs, which run the twin. Beyond that, the claims rest on Rattle's
[trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
which includes its front end, AnTT, and a model of x86 and Linux. Rattle makes no claims about
timing, so nothing here says that the code runs in constant time.
