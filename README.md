# rattle-sha3

SHA-3 and SHAKE (FIPS 202) in [Rattle](https://github.com/anthropics/rattle), ported from
Microsoft SymCrypt's Lean-verified Rust (the `feature/verifiedcrypto` branch) and re-proved in
AnTT, Rattle's proof assistant. It was built as a pilot, to measure how fast verified Rust
cryptography can be ported to Rattle.

## What is proved, and what is only tested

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

| Claim | Status | Where |
|---|---|---|
| `keccak::keccak_permute` computes FIPS 202's KECCAK-f[1600] on the 1600 bits of the state: `to_bits p_state.new ≡ fips.KECCAK_f (to_bits p_state.old)` | **Proved** | `keccak/src/lib.rt`, `keccak/proofs/` |
| Each step of Keccak-f (θ, ρ, π, χ, ι, a round) computes its lane-level code twin, and so FIPS 202's step on the bits | **Proved** | `keccak/specs/Keccak.antt`, `keccak/proofs/Steps.antt` |
| SymCrypt's 24 ι round constants equal the round constants that FIPS 202 builds in Algorithm 6 from Algorithm 5's bits rc(t), as 64-bit numbers. The ρ step, with SymCrypt's table of offsets, equals FIPS 202's ρ (Algorithm 2), which fixes the 24 offsets that it uses. Entry 0, for lane (0, 0), is never used, since that lane is not rotated | **Proved**, by computation in the step lemmas | `keccak/proofs/Steps.antt` |
| All of `keccak` and `sha3` is `#[total]`: no panic, every index in bounds, no overflow, every loop terminates. `KeccakState` keeps its invariants (the rate is a whole number of lanes below 200 bytes, the index stays within the rate, and the padding byte is SHA-3's or SHAKE's) | **Proved** | `sha3/src/sponge.rt`, `sha3/proofs/` |
| The one-shot functions compute the twin's byte-level functions, for every input: `sha3_224(data, output)` ensures `output.new ≡ fips.sha3_224 data.now`, and likewise `sha3_256`, `sha3_384` and `sha3_512`; `shake128(data, output)` ensures `output.new ≡ fips.shake128 data.now (length output.old)`, and likewise `shake256` | **Proved** | `sha3/src/lib.rt`, `sha3/proofs/OneShot.antt` |
| The streaming sponge. `KeccakState::sha3_256()` (and the other five constructors) ensures `specs.Absorbed result []`, with its rate and padding byte (`136` and `6`; SHAKE's is `31`). `reset` ensures `specs.Absorbed self.new []`. `append(data)` ensures `specs.Absorbed self.old m → specs.Absorbed self.new (m ++ data.now)` for every `m`, and, after squeezing without a wipe, `specs.Squeezed self.old m j → specs.Absorbed self.new data.now`. `extract(output, wipe)` ensures `specs.Holds self.old m j → output.new ≡ drop j (specs.output self.old.input_block_size self.old.padding_value m (j + length output.old))`, and `specs.Squeezed self.new m (j + length output.old)` unless `wipe`, and `specs.Absorbed self.new []` if `wipe`. All of them keep the rate and the padding byte | **Proved** | `sha3/src/sponge.rt`, `sha3/specs/`, `sha3/proofs/` |
| `specs.output R p m n`, defined as `bitsToBytes (KECCAK (1600 − 8R) (bytesToBits m ++ domain p) (8n))`, for every rate R and padding byte p that `KeccakState`'s invariants allow (0 < R < 200, R a multiple of 8, p = 6 or 31; `output-length` needs only the rate conditions, `output-at` also j < n), has `n` bytes, and its byte `j` is byte `j mod R` of the absorbed, padded message's state after `j / R` more permutations (`output-length`, `output-at`), so longer outputs extend shorter ones (`output-prefix`). At the six variants' rates and padding bytes it is the twin's `sha3_224` … `shake256` (`output-sha3_256 : output 136 6 m 32 ≡ sha3_256 m`, `output-shake256 : output 136 31 m n ≡ shake256 m n`, …) | **Proved** | `sha3/specs/Lemmas/Output.antt` |
| The twin (FIPS 202 in AnTT, transliterated from SymCrypt's Lean spec) gives NIST's answers on 23 CAVP vectors: all six functions, the empty message, messages one byte below or at the rate (docs/SPEC-REVIEW.md lists which), past two blocks, up to 547 bytes, and SHAKE256 output past one block | **Proved**, by `refl`: AnTT's kernel runs the twin | `fips202/kats/` |
| The twin says what FIPS 202 says | **Reviewed** line by line | [docs/SPEC-REVIEW.md](docs/SPEC-REVIEW.md) |
| The test driver's MIR meets the contract of every call it makes into `sha3` and `keccak`, and every run of its executable, which refines that MIR, has no undefined behavior, for any input | **Proved**: the driver's verdict | `cli/` |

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
- Planted bugs, by hand during development (the patches are not in this repository). Four
  bugs in Keccak-f, in the code and its code twin alike, each failed the build. Four bugs in
  the sponge that broke safety failed the build, and four that changed the output failed the
  tests. Before the sponge had functional contracts,
  a wrong byte offset in `extract_byte` and a `reset` that leaves the state uncleared, both
  memory-safe, still built, and only the tests caught them. With the contracts, the build
  refuses both, and six more memory-safe bugs that change the output: the padding's last bit
  at bit 62 of its lane instead of 63; SHA-3's padding byte set to SHAKE's `0x1f`; a byte
  shifted into the next byte's place in `append_bytes`; two bytes swapped in `load_lane`;
  `extract` going on from a used-up block without permuting it; and `extract_lanes` skipping a
  lane after it permutes. [docs/PROOFS.md](docs/PROOFS.md) lists them.
- A planted bug in the driver: without its check that hex has an even length, its verdict
  build fails, since `unhex` could then read past the end.

Nothing tests that `wipe` or `Drop` clears memory. Rattle makes no claim that a wipe survives
optimization.

## Layout

| Path | Contents |
|---|---|
| `fips202/specs/Fips202.antt` | The twin: FIPS 202 in AnTT, the specification that the functional contracts cite |
| `fips202/kats/` | NIST vectors as theorems about the twin (generated by `tools/antt_kats.py`), checked with `antt` alone |
| `keccak/` | Keccak-f[1600] (from SymCrypt's `sha3_impl.rs`), its lane-level code twin in `specs/`, and the proofs |
| `sha3/` | The sponge (`KeccakState`) and the SHA-3 and SHAKE functions (from `sha3_impl.rs`, `sha3_variants.rs` and `shake_variants.rs`), the sponge on bytes that their contracts cite (`specs/`), and its proof against the twin (`specs/Lemmas/`) |
| `cli/` | The test driver: a proved program, whose verdict covers the executable that the tests run |
| `tests/` | The NIST and differential tests |
| `testdata/nist/` | NIST's CAVP vector archives, with their hashes |
| `tools/` | The NIST vector reader and the generators of `fips202/kats/` and `keccak/proofs/Steps.antt` |
| `docs/` | The review of the twin against FIPS 202, the changes from SymCrypt's Rust, and how the sponge's proof goes ([docs/PROOFS.md](docs/PROOFS.md)) |

## Building and testing

Rattle publishes no binaries, so build its compiler from source. Clone
[anthropics/rattle](https://github.com/anthropics/rattle) next to this repository, as
`../rattle`, check out commit `3237c1496`, and follow its
[README](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)
(an x86-64 Linux host with AVX2, rustup, GCC and GNU tools). In `../rattle/rattle`:

```sh
(cd ../antt && rustup target add x86_64-unknown-linux-musl)
./bootstrap.sh
```

It takes hours: 2 h 12 min on 8 cores for us. Its build is reproducible, so
`../rattle/rattle/build/rattle` should have SHA-256
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. A community build of the
same commit ([mikamika06/rattleup](https://github.com/mikamika06/rattleup), release
`rattle-3237c1496`) has the same hash.

Then, with [Bazelisk](https://github.com/bazelbuild/bazelisk) as `bazel`:

```sh
bazel build //fips202 //keccak //sha3 //cli:sha3cli   # exit 0: the proofs check, and the driver has its verdict
python3 -I tests/kats.py bazel-bin/cli/sha3cli
python3 -I tests/differential.py bazel-bin/cli/sha3cli 4000 1
(cd fips202/kats && ../../../rattle/rattle/build/cargo/release/antt check --no-cache src)   # the twin's KATs
```

The first build also checks the proofs of Rattle's standard library: under 3 minutes on 8
cores. The driver's verdict takes about 2 more. `bazel build //...` from a fresh clone took
161 s on 8 cores for us, and gives a driver with SHA-256
`440282d13fed8289b69bbaf4ceac0da761d3da7e7ad981e81cfc17cf60fe599d`. Settings for one machine, such as `--jobs`, go in an untracked `user.bazelrc`.

To regenerate the generated files, run `python3 -I tools/antt_kats.py` and
`python3 -I tools/gen_steps.py`. A check reads them like any other file.

## What to trust

To believe the proved claims, read:

- the contracts in `keccak/src/lib.rt`, and the public contracts in `sha3/src/lib.rt` and
  `sha3/src/sponge.rt`;
- the twin, `fips202/specs/Fips202.antt`, against FIPS 202 ([docs/SPEC-REVIEW.md](docs/SPEC-REVIEW.md)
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

Nothing else in `specs/` or `proofs/` needs reading, since AnTT checks it. Both AnTT projects
here (`fips202/` and `fips202/kats/`) enable AnTT's built-in `nat` extension, which computes
on natural numbers natively. That is part of what you trust, especially for the KATs, which
run the twin. Beyond that, the claims rest on Rattle's
[trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
which includes its front end, AnTT, and a model of x86 and Linux. Rattle makes no claims about
timing, so nothing here says that the code runs in constant time.

## Licences

This repository is under the MIT License ([LICENSE](LICENSE)), except for material from other
projects, which keeps its own licence. [NOTICE](NOTICE) lists the sources.

- Files ported from SymCrypt keep SymCrypt's MIT licence, and say so in their headers:
  `keccak/src/lib.rt`, `sha3/src/sponge.rt` and `sha3/src/lib.rt`, and in substance
  `fips202/specs/Fips202.antt`, which transliterates SymCrypt's Lean specification. The licence
  text is in [third_party/symcrypt/LICENSE.txt](third_party/symcrypt/LICENSE.txt).
- `MODULE.bazel` and `.bazelrc` copy some of Rattle's settings, and those keep Rattle's
  Apache-2.0 licence ([third_party/rattle/LICENSE.txt](third_party/rattle/LICENSE.txt)), as
  their headers say.
- The NIST vectors are works of the US government.
