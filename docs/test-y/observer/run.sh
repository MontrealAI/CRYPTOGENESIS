#!/usr/bin/env bash
# Mount just the detached history. Never pass a live node or wallet directory.
set -euo pipefail
if [[ $# -lt 2 || ! $1 =~ ^sha256:[0-9a-f]{64}$ ]]; then
    echo 'usage: bash run.sh sha256:IMAGE_ID HISTORY [observer options]' >&2
    exit 2
fi
image=$1
if [[ -L "$2" || ! ( -d "$2" || -f "$2" ) ]]; then
    echo 'Expected a local public history directory or the H15 ZIP' >&2
    exit 2
fi
history=$(realpath -e -- "$2")
if [[ "$history" == / || "$history" == *[,\"]* || "$history" == *$'\n'* ]]; then
    echo 'Expected a dedicated public history path without commas, quotes or newlines' >&2
    exit 2
fi
shift 2
exec docker run --platform=linux/amd64 --rm --pull never --read-only --network none \
    --cap-drop ALL --security-opt no-new-privileges \
    --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777 \
    --mount "type=bind,src=$history,dst=/records,readonly" "$image" /records "$@"
