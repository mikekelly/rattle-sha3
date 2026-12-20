# Porting notes: SymCrypt's Rust to Rattle

The port mirrors SymCrypt's portable path (`SymCRust/src/sha3/sha3_impl.rs` at `c2e575a`)
function by function, with the same names and comments, so that the two can be read side by
side. Here is what changed, and why.

## Changed for Rattle

| SymCrypt | Rattle port | Why |
|---|---|---|
| `debug_assert!(…)` | `requires` clauses on private methods, and two ghost invariants on `KeccakState` | A Rattle assertion is a proof goal. What SymCrypt checks in debug builds is proved here for every build. |
| A `padding_value` of any byte | A third ghost invariant: the padding byte is `0x06` or `0x1f`, and `new` and `init` require it | The functional contracts say which domain bits the padding byte carries, and those two are the only ones SymCrypt uses. Without the invariant, `reset` could not promise a state that pads as FIPS 202 does. |
| `append_byte(&mut self, …)`, `extract_byte(&mut self)` | Free functions on the fields that they change, `(state, state_index)` | A `&mut self` method must leave the type's invariant true. In the middle of `append` the index may equal the rate for a moment, which the invariant rules out while absorbing. |
| `append_byte` and `extract_byte` assert the mode and `state_index < input_block_size` | They require only `state_index < 200`, which is what memory safety needs | They no longer see the mode or the rate. Their callers' invariants supply the rest. |
| `append_bytes` asserts `state_index + len ≤ input_block_size` | `requires fits { state_index + len < input_block_size }` | Stricter: `append` permutes as soon as a block is full, so the index never reaches the rate when it calls `append_bytes`, and the type's invariant needs that. |
| `init` sets the rate and padding, then calls `reset` | It also zeroes the index and mode before calling `reset` | The invariant must hold at the call, and the old index may exceed a new, smaller rate. |
| `data.chunks_exact(8).take(lane_count)` with `chunk.try_into().unwrap()` and `u64::from_le_bytes` | An index loop and `load_lane`, with `requires room { lane_count * 8 ≤ length data }` | The skill advises plain loops over iterator chains, which are hard to prove things about. On short data, Rust's `take` would quietly absorb fewer lanes; `room` makes the count exactly `lane_count`, as every caller passes. |
| `result[..].copy_from_slice(&lane.to_le_bytes())` | `store_lane`, a loop over 8 bytes | The same reason. |
| `crate::common::wipe_slice`, which calls `SymCryptWipe` | A local `wipe` loop of ordinary stores | No such helper in Rattle's library. `SymCryptWipe` is meant to survive optimization; this loop has no such guarantee, and Rattle makes no claim that a wipe survives optimization or hides secrets. |
| Parameters named `result` | `output`, in functions with clauses: `extract_lanes`, `extract` and the one-shot functions | `result` is the return value in a clause. |
| `KeccakState::default()` followed by `init` | `KeccakState::new(rate, padding)` | A `KeccakState` with rate 0 would break the invariant. |
| Traits `HashParams`, `StatefulHash`, `OneShotHash` and `StatefulXof`, with const generics, on wrapper types around a `pub(crate)` `KeccakState` | A public `KeccakState` with constructors `KeccakState::sha3_256()` etc., and one-shot functions `sha3_256(data, &mut [u8; 32])` etc. | Simpler to state and prove. Trait methods in Rattle take their contracts from the trait, and associated constants are a dialect feature. As in SymCrypt, `new`, `init`, `append_lanes`, `zero_append_block` and `apply_padding` are `pub(crate)`; `append`, `extract` and `reset` are public, with no preconditions. One difference: SymCrypt's SHA-3 wrappers give a digest of fixed size, while `extract` on a SHA-3 state takes any length. Past the digest's size, its output is not SHA-3. |
| `#[derive(Clone, PartialEq, Debug, Default)]`, `repr(C)` and `align` | Dropped | Not needed. `repr(C)` and the alignment served the C FFI. |
| `impl Drop` that wipes | Kept | |

## Not ported

- The FFI shims (`ffi.rs`), `export_state` and `import_state` (`todo!()` in SymCrypt), and `self_test`.
- The optimized scalar permutation (`keccak_opt.rs`), and the 4-way and AVX2 variants
  (`keccak4x.rs`, `keccak4x_hybrid.rs`, `shake4x.rs`, `shake1x.rs`). SymCrypt's production path
  routes through the textbook permutation, as this port does. Rattle has no AVX2 intrinsics but
  does have `Simd<T, N>` and verified `asm fn`, so a 4-way version is possible later.

## Unchanged

The textbook permutation's step functions, the order of every assignment in π and χ, the ρ and
ι tables, the padding, and the control flow of `append`, `append_lanes`, `apply_padding`,
`extract_lanes` and `extract`. In particular, the defensive re-checks in `extract` stay. Three
planted bugs that removed one of them turned out to be equivalent to the original, because a
later check covers the same case.

## Rust habits that cost time

- **Splitting crates.** `unproved = ["sponge"]` does not leave a module out if proved code calls
  it, so the proved Keccak-f had to move to its own crate before it could get a verdict.
- **Type invariants and helper methods.** See `append_byte` above. This is the change to the
  code's structure that the port needed, and it was the only one.
- **The Rattle `Bazel` module.** `rules_rust` reads only the root module's toolchain, so this
  repository repeats Rattle's.
