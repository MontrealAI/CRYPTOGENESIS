#!/bin/sh
# Run only from a reviewed checkout of this public repository on Linux/amd64.
set -eu
cd "$(git rev-parse --show-toplevel)"
path=research/genesis_test/constitutional_testnet
rev=$(git rev-parse --verify HEAD)
test -z "$(git status --porcelain -- "$path")" || { echo 'Use a clean committed qualification directory.' >&2; exit 1; }
image=$(docker build -q --platform linux/amd64 --build-arg "REVISION=$rev" - < "$path/Dockerfile.recovery")
test "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")" = "$rev"
if [ -n "${TEST_IMAGE_RECORD:-}" ]; then
    (set -C; printf '%s\n' "$image" > "$TEST_IMAGE_RECORD")
fi
echo "TEST only: $rev $image" >&2
exec docker run --rm --init --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,nodev,mode=1777 \
    --shm-size=512m "$image"
