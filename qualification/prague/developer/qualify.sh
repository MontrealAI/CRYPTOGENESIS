#!/usr/bin/env bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
cd "$repo/qualification/prague/developer"
run=$(mktemp -d)
echo "TEST evidence $run"
export PYTHONPATH="$repo"
unset HARDHAT_NETWORK TEST_RPC
export CHROMIUM="${CHROMIUM:-$(command -v chromium)}"
test -x "$CHROMIUM"
export LIBCRYPTO="${LIBCRYPTO:-/lib/x86_64-linux-gnu/libcrypto.so.3}"
sha256sum -c <<CHECK
31ae96be318b20597be78e65a22b01d6b40b1cfc38b13b4157bef3d07e2b37c7  $(command -v forge)
254b7c0c2c46286b25dc9dc071c08b36b9e9c3f886125e0389b2ce2c08cd232c  $(command -v cast)
9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2  $(command -v anvil)
f3e987dc6ecebd4bd350c48edcbc320b46cf9e3109bd3fc3d88f1acaf4c428f7  $(command -v solc)
CHECK
git rev-parse HEAD > "$run/revision.txt"
npm ci --ignore-scripts --no-audit --no-fund
node_modules/.bin/hardhat compile --force
forge build --force --use "$(command -v solc)" --offline
python -m qualification.prague.developer.run "$run/native" --library "$LIBCRYPTO" --solc "$(command -v solc)" "$@"
cp "$run/native/head.json" "$run/pin.json"
python -m qualification.prague.developer.verify "$run/native" "$run/pin.json" > "$run/replayed.json"
python -m qualification.prague.developer.controls "$run/native" "$run/pin.json" > "$run/controls.json"
node reference.cjs "$run/replayed.json" | tee "$run/reference.json"
