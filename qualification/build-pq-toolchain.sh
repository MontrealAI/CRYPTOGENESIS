#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf '%s\n' 'Usage: sh qualification/build-pq-toolchain.sh IMAGE_ID_FILE' >&2
    exit 2
fi

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
case "$(uname -sm)" in
    'Linux x86_64') platform=linux/amd64 ;;
    'Linux aarch64') platform=linux/arm64 ;;
    *) printf '%s\n' 'The reserve toolchain requires native Linux x86-64 or Arm64.' >&2; exit 2 ;;
esac
context=$(mktemp -d)
trap 'rm -rf -- "$context"' EXIT
trap 'exit 1' HUP INT TERM
cp "$root/qualification/pq-toolchain.Dockerfile" "$context/Dockerfile"
cp "$root/cryptogenesis/sovereign_pq_process.py" "$context/entry.py"
cp "$root/qualification/verify_toolchain_openssl.py" "$context/verify_toolchain_openssl.py"
docker buildx build --load --platform="$platform" --iidfile "$1" "$context"
