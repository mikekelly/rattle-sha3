# rattle-sha3

SHA-3 and SHAKE (FIPS 202) in [Rattle](https://github.com/anthropics/rattle), a Rust dialect
whose programs carry machine-checked proofs, checked by its proof assistant AnTT. The code is
ported from Microsoft SymCrypt's Lean-verified Rust (the `feature/verifiedcrypto` branch) and
re-proved in AnTT: Keccak-f[1600] and the sponge are proved against a FIPS 202 twin, a
transliteration of the standard into AnTT. It was built as a pilot, to measure how fast verified
Rust cryptography can be ported to Rattle.

**Status.** Research code, not audited. Rattle makes no claims about timing, so nothing here
says that the code runs in constant time, and nothing tests that `wipe` or `Drop` clears memory.
Read [the claims](docs/CLAIMS.md) before relying on it.

## At a glance

- **Proved**: `keccak::keccak_permute` computes FIPS 202's KECCAK-f[1600] on the 1600 bits of
  the state, and each step (θ, ρ, π, χ, ι, a round) computes FIPS 202's step on the bits.
- **Proved**: the one-shot functions `sha3_224`, `sha3_256`, `sha3_384`, `sha3_512`, `shake128`
  and `shake256` compute the twin's byte-level functions, for every input.
- **Proved**: the streaming sponge (`KeccakState`: the six constructors, `append`, `extract`,
  `reset`) carries contracts under which `extract` writes the next bytes of `specs.output` for
  the message appended so far, and `specs.output` is the twin's `sha3_224` … `shake256` at the
  six variants' rates and padding bytes.
- **Proved**: all of `keccak` and `sha3` is `#[total]`: no panic, every index in bounds, no
  overflow, every loop terminates. The libraries declare no axioms.
- **Proved**, by `refl`: the twin gives NIST's answers on 23 CAVP vectors. **Reviewed** line by
  line: the twin says what FIPS 202 says ([docs/SPEC-REVIEW.md](docs/SPEC-REVIEW.md)).
- **Proved**: the test driver `cli/sha3cli`, a whole program that calls every public function
  of `sha3`, has its verdict, so every run of its executable has no undefined behavior, for any
  input. A library's claims count once a proved program uses it; Rust or C code that calls
  these libraries links a build for which Rattle checks no proof.
- **Tested**: all 4,042 NIST CAVP byte-oriented vectors, one-shot and streamed (8,084 requests,
  all pass), random messages against Python's `hashlib` (OpenSSL), 4,000 requests per seed,
  all agree, and the driver's line protocol (112 malformed requests, 0 failures). Thirteen
  planted bugs are exact patches that `tests/replant.py` reapplies in a disposable copy; the
  build refuses every one ([the record](docs/CLAIMS.md#tests-and-planted-bugs)).

These are summaries. [docs/CLAIMS.md](docs/CLAIMS.md) has the exact statements, with their
conditions, and says what a reader has to trust.

## Quick start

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
bazel build //...      # exit 0: the proofs and the twin's KATs check, and the driver has its verdict
python3 -I tests/kats.py bazel-bin/cli/sha3cli
python3 -I tests/differential.py bazel-bin/cli/sha3cli 4000 1
python3 -I tests/protocol.py bazel-bin/cli/sha3cli
```

A successful build exits with status 0. `//...` includes `//fips202/kats:fips202_kats`, the
crate whose theorems are the twin's known answers. The tests exit with status 0 and each print
one line:

```
8084 of 8084 NIST requests passed (4042 vectors, each one-shot and streamed)
4000 of 4000 random requests agree with hashlib (seed 1; ...)
112 malformed requests each stopped the driver with exit status 2; 5 lines that are not UTF-8 each stopped it with exit status 1; 6 groups of well-formed edge cases; 0 failures
```

The first build also checks the proofs of Rattle's standard library: under 3 minutes on 8
cores. The driver's verdict takes about 2 more. `bazel build //...` from a fresh clone took
161 s on 8 cores for us (before the known answers were a Bazel target). With Rattle's standard
library already in a Bazel disk cache, it took 53 s with four jobs on 21 December 2026, and
gives a driver with SHA-256
`9a4c8333d2694fc896282842a7e043c22d09c07290096b9e761984ffcbd17fb6`. Settings for one machine,
such as `--jobs` or `--disk_cache`, go in an untracked `user.bazelrc`.

To regenerate the generated files, run `python3 -I tools/antt_kats.py` and
`python3 -I tools/gen_steps.py`. A build checks them like any other file.

## Using it

From a Rattle program, depend on `//sha3` (see `cli/BUILD.bazel`). The public API has no
preconditions:

```rust
// One shot: `message` is a `&[u8]`.
let mut digest = [0u8; 32];
sha3::sha3_256(message, &mut digest);

// Streaming: `append` the pieces (each a `&[u8]`), then `extract` into a `&mut [u8]`.
let mut state = sha3::KeccakState::shake256();
state.append(first);
state.append(second);
state.extract(output, false);   // `true` wipes the state, ready for a new hash
```

The test driver reads one request per line on standard input and prints the output in hex. The
header of `cli/src/main.rt` describes the format:

```sh
echo "once sha3_256 616263" | bazel-bin/cli/sha3cli
echo "stream shake256 6162:63 16,16" | bazel-bin/cli/sha3cli
```

## Documentation

| Document | Contents |
|---|---|
| [docs/CLAIMS.md](docs/CLAIMS.md) | What the claims cover, the full [claims table](docs/CLAIMS.md#the-claims), the [tests and planted bugs](docs/CLAIMS.md#tests-and-planted-bugs), and [what to trust](docs/CLAIMS.md#what-to-trust) |
| [docs/PROOFS.md](docs/PROOFS.md) | The sponge's claims in full, [using the stream from another proved program](docs/PROOFS.md#using-the-stream-from-another-proved-program), how it is proved, the [planted bugs](docs/PROOFS.md#planted-bugs), and [what is not proved](docs/PROOFS.md#what-is-not-proved) |
| [docs/SPEC-REVIEW.md](docs/SPEC-REVIEW.md) | The review of the twin against FIPS 202, and where it departs from SymCrypt's Lean text |
| [docs/PORTING.md](docs/PORTING.md) | The changes from SymCrypt's Rust, what was not ported, and the Rust habits that cost time |
| [testdata/nist/SOURCES.md](testdata/nist/SOURCES.md) | Where NIST's vector archives came from, with their hashes |

## Layout

| Path | Contents |
|---|---|
| `fips202/specs/Fips202.antt` | The twin: FIPS 202 in AnTT, the specification that the functional contracts cite |
| `fips202/kats/` | NIST vectors as theorems about the twin (`specs/Cavp.antt`, generated by `tools/antt_kats.py`): a crate with no code, `//fips202/kats:fips202_kats`, so `bazel build //...` checks them |
| `keccak/` | Keccak-f[1600] (from SymCrypt's `sha3_impl.rs`), its lane-level code twin in `specs/`, and the proofs |
| `sha3/` | The sponge (`KeccakState`) and the SHA-3 and SHAKE functions (from `sha3_impl.rs`, `sha3_variants.rs` and `shake_variants.rs`), the sponge on bytes that their contracts cite (`specs/`), and its proof against the twin (`specs/Lemmas/`) |
| `cli/` | The test driver: a proved program, whose verdict covers the executable that the tests run |
| `tests/` | The NIST, differential and driver protocol tests, and the planted bugs as exact patches (`mutations.py`, `replant.py`) |
| `testdata/nist/` | NIST's CAVP vector archives, with their hashes |
| `tools/` | The NIST vector reader, the generators of `fips202/kats/` and `keccak/proofs/Steps.antt`, and `b`, an optional wrapper that checks the compiler's hash and, with `RATTLE_CPUS` set, runs Bazel through a sibling rattle-http's CPU lock (the planted-bug scripts call it) |
| `docs/` | The claims in full ([docs/CLAIMS.md](docs/CLAIMS.md)), the review of the twin against FIPS 202, the changes from SymCrypt's Rust, and how the sponge's proof goes ([docs/PROOFS.md](docs/PROOFS.md)) |

## Related projects

- [rattle-crypto](https://github.com/mikekelly/rattle-crypto): the index of the verified
  cryptography repositories in Rattle, of which this was the first.
- Repositories that build on this one: [rattle-ed448](https://github.com/mikekelly/rattle-ed448),
  [rattle-mlkem](https://github.com/mikekelly/rattle-mlkem),
  [rattle-mldsa](https://github.com/mikekelly/rattle-mldsa),
  [rattle-composite-mldsa](https://github.com/mikekelly/rattle-composite-mldsa),
  [rattle-x25519mlkem768](https://github.com/mikekelly/rattle-x25519mlkem768) and
  [rattle-secp384r1mlkem1024](https://github.com/mikekelly/rattle-secp384r1mlkem1024).
- [rattle-pki](https://github.com/mikekelly/rattle-pki),
  [rattle-jose](https://github.com/mikekelly/rattle-jose),
  [rattle-tls](https://github.com/mikekelly/rattle-tls) and
  [rattle-cat](https://github.com/mikekelly/rattle-cat) also depend on it; their hub is
  [rattle-http](https://github.com/mikekelly/rattle-http).
- [rattle-sha2](https://github.com/mikekelly/rattle-sha2): SHA-2 and HMAC in Rattle, ported from
  HACL*.

## License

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
