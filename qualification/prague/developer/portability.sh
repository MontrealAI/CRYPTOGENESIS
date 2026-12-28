#!/usr/bin/env bash
# Clean checkout, Linux x86-64, activated dedicated Python 3.12 virtual environment.
set -euo pipefail
cd "$(dirname "$0")/../../.."
: "${VIRTUAL_ENV:?Activate a fresh Python 3.12 venv}"
unset HARDHAT_NETWORK TEST_RPC TEST_STREAM
D=qualification/prague/developer
work=$(mktemp -d)
echo "TEST evidence $work"
echo "9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2  $(command -v anvil)" | sha256sum -c -
python -m pip install -r sovereign_compute/prague-requirements.txt
python -m pip install --only-binary=:all: --require-hashes -r "$D/stream-requirements.txt"
for path in "$D" "$D/markets"; do
  npm ci --ignore-scripts --no-fund --no-audit --prefix "$path"
done
(cd "$D" && node_modules/.bin/hardhat compile --force)
python -m unittest qualification.prague.developer.test_batch
node --test "$D/adapter.test.cjs"
for suite in oz markets; do
  options=()
  if [[ $suite == markets ]]; then options+=(--markets); fi
  python -m qualification.prague.developer.portability "$work/$suite" "${options[@]}"
  cp "$work/$suite/head.json" "$work/$suite-pin.json"
  sha256sum "$work/$suite-pin.json"
  python -m qualification.prague.developer.portability "$work/$suite" "${options[@]}" --pin "$work/$suite-pin.json" >"$work/$suite-replay.json"
  node "$D/reference.cjs" "$work/$suite-replay.json" >"$work/$suite-reference.json"
done
echo "PASS $work"
