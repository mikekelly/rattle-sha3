"""Differential tests of the sha3cli driver against Python's hashlib (OpenSSL's SHA-3).

    python3 -I tests/differential.py bazel-bin/cli/sha3cli [COUNT] [SEED]

Random messages of random lengths, cut into random pieces for `append`. For SHAKE, the
output is squeezed in several `extract` calls whose sizes are chosen so that calls start
in the middle of a lane, end on a lane or block boundary, or cross blocks: the case where
SymCrypt's verification found a bug. Multi-call output must equal hashlib's one-shot
output of the same total length.

Each request also picks how the driver hashes it: the one-shot function, a fresh
`KeccakState`, or a state reused after an `extract` with `wipe`, an `extract` without it
(the next `append` starts a new hash), or a `reset`. Every way must give hashlib's answer.
"""

import hashlib
import random
import subprocess
import sys

RATES = {"sha3_224": 144, "sha3_256": 136, "sha3_384": 104, "sha3_512": 72,
         "shake128": 168, "shake256": 136}


def length(rng, rate):
    """Message lengths near multiples of the rate and of 8, and some at random."""
    kind = rng.random()
    if kind < 0.4:
        return max(0, rng.randint(0, 4) * rate + rng.randint(-9, 9))
    if kind < 0.6:
        return rng.randint(0, 3 * rate // 8) * 8 + rng.choice([0, 1, 7])
    return rng.randint(0, 2000)


def pieces(data, rng):
    cuts = sorted(rng.randint(0, len(data)) for _ in range(rng.randint(0, 6)))
    bounds = [0] + cuts + [len(data)]
    return [data[a:b] for a, b in zip(bounds, bounds[1:])]


def squeezes(rng, rate):
    """Sizes of successive extract calls. Odd sizes leave the next call mid-lane."""
    kind = rng.random()
    if kind < 0.3:
        return [rng.randint(1, 7) for _ in range(rng.randint(2, 40))]
    if kind < 0.5:
        first = rng.choice([1, 3, 5, 7, rate - 1, rate - 3, rate + 1])
        return [first] + [rng.choice([8, 16, rate, rate + 5, 2 * rate - 1]) for _ in range(rng.randint(1, 5))]
    if kind < 0.6:
        return [0, rng.randint(1, 3 * rate), 0, rng.randint(0, 300)]
    return [rng.randint(0, 2 * rate + 9) for _ in range(rng.randint(1, 6))]


REUSE = ["after-wipe", "after-squeeze", "after-reset"]


def main():
    binary = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 4000
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    rng = random.Random(seed)
    lines, wanted, modes = [], [], {}
    for _ in range(count):
        function = rng.choice(list(RATES))
        rate = RATES[function]
        msg = rng.randbytes(length(rng, rate))
        shake = function.startswith("shake")
        out = squeezes(rng, rate) if shake else []
        kind = rng.random()
        if kind < 0.2:
            mode, chunks, out = "once", [msg], [sum(out)] if shake else []
        else:
            mode, chunks = ("stream" if kind < 0.7 else rng.choice(REUSE)), pieces(msg, rng)
        modes[mode] = modes.get(mode, 0) + 1
        line = f"{mode} {function} {':'.join(c.hex() for c in chunks) or '-'}"
        if shake:
            line += " " + ",".join(str(s) for s in out)
            want = getattr(hashlib, function.replace("shake", "shake_"))(msg).digest(sum(out))
        else:
            want = getattr(hashlib, function)(msg).digest()
        lines.append(line)
        wanted.append(want.hex())
    run = subprocess.run([binary], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    got = run.stdout.splitlines()
    if len(got) != len(lines):
        sys.exit(f"FAIL: {len(lines)} requests but {len(got)} responses")
    failures = [(l, w, g) for l, w, g in zip(lines, wanted, got) if w != g]
    for l, w, g in failures[:10]:
        print(f"FAIL request {l[:160]}\n  want {w[:64]}\n  got  {g[:64]}")
    mid_lane = sum(1 for l in lines if l.split()[1].startswith("shake")
                   and any(int(s) % 8 for s in l.split()[-1].split(",")[:-1]))
    print(f"{len(lines) - len(failures)} of {len(lines)} random requests agree with hashlib "
          f"(seed {seed}; {mid_lane} SHAKE requests squeeze again after stopping mid-lane; "
          + ", ".join(f"{n} {m}" for m, n in sorted(modes.items())) + ")")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
