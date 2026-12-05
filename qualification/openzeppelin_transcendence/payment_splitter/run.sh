#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 6 ]; then
    printf 'Usage: %s RC9_CHECKOUT RESEARCH_CHECKOUT RELEASE_WHEEL GETH PYTHON OUTPUT\n' "$0" >&2
    exit 2
fi
rc9=$(realpath "$1")
research=$(realpath "$2")
wheel=$(realpath "$3")
geth=$(realpath "$4")
python=$(realpath -s "$5")
out=$(realpath -m "$6")
harness=$(CDPATH= cd -- "$(dirname "$0")" && pwd)

test "$(git -C "$rc9" rev-parse HEAD)" = 055de3aea48d240a2f9cda152abfc3b7a31acbed
test "$(git -C "$research" rev-parse HEAD)" = d06f4da7b86c3d790c4906722da629f8c73a7cd5
test "$(sha256sum "$wheel" | cut -d ' ' -f1)" = 63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2
test "$(sha256sum "$geth" | cut -d ' ' -f1)" = 0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2
mkdir -m 700 "$out"

git -C "$rc9" show HEAD:qualification/prague/build.cjs > "$out/build.cjs"
mkdir "$out/solidity-toolchain"
for name in package.json package-lock.json; do
    git -C "$rc9" show "HEAD:qualification/prague/toolchain/$name" > "$out/solidity-toolchain/$name"
done
npm ci --ignore-scripts --prefix "$out/solidity-toolchain"
node "$out/build.cjs" "$out/solidity-toolchain/node_modules" splitter
git -C "$rc9" show HEAD:qualification/prague/payment-splitter-solidity.json > "$out/rc9-payment-splitter.json"
cmp "$out/rc9-payment-splitter.json" "$out/payment-splitter-solidity.json"
"$python" -m pip --disable-pip-version-check install --no-index --no-deps --target "$out/installed" "$wheel"

compare() {
    "$python" -I "$harness/compare.py" "$1" --output "$out" --installed "$out/installed" --geth "$geth" --research "$research"
}

restore() {
    local prefix=$1
    local live=$2
    "$geth" --dev --datadir "$out/$live" dumpgenesis > "$out/$prefix-genesis.json" 2> "$out/$prefix-genesis.log"
    "$geth" --datadir "$out/$live" --override.genesis "$out/$prefix-genesis.json" export "$out/$prefix-public-history.rlp" > "$out/$prefix-export.log" 2>&1
    "$geth" --datadir "$out/$prefix-keyless-data" init "$out/$prefix-genesis.json" > "$out/$prefix-restore-init.log" 2>&1
    "$geth" --datadir "$out/$prefix-keyless-data" --override.genesis "$out/$prefix-genesis.json" import "$out/$prefix-public-history.rlp" > "$out/$prefix-restore-import.log" 2>&1
    "$python" -I "$harness/restore_geth.py" "$prefix" --output "$out" --geth "$geth"
}

compare native
compare native_replay
compare geth
restore geth geth-dev-data
compare geth_prague
restore geth-prague geth-prague-dev-data-retry
compare compare
