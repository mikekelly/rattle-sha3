# Toolchain and sandbox

## The compiler

Anthropic publishes no Rattle binaries. The repository has no releases or tags, and its
`BUILD.bazel` mentions a download that doesn't exist. Building from source
(`rattle/bootstrap.sh`) takes four to six hours on 12 cores, and longer on a shared host.

The verdicts here come from a community build: `bin/rattle` from
[mikamika06/rattleup](https://github.com/mikamika06/rattleup), release `rattle-3237c1496`.

| | |
|---|---|
| Upstream | anthropics/rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`, the same commit as `../rattle` |
| Archive | `rattle-x86_64-linux.tar.zst`, SHA-256 `71fce15c5c67b74e81a5236d9e5d1a3018adb6ad7244cd82bafa6cd810b3d78f`, which matched the published value |
| `bin/rattle` | SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, which matched the published value |
| Used | `bin/rattle` only, as `../rattle/rattle/build/rattle`. Not the archive's stored proof results, which Rattle's README warns against trusting. The standard library's proofs were checked again here. |

One person published it, not from CI. Rattle's bootstrap is reproducible: stages 4 and 5 must
match byte for byte. So a build from source with
`./bootstrap.sh` should give the same hash. A build is running on this host to check that, with the scripts in
`tools/rattle-bootstrap/`; its log is `../rattle/logs/bootstrap-finish.log`.
**Until the hashes match, treat these verdicts as provisional.** Re-run the build with the
locally bootstrapped compiler to confirm them.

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
