"""Re-measures the planted bugs of tests/mutations.py in a disposable copy, one JSON line per bug:
the revision, what `tools/b build TARGET` said for each of the bug's targets, and (for bugs in the
code that keep memory safety) what the tests said on a driver built there without proofs. From
the repository's root:

    git worktree add --detach ../rattle-sha3-plant
    cp user.bazelrc ../rattle-sha3-plant/ 2>/dev/null
    python3 -I tests/replant.py ../rattle-sha3-plant results.jsonl S1 S2 …   # whole logs in results.jsonl.logs/

Run from this checkout: tests/mutations.py refuses to write anywhere but the disposable copy.
With RATTLE_CPUS set, each Bazel command goes through tools/b's CPU lock on its own.
"""
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mutations  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS = [["kats.py"], ["differential.py", "4000", "1"], ["differential.py", "4000", "2"], ["protocol.py"]]


def run(cmd, cwd, timeout=21600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def refusal(text):
    """The first lines that say why a build failed: errors, where (`--> FILE:LINE`), and the goals
    left, each cut to 300 characters."""
    keep = [l.strip()[:300] for l in text.splitlines()
            if l.startswith("error") or l.lstrip().startswith("--> ") or l.lstrip().startswith("goal ")]
    return keep[:8]


def main():
    target = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2])
    logs = pathlib.Path(str(out) + ".logs")   # each proof build's whole output, beside OUT
    logs.mkdir(exist_ok=True)
    if target == ROOT:
        raise SystemExit("the disposable copy must not be this checkout")
    rev = subprocess.run(["git", "-C", str(target), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    for bug in sys.argv[3:]:
        run(["git", "checkout", "--", "."], target)
        rc, text = run([sys.executable, "-I", str(ROOT / "tests" / "mutations.py"), bug, str(target)], ROOT)
        if rc != 0:
            out.open("a").write(json.dumps({"bug": bug, "rev": rev, "applied": False, "why": text[-300:]}) + "\n")
            continue
        rec = {"bug": bug, "rev": rev, "applied": True, "builds": {}}
        for label in mutations.BUGS[bug][2]:
            start = time.time()
            rc, text = run(["tools/b", "build", label], target)
            (logs / ("%s-%s.log" % (bug, label.strip("/").replace("/", "_").replace(":", "_")))).write_text(text)
            rec["builds"][label] = {"rc": rc, "seconds": round(time.time() - start), "refusal": refusal(text)}
            print(bug, label, "rc", rc, flush=True)
        if bug not in mutations.NO_TESTS:
            run([sys.executable, "-I", str(ROOT / "tests" / "mutations.py"), "unproved", str(target)], ROOT)
            rc2, _ = run(["tools/b", "build", "//cli:sha3cli"], target)
            rec["unproved_driver_rc"] = rc2
            if rc2 == 0:
                rec["tests"] = {}
                binary = str(target / "bazel-bin" / "cli" / "sha3cli")
                for t in TESTS:
                    rc3, text3 = run([sys.executable, "-I", str(ROOT / "tests" / t[0]), binary] + t[1:], ROOT)
                    lines = [l for l in text3.splitlines() if l.strip()]
                    rec["tests"][" ".join(t)] = {"rc": rc3, "summary": lines[-2:]}
        else:
            rec["tests"] = "not run: see mutations.NO_TESTS"
        run(["git", "checkout", "--", "."], target)
        out.open("a").write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
