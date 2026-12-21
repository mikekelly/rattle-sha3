"""The sha3cli driver's protocol (the header of cli/src/main.rt): a malformed request stops it with
exit status 2, after answering every request before it, and nothing else does. Its input is
UTF-8 text, and a line that is not valid UTF-8 is an input error, with exit status 1.

    python3 -I tests/protocol.py bazel-bin/cli/sha3cli

Each malformed line is sent between two well-formed ones. Among them: a field missing or extra,
an unknown mode or function (names are case-sensitive), hex of odd length or with a digit that
is not hex, `-` inside CHUNKS, two spaces, a leading or trailing space, a carriage return,
`once` with several chunks, `once` SHAKE without exactly one output size, a SHA-3 request with
OUTPUT, and output sizes that are empty, signed, not decimal, or 10^9 and over. Lines that are
not valid UTF-8 must stop the driver with exit status 1 after one answer; valid UTF-8 that is not
ASCII is merely malformed. It also checks that empty lines are skipped, that the last line needs
no newline, that hex digits A to F may be upper or mixed case, that `-` and an empty CHUNKS mean
no bytes, that sizes may have leading zeros, and that a SHAKE stream with no sizes, or sizes of
0, answers an empty line.
"""

import hashlib
import subprocess
import sys

GOOD = "once sha3_256 616263"
OUT = hashlib.sha3_256(b"abc").hexdigest()


def run(binary, data):
    """Sends raw bytes, and returns the exit status and the lines printed."""
    proc = subprocess.run([binary], input=data, capture_output=True)
    return proc.returncode, proc.stdout.decode().splitlines()


def lines(*requests):
    return "".join(r + "\n" for r in requests).encode()


def malformed_lines():
    bad = ["once sha3_256", "once", "sha3_256 616263", "once sha3_256 61 1 2", "x", " "]
    bad += ["onc sha3_256 61", "ONCE sha3_256 61", "streams sha3_256 61", "after_wipe sha3_256 61",
            "after-wipes sha3_256 61", "once sha3_255 61", "once SHA3_256 61", "once sha3-256 61",
            "once shake 61 1", "once shake512 61 1", "sha3_256 once 61"]
    for head in ("once sha3_256", "stream sha3_384", "after-wipe sha3_512", "after-squeeze sha3_224",
                 "after-reset sha3_256", "once shake128", "stream shake256"):
        tail = " 1" if "shake" in head else ""
        bad += [f"{head} 616{tail}", f"{head} 6g{tail}", f"{head} 0x61{tail}", f"{head} --{tail}",
                f"{head} 61:6{tail}", f"{head} 61:-{tail}", f"{head} -:61{tail}"]
    bad += ["once sha3_256  616263", "once  sha3_256 61", " once sha3_256 61", "once sha3_256 61 ",
            "once sha3_256 61\r", "once shake128 61 1\r", "once sha3_256 61:62", "once shake128 61:62 1"]
    bad += ["once shake128 61", "once shake256 -", "once shake128 61 1,2", "once shake256 61 0,0"]
    bad += ["once sha3_224 61 28", "once sha3_256 61 32", "stream sha3_256 61 32", "after-wipe sha3_512 61 1",
            "after-reset sha3_384 - 0"]
    for size in ("", "1,", ",1", "-", "-1", "+1", "1.0", "0x10", "a", "1 1", "1000000000", "4294967297",
                 "99999999999", "1,1000000000"):
        bad += [f"stream shake128 61 {size}", f"once shake256 61 {size}"]
    return bad


def not_utf8_lines():
    """Lines that are not valid UTF-8: 0xff, a stray continuation byte, a truncated sequence, an
    overlong encoding, and a surrogate."""
    good = GOOD.encode()
    return [good[:5] + b"\xff" + good[6:], good[:5] + b"\x80" + good[6:], b"once sha3_256 \xc3",
            b"\xc0\xaf", b"once shake128 \xed\xa0\x80 1"]


def main():
    binary = sys.argv[1]
    failures = []
    bad = malformed_lines()
    for line in bad:
        status, out = run(binary, lines(GOOD, line, GOOD))
        if status != 2 or out != [OUT]:
            failures.append((repr(line), "exit 2 after one answer", f"exit {status}, answers {out}"))
    for line in not_utf8_lines():
        status, out = run(binary, GOOD.encode() + b"\n" + line + b"\n" + GOOD.encode() + b"\n")
        if status != 1 or out != [OUT]:
            failures.append((repr(line), "exit 1 after one answer", f"exit {status}, answers {out}"))
    status, out = run(binary, f"{GOOD}\nonce sha3_256 61é\n{GOOD}\n".encode("utf-8"))
    if status != 2 or out != [OUT]:
        failures.append(("UTF-8 that is not ASCII", "exit 2 after one answer", f"exit {status}, {out}"))

    # Well-formed edge cases.
    upper = bytes.fromhex("ABCDEF0A1B2C3D4E5F")
    empty = {name: hashlib.new(name).hexdigest() for name in ("sha3_224", "sha3_256", "sha3_384", "sha3_512")}
    checks = [
        (["", GOOD, "", "", "once sha3_256 ABCDEF0A1B2C3D4E5F", "stream sha3_512 aBcDeF:0A1b2C3d4E5f"],
         [OUT, hashlib.sha3_256(upper).hexdigest(), hashlib.sha3_512(upper).hexdigest()],
         "empty lines, and upper-case and mixed-case hex"),
        (["once sha3_224 -", "once sha3_256 ", "stream sha3_384 :", "after-wipe sha3_512 -",
          "after-squeeze sha3_256 ::", "after-reset sha3_224 -"],
         [empty["sha3_224"], empty["sha3_256"], empty["sha3_384"], empty["sha3_512"], empty["sha3_256"],
          empty["sha3_224"]],
         "no bytes, by - and by an empty CHUNKS, in every mode"),
        (["once shake128 - 0032", "stream shake256 61 0,0,5", "once shake256 - 0", "stream shake128 61",
          "stream shake256 - 0", "after-squeeze shake128 6162 7,0,9"],
         [hashlib.shake_128(b"").hexdigest(32), hashlib.shake_256(b"a").hexdigest(5), "", "", "",
          hashlib.shake_128(b"ab").hexdigest(16)],
         "SHAKE: sizes with leading zeros, sizes of 0, and a stream with no sizes"),
        (["once shake256 616263 100000"], [hashlib.shake_256(b"abc").hexdigest(100000)],
         "a SHAKE256 output of 100000 bytes"),
    ]
    for requests, want, name in checks:
        status, out = run(binary, lines(*requests))
        if status != 0 or out != want:
            failures.append((name, f"exit 0, {[w[:40] for w in want]}", f"exit {status}, {[o[:40] for o in out]}"))
    status, out = run(binary, GOOD.encode())
    if status != 0 or out != [OUT]:
        failures.append(("no final newline", "exit 0 and one answer", f"exit {status}, {out}"))
    status, out = run(binary, b"")
    if status != 0 or out != []:
        failures.append(("empty input", "exit 0", f"exit {status}, {out}"))

    for n, w, g in failures[:10]:
        print(f"FAIL {n}\n  want {w}\n  got  {g}")
    print(f"{len(bad) + 1} malformed requests each stopped the driver with exit status 2; "
          f"{len(not_utf8_lines())} lines that are not UTF-8 each stopped it with exit status 1; "
          f"{len(checks) + 2} groups of well-formed edge cases; {len(failures)} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
