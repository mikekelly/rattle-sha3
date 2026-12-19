#!/bin/bash
# Stages 4 and 5 of bootstrap.sh, after bootstrap-dev.sh has built stage 3: two O3 builds that
# must match byte for byte. Its sha256 is then compared with the community build's.
set -euo pipefail
cd "$(dirname "$0")"
source bootstrap/steps.sh
export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache
rm -rf build/stage{4,5}
mkdir -p build/stage{4,5}
for stage in 4 5; do
  echo "Stage $stage $(date -Is)"
  optimize build/stage$((stage - 1))/rattle build/stage$stage -O3 --profile compiler/cli/rattle/profile.txt
  link build/stage$((stage - 1))/rattle build/stage$stage rattle --image $image
done
diff --recursive --brief build/stage4 build/stage5
install build/stage5/rattle build/rattle
echo "Stages 4 and 5 are equal. $(date -Is)"
sha256sum build/rattle
echo "community build: f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
