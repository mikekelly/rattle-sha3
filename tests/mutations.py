"""The planted bugs of docs/PROOFS.md and docs/CLAIMS.md, as exact patches, applied to a DISPOSABLE
copy of the repository (other repositories may build against this checkout, so it is never
planted); the shared checkout is refused. From the repository's root:

    git worktree add --detach ../rattle-sha3-plant
    cp user.bazelrc ../rattle-sha3-plant/ 2>/dev/null
    python3 -I tests/mutations.py S1 ../rattle-sha3-plant
    (cd ../rattle-sha3-plant && tools/b build //sha3)   # must fail: record what refuses it
    # what the tests alone notice: `python3 -I tests/mutations.py unproved ../rattle-sha3-plant`
    # adds `proved = False,` to //cli:sha3cli there (a build that proves nothing); build
    # //cli:sha3cli there and run tests/kats.py, differential.py (seeds 1 and 2) and protocol.py
    # on its bazel-bin/cli/sha3cli
    (cd ../rattle-sha3-plant && tools/b clean --expunge && bazel shutdown)
    git worktree remove --force ../rattle-sha3-plant

tests/replant.py does all of this for a list of bugs and writes one JSON line per bug.

Each replacement must match exactly once, or nothing is written. Each bug names the targets that
must refuse it, built one at a time in that order: S1 to S8 are the functional bugs of
docs/PROOFS.md ("Planted bugs"), S9 a bug that breaks memory safety, K1 and K2 bugs in Keccak-f
planted in the code and its code twin alike (so only the proof against FIPS 202 can see them),
T1 a bug in the twin (FIPS 202's padding), and D1 the driver's bug of docs/CLAIMS.md.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPONGE = "sha3/src/sponge.rt"
LIB = "sha3/src/lib.rt"
KECCAK = "keccak/src/lib.rt"
CODE_TWIN = "keccak/specs/Keccak.antt"
TWIN = "fips202/specs/Fips202.antt"
DRIVER = "cli/src/main.rt"

BUGS = {
    "S1": ("`extract_byte` reads the next byte of the lane (`8 * ((index + 1) % 8)`)",
           [(SPONGE, "(state[index / U64_NUM_BYTES] >> (8 * (index % 8)))",
             "(state[index / U64_NUM_BYTES] >> (8 * ((index + 1) % 8)))")],
           ["//sha3"]),
    "S2": ("`reset` leaves the lanes as they are (no `wipe`)",
           [(SPONGE, "        wipe(&mut self.state);\n        self.state_index = 0;\n        self.squeeze_mode = false;\n",
             "        self.state_index = 0;\n        self.squeeze_mode = false;\n")],
           ["//sha3"]),
    "S3": ("the padding's final bit at bit 62 of the block's last lane, not 63",
           [(SPONGE, "^= 1u64 << 63;", "^= 1u64 << 62;")],
           ["//sha3"]),
    "S4": ("SHA-3's padding byte set to SHAKE's `0x1f`",
           [(LIB, "pub const SHA3_PADDING_VALUE: u8 = 0x06;", "pub const SHA3_PADDING_VALUE: u8 = 0x1f;")],
           ["//sha3"]),
    "S5": ("`append_bytes` shifts each byte one byte up (`8 * ((state_index + i + 1) % 8)`)",
           [(SPONGE, "(buffer[i] as u64) << (8 * ((state_index + i) % 8))",
             "(buffer[i] as u64) << (8 * ((state_index + i + 1) % 8))")],
           ["//sha3"]),
    "S6": ("`load_lane` swaps its first two bytes",
           [(SPONGE, "        data[offset], data[offset + 1], data[offset + 2],",
             "        data[offset + 1], data[offset], data[offset + 2],")],
           ["//sha3"]),
    "S7": ("`extract` goes on from a used-up block without permuting it (its first check resets the "
           "index but no longer calls `keccak_permute`)",
           [(SPONGE, "        if (rem_result_len > 0) && (self.state_index == self.input_block_size) {\n"
                     "            keccak_permute(&mut self.state);\n",
             "        if (rem_result_len > 0) && (self.state_index == self.input_block_size) {\n")],
           ["//sha3"]),
    "S8": ("`extract_lanes` skips a lane after it permutes (state index 8 and lane index 1, not 0)",
           [(SPONGE, "                keccak_permute(&mut self.state);\n                self.state_index = 0;\n"
                     "                lane_index = 0;\n            }\n\n            store_lane(",
             "                keccak_permute(&mut self.state);\n                self.state_index = 8;\n"
             "                lane_index = 1;\n            }\n\n            store_lane(")],
           ["//sha3"]),
    "S9": ("`append`'s first loop no longer counts down the bytes left, so it can read past the data "
           "(memory safety)",
           [(SPONGE, "            append_byte(&mut self.state, &mut self.state_index, data[data_index]);\n"
                     "            data_index += 1;\n            rem_data_len -= 1;\n",
             "            append_byte(&mut self.state, &mut self.state_index, data[data_index]);\n"
             "            data_index += 1;\n")],
           ["//sha3"]),
    "K1": ("ρ's offset for lane (2, 0) made 63, not 62, in the code and its code twin alike",
           [(KECCAK, "     0,  1, 62, 28, 27,     // y = 0\n", "     0,  1, 63, 28, 27,     // y = 0\n"),
            (CODE_TWIN, "RHO_K = [ 0, 1, 62, 28,", "RHO_K = [ 0, 1, 63, 28,")],
           ["//keccak"]),
    "K2": ("ι's last round constant made 0x8000000080008009, not ...8008, in the code and its code twin "
           "alike",
           [(KECCAK, "0x0000000080000001, 0x8000000080008008,\n];", "0x0000000080000001, 0x8000000080008009,\n];"),
            (CODE_TWIN, "0x0000000080000001, 0x8000000080008008 ]", "0x0000000080000001, 0x8000000080008009 ]")],
           ["//keccak"]),
    "T1": ("the twin's pad10*1 one zero short: j = (x - (m + 1) % x) % x, not (m + 2), the code "
           "unchanged",
           [(TWIN, "padLen_j x m = (x - (m + 2) % x) % x", "padLen_j x m = (x - (m + 1) % x) % x")],
           ["//fips202/kats:fips202_kats", "//sha3"]),
    "D1": ("the driver without its check that hex has an even length (`unhex` could read past the end)",
           [(DRIVER, "        if text.len() % 2 != 0 {\n            return None;\n        }\n        let mut out = Vec::new();\n"
                     "        let mut i: usize = 0;\n",
             "        let mut out = Vec::new();\n        let mut i: usize = 0;\n")],
           ["//cli:sha3cli"]),
}

# Bugs that no driver built without proofs is tested on: T1 leaves the code unchanged, and S9 and
# D1 break memory safety, so such a driver's runs would have undefined behavior.
NO_TESTS = {"T1", "S9", "D1"}

UNPROVED = [("cli/BUILD.bazel", '    name = "sha3cli",\n', '    name = "sha3cli",\n    proved = False,\n')]


def disposable(arg):
    """The disposable copy named on the command line; never the shared checkout."""
    target = pathlib.Path(arg).resolve()
    if target == ROOT or not (target / SPONGE).is_file():
        raise SystemExit(f"DIR must be a disposable copy of the repository, not the shared checkout: {target}")
    return target


def apply(patches, target):
    texts = {}
    for path, old, new in patches:
        text = texts.get(path) or (target / path).read_text()
        if text.count(old) != 1:
            raise SystemExit(f"the text to replace occurs {text.count(old)} times in {path}: {old!r}")
        texts[path] = text.replace(old, new)
    for path, text in texts.items():
        (target / path).write_text(text)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "unproved":
        apply(UNPROVED, disposable(sys.argv[2]))
        print("added proved = False to //cli:sha3cli in the disposable copy")
        return
    if len(sys.argv) != 3 or sys.argv[1] not in BUGS:
        raise SystemExit(f"usage: mutations.py N DIR, N one of {list(BUGS)}, or `unproved DIR`")
    target = disposable(sys.argv[2])
    name, patches, _ = BUGS[sys.argv[1]]
    apply(patches, target)
    print(f"planted bug {sys.argv[1]} in {target}: {name}")


if __name__ == "__main__":
    main()
