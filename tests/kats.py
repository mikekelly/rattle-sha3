"""Runs every NIST CAVP byte-oriented vector for SHA3-224/256/384/512 and SHAKE128/256
(ShortMsg, LongMsg and, for SHAKE, VariableOut) through the sha3cli driver.

    python3 -I tests/kats.py bazel-bin/cli/sha3cli

Each message goes through the one-shot functions, and again split into pieces for separate
`append` calls, with SHAKE output split into separate `extract` calls.
"""

import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import nist  # noqa: E402

FILES = {
    "sha3_224": ["SHA3_224ShortMsg.rsp", "SHA3_224LongMsg.rsp"],
    "sha3_256": ["SHA3_256ShortMsg.rsp", "SHA3_256LongMsg.rsp"],
    "sha3_384": ["SHA3_384ShortMsg.rsp", "SHA3_384LongMsg.rsp"],
    "sha3_512": ["SHA3_512ShortMsg.rsp", "SHA3_512LongMsg.rsp"],
    "shake128": ["SHAKE128ShortMsg.rsp", "SHAKE128LongMsg.rsp", "SHAKE128VariableOut.rsp"],
    "shake256": ["SHAKE256ShortMsg.rsp", "SHAKE256LongMsg.rsp", "SHAKE256VariableOut.rsp"],
}


def pieces(data, rng):
    """Splits data at random points into 1 to 5 pieces, some of them empty."""
    cuts = sorted(rng.randint(0, len(data)) for _ in range(rng.randint(0, 4)))
    bounds = [0] + cuts + [len(data)]
    return [data[a:b] for a, b in zip(bounds, bounds[1:])]


def sizes(total, rng):
    cuts = sorted(rng.randint(0, total) for _ in range(rng.randint(1, 4)))
    bounds = [0] + cuts + [total]
    return [b - a for a, b in zip(bounds, bounds[1:])]


def request(function, chunks, out_sizes):
    text = ":".join(c.hex() for c in chunks) if any(chunks) or len(chunks) > 1 else "-"
    if len(chunks) > 1 and not any(chunks):
        text = ":".join("" for _ in chunks)
    line = f"{function} {text if text else '-'}"
    if out_sizes:
        line += " " + ",".join(str(s) for s in out_sizes)
    return line


def main():
    binary = sys.argv[1]
    rng = random.Random(202)
    lines, wanted, names = [], [], []
    for function, files in FILES.items():
        for name in files:
            for record in nist.rsp(name):
                msg, want = nist.message(record), nist.output(record)
                shake = function.startswith("shake")
                lines.append(request(function, [msg], [len(want)] if shake else []))
                wanted.append(want.hex())
                names.append(f"{name} {record.get('Len') or record.get('COUNT')} one-shot")
                lines.append(request(function, pieces(msg, rng), sizes(len(want), rng) if shake else []))
                wanted.append(want.hex())
                names.append(f"{name} {record.get('Len') or record.get('COUNT')} streamed")
    run = subprocess.run([binary], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    got = run.stdout.split("\n")[: len(lines)]
    failures = [(n, l, w, g) for n, l, w, g in zip(names, lines, wanted, got) if w != g]
    for n, l, w, g in failures[:10]:
        print(f"FAIL {n}\n  request {l[:120]}\n  want {w[:64]}\n  got  {g[:64]}")
    print(f"{len(lines) - len(failures)} of {len(lines)} NIST requests passed "
          f"({len(lines) // 2} vectors, each one-shot and streamed)")
    sys.exit(1 if failures or len(got) != len(lines) else 0)


if __name__ == "__main__":
    main()
