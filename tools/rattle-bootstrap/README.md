# Bootstrapping Rattle in two halves

Copies of Rattle's `bootstrap.sh` (Apache-2.0, Anthropic), split in two. Put them in Rattle's
`rattle/` folder and run them there, under `nice` and `taskset` on a shared host.

- `bootstrap-dev.sh` builds stages 0 to 3 and installs the stage 3 (dev) compiler as
  `build/rattle`. That is enough to check proofs, and it skips the two O3 rebuilds.
- `bootstrap-finish.sh` then builds stages 4 and 5. They must match byte for byte, and the
  script prints the result's SHA-256 beside the community build's (docs/TOOLCHAIN.md).

On the shared build host they ran as:

    JOBS=6 CARGO_BUILD_JOBS=8 nice -n 19 ionice -c3 taskset -c 24-31 bash ./bootstrap-dev.sh

and then `bootstrap-finish.sh` with the same prefix. Together they took 2 hours 12 minutes, and
the stage 5 compiler's SHA-256 matched the community build's.
