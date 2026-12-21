# Review of the twin against FIPS 202

`fips202/specs/Fips202.antt` is the specification that the contracts cite, so it is the AnTT
a reader has to trust. It was transliterated from SymCrypt's Lean specification
(`SymCRust/lean/Spec/SHA3/Spec.lean` and helpers in `Spec/Defs.lean`, commit `c2e575a`). Each
definition was then read against FIPS 202 (August 2015), with the results below.

Evidence beyond the reading:

- 23 NIST CAVP vectors are theorems about the twin, proved by `refl` (`fips202/kats/`, the
  crate `//fips202/kats:fips202_kats`, so `bazel build //...` checks them). They
  cover all six functions: the empty message; messages one byte below the rate (SHA3-224,
  SHA3-256 and SHA3-512) and exactly at it (all but SHA3-224); messages just past two blocks (SHA3-256, SHA3-512 and SHAKE128), and a 547-byte SHA3-256 message, just
  over four blocks. Longer messages meet AnTT's default step limit. SHAKE256 output reaches
  250 bytes, past one block. NIST has no SHAKE128 output longer than 140 bytes, below its
  168-byte rate, so only the differential tests squeeze SHAKE128 past one block.
- Two planted bugs (a ρ offset off by one, and the padding length off by one) each made all 19
  vectors of the first set fail. The padding bug is now T1 of `tests/mutations.py`: re-measured
  on 21 December 2026, it makes all 23 KATs fail ([PROOFS.md](PROOFS.md#planted-bugs)).
- The Keccak-f proof ties the twin to SymCrypt's tables. Its ι constants, computed by
  Algorithm 5's LFSR, equal `KECCAK_IOTA_K` as numbers. Its ρ, computed by Algorithm 2, equals
  the code's ρ step with `KECCAK_RHO_K`, which fixes the 24 offsets that the step uses. Entry 0
  is never used, since lane (0, 0) is not rotated, so the proof says nothing about it (it is
  0, as in FIPS 202's Table 2).

## Conventions

| Topic | FIPS 202 | Lean (SymCrypt) | Twin | Note |
|---|---|---|---|---|
| Bit strings | strings, indexed from 0 | `Vector Bool n`, LSB first | `List Bool`, LSB first | No length in the type. Each function assumes the lengths that Lean's types enforce, and gives Lean's result on such inputs. Reads out of range give `false`, `[]` or 0. |
| Bits in a byte (§B.1) | bit 8i + j of the string is bit j of byte i | `bytesToBits`/`bitsToBytes` (FIPS 203 Alg. 3, 4) | `bytesToBits`, `byte_at`, `bitsToBytes` | Same. `byte_at` sums `bit · 2^j` with no wrap, as Lean's sum never exceeds 255. |
| State | A[x, y, z] | `Vector (Vector Lane 5) 5`, `A[x][y]` | `List (List Lane)`, `lane A x y` | Same order: x outer, y inner. |
| Coordinates mod 5 | `(x − 1) mod 5` etc. | `Fin 5` arithmetic | `(x + 4) % 5`, `(x + 1) % 5`, `(x + 3 * y) % 5` | Same values for x, y < 5. |
| Loops | "for t from 0 to 23" | `for t in [0:24]` | recursion with a count of steps left | Same steps, in the same order. |

## Definitions

| FIPS 202 | Twin | Checked |
|---|---|---|
| Table 1: b = 1600, w = 64, ℓ = 6 | `b`, `w`, `ℓ` | Yes |
| §2.3 Trunc_s(X) | `Trunc s X = take s X` | Bits 0 to s − 1. |
| §3.1.2 string to state | `stringToState`: lane (x, y) is bits w(5y + x) to w(5y + x) + w − 1 | Yes |
| §3.1.3 state to string | `stateToString`: bit i is bit i mod w of lane ((i / w) mod 5, (i / w) / 5) | Inverse of the above. |
| §3.2.1 Alg. 1, θ | C[x] = A[x][0] ⊕ … ⊕ A[x][4]; D[x] = C[x − 1] ⊕ rot(C[x + 1], 1); A′[x][y] = A[x][y] ⊕ D[x] | `rotate_left v 1` gives out[z] = v[(z − 1) mod 64], which is FIPS's C[(x + 1) mod 5, (z − 1) mod w]. |
| §3.2.2 Alg. 2 and Table 2, ρ | `ρ_walk` runs Algorithm 2's loop from (x, y) = (1, 0); `ρ` rotates lane (x, y) by its offset mod w | A′[x, y, z] = A[x, y, (z − (t + 1)(t + 2)/2) mod w] is a left rotation by the offset. The result equals Table 2 (and SymCrypt's table), by computation in the proof. |
| §3.2.3 Alg. 3, π | A′[x][y] = A[(x + 3y) mod 5][x] | Yes |
| §3.2.4 Alg. 4, χ | A′[x][y] = A[x][y] ⊕ (¬A[x + 1][y] ∧ A[x + 2][y]) | `(A ⊕ 1) · B` is complement and AND, lane-wise, as in Lean's note. |
| §3.2.5 Alg. 5, rc(t) | 1 if t mod 255 = 0; otherwise start from R = 10000000 and, t mod 255 times, set R = 0 ‖ R, add R[8] into R[0], R[4], R[5] and R[6], and keep Trunc₈(R); return R[0] | Yes |
| §3.2.5 Alg. 6, ι | RC = 0^w; RC[2^j − 1] = rc(j + 7iᵣ) for j = 0 to ℓ; lane (0, 0) ⊕= RC | The values equal SymCrypt's 24 constants, by computation. |
| §3.3 Rnd and Alg. 7, KECCAK-p[b, n_r] | Rnd = ι ∘ χ ∘ π ∘ ρ ∘ θ; rounds iᵣ = 12 + 2ℓ − n_r to 12 + 2ℓ − 1 | Yes, for n_r ≤ 24. See note 6. |
| §3.4 KECCAK-f[1600] | KECCAK-p[1600, 24] | Yes |
| §5.1 Alg. 9, pad10*1(x, m) | 1 ‖ 0^j ‖ 1, with j = (−m − 2) mod x | `padLen_j x m = (x − (m + 2) % x) % x`, which is (−m − 2) mod x for x > 0, the only case used. Lean computes it in ℤ. |
| §4 Alg. 8, SPONGE[f, pad, r](N, d) | P = N ‖ pad(r, len N); blocks of r bits; S = 0^b; S = f(S ⊕ (Pᵢ ‖ 0^c)); then Z = Z ‖ Trunc_r(S) and S = f(S) until d ≤ \|Z\|; Trunc_d(Z) | See note 1. |
| §5.2 KECCAK[c] | SPONGE[KECCAK-p[1600, 24], pad10*1, 1600 − c] | Yes |
| §6.1 SHA3-224/256/384/512 | KECCAK[2n](M ‖ 01, n); suffix bit 0 = 0, bit 1 = 1 | Yes |
| §6.2 SHAKE128/256 | KECCAK[256 or 512](M ‖ 1111, d) | Yes |
| §B.1 byte interface | `sha3_n msg`, `shake128 msg n`, `shake256 msg n` over bytes, with n bytes of SHAKE output | As Lean's byte wrappers. |

## Where it departs from the Lean text

1. **Squeezing is bounded by a count of steps.** Lean's `SPONGE.squeeze` recurses until
   `d ≤ |Z|`, with termination proved well-founded. AnTT accepts only structural recursion, so
   `SPONGE_squeeze` takes d steps of fuel. Each step adds r ≥ 1 bits, so d steps always
   suffice, and with no fuel left it returns `Trunc d Z`, as step 9 of Algorithm 8 does. Like Lean's, it applies
   f once more after the last block it uses, which changes no output.
2. **Lengths are not in the types,** as described under Conventions. Lean's proof obligations
   for lengths (`padLen_dvd`, `blocks_bound`) have no counterpart, because the twin never needs
   them to type-check.
3. **Bitwise operations take the length of their first argument.** Lean's are on vectors of
   one length.
4. **RawSHAKE128 and RawSHAKE256 (§6.3) are left out,** since nothing uses them.
5. **The incremental sponge (Lean's `XOF.lean`) is not transliterated.** It is not a FIPS 202
   construct; SymCrypt uses it to bridge to its streaming code. The functional proof of the
   sponge uses its own: the sponge on bytes in `sha3/specs/Sponge.antt`, proved equal to the
   twin's `SPONGE` in `sha3/specs/Lemmas/Output.antt`, so it needs no review.
6. **KECCAK-p is right only for n_r ≤ 24.** FIPS 202 allows more rounds: KECCAK-p[1600, 30]
   runs iᵣ from −6 to 23. The twin's round index is a natural number, so 12 + 2ℓ − n_r stops at
   0 and its 30 rounds run from 0 to 29. Lean's text runs 0 to 23. The three give different
   results, but only past 24 rounds, which nothing here uses: KECCAK-f is KECCAK-p[1600, 24].
