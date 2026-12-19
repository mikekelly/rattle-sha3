#!/bin/bash
# Runs a command in the offline KVM sandbox (the LXD VM "rattle-vm") after copying
# this working tree into it, one way. Only stdout and stderr come back.
#
#   tools/vm.sh bazel build //sha3
#   tools/vm.sh 'bazel run //sha3:sha3.dev 2>&1 | grep -E "^error|^    goal"'
#
# Why a VM: the compiler in it is an unofficial prebuilt (see docs/TOOLCHAIN.md), so it
# runs with no network card, no access to the host's files, and its own kernel.
set -euo pipefail
vm=${RATTLE_VM:-rattle-vm}
root=$(cd "$(dirname "$0")/.." && pwd)

# The VM is stopped when idle, to free the shared host's memory.
if ! lxc info "$vm" | grep -q "^Status: RUNNING"; then
  lxc start "$vm"
  for _ in $(seq 60); do lxc exec "$vm" -- true 2>/dev/null && break; sleep 2; done
  qemu=$(pgrep -f "qemu-system-x86_64.*-name $vm" | head -1)
  [ -z "$qemu" ] || for t in /proc/$qemu/task/*; do sudo -n renice -n 19 -p "${t##*/}" >/dev/null 2>&1 || true; done
fi

tar -C "$root" --exclude=.git --exclude=user.bazelrc --exclude='./bazel-*' -cf - . |
  lxc exec "$vm" --user 1000 --group 1000 --env HOME=/home/ubuntu -- bash -c '
    set -e
    stage=$HOME/.sync/rattle-crypto
    rm -rf "$stage" && mkdir -p "$stage" "$HOME/code/rattle-crypto" && tar --warning=no-timestamp -xf - -C "$stage"
    rsync -a --checksum --delete --exclude=user.bazelrc --exclude="/bazel-*" "$stage/" "$HOME/code/rattle-crypto/"'

exec lxc exec "$vm" --user 1000 --group 1000 --cwd /home/ubuntu/code/rattle-crypto \
  --env HOME=/home/ubuntu --env PATH=/home/ubuntu/.local/bin:/usr/local/bin:/usr/bin:/bin \
  -- bash -c "$*"
