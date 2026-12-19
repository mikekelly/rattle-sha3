# Toolchain and sandbox

## The compiler

Anthropic publishes no Rattle binaries. The repository has no releases or tags, and its
`BUILD.bazel` mentions a download that doesn't exist. Rattle's README says building from source
(`rattle/bootstrap.sh`) takes four to six hours on 12 cores. Here it took 2 hours 12 minutes on
8 cores at the lowest priority.

The proofs were checked with a community build: `bin/rattle` from
[mikamika06/rattleup](https://github.com/mikamika06/rattleup), release `rattle-3237c1496`. A
build from source on this host then produced a byte-identical compiler, so the proof results are
those of Rattle's own source.

| | |
|---|---|
| Upstream | anthropics/rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, the same commit as `../rattle` |
| Archive | `rattle-x86_64-linux.tar.zst`, SHA-256 `71fce15c5c67b74e81a5236d9e5d1a3018adb6ad7244cd82bafa6cd810b3d78f`, which matched the published value |
| `bin/rattle` | SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, which matched the published value |
| Used | `bin/rattle` only, as `../rattle/rattle/build/rattle`. Not the archive's stored proof results, which Rattle's README warns against trusting. The standard library's proofs were checked again here. |

One person published it, not from CI. So it was checked against a build from source.

- **Reproducible build.** Rattle's bootstrap is designed to be reproducible: stages 4 and 5 must
  match byte for byte. Here, the scripts in `tools/rattle-bootstrap/` ran `bootstrap.sh`'s steps.
  - Stage 0 started at 20:10 on 19 December 2026, beginning with AnTT built by `cargo`, and no
    Rattle binary.
  - Stages 4 and 5 were equal at 22:22.
- **Same hash.** The result is `../rattle/rattle/build/rattle`, SHA-256
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, the same as the community
  `bin/rattle`. The log is `../rattle/logs/bootstrap-finish.log`.
- **Nothing to re-run.** The binary is the same file, so re-running the proofs with it would give
  the same results.
- **The sandbox is now optional.** `../rattle/rattle/build/rattle` is the source-built compiler,
  so builds can also run on the host. The VM below is still how the results here were produced.

AnTT for the twin's KATs (`fips202/kats`) was built from source here, by stage 0 of that
bootstrap (`../rattle/rattle/build/cargo/release/antt`).

## The sandbox

The community compiler runs only inside a KVM virtual machine, `rattle-vm`, under LXD:

- **No network card.** Bazel's dependencies were fetched on the host (`bazel fetch` and
  `bazel vendor` on this module) and copied in. The VM's gcc came from `.deb` files downloaded
  on the host.
- **No shared folders.** `tools/vm.sh` copies this tree in one way, leaving out `.git`, and only
  stdout and stderr come back. Nothing the VM writes reaches the host's files.
- **Its own kernel**, so the code it runs cannot reach the host's credentials, CI runners or
  network without escaping the hypervisor.
- **Small:** 8 vCPUs pinned to host cores 16 to 23, 16 GiB of memory, an 80 GiB disk, and the
  QEMU process at the lowest priority (`nice` 19), since the host also runs CI.
- LXD has a storage pool and no managed network. Its Bazel settings are in the VM's
  `~/code/rattle-crypto/user.bazelrc` (`--repository_cache` and `--vendor_dir`), outside this
  repository.

To recreate it: install the LXD snap, run `lxd init` with a storage pool only, and run
`lxc launch ubuntu:26.04 rattle-vm --vm -c limits.cpu=16-23 -c limits.memory=16GiB -d root,size=80GiB`.
Then copy in `git archive` of `../rattle`, Bazel 9.3.1, gcc, the vendored dependencies and
`bin/rattle`, as described above.
