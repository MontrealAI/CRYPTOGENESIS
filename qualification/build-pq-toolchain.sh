#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf '%s\n' 'Usage: sh qualification/build-pq-toolchain.sh IMAGE_ID_FILE' >&2
    exit 2
fi

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
context=$(mktemp -d)
trap 'rm -rf -- "$context"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root/qualification/pq-toolchain.Dockerfile" "$context/Dockerfile"
cp "$root/cryptogenesis/sovereign_pq_process.py" "$context/entry.py"
docker buildx build --load --platform=linux/amd64 --iidfile "$1" "$context"
