#!/bin/bash
# Local copy of bootstrap.sh that stops after stage 3 (a dev-built full compiler).
# Stages 4-5 only rebuild the compiler at O3 and check byte-for-byte reproducibility;
# the rattle-crypto pilot does not need them.
set -euo pipefail
cd "$(dirname "$0")"
source bootstrap/steps.sh
rm -rf build/stage{1..5}
rm -f build/rattle
mkdir -p build/stage{1..3}
export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache
echo "Stage 0 $(date -Is)"
build_antt
generate_sources
bootstrap/mounts/generate.sh
echo "Stage 1 $(date -Is)"
compile_with_antt build/stage1/bootstrap
echo "Stage 2 $(date -Is)"
compile_with_prover build/stage1/bootstrap build/stage2
build_image
link build/stage1/bootstrap build/stage2 rattle --image $image
echo "Stage 3 $(date -Is)"
optimize build/stage2/rattle build/stage3
link build/stage2/rattle build/stage3 rattle --image $image
install build/stage3/rattle build/rattle
echo "Done $(date -Is): build/rattle is the stage 3 (dev) compiler"
