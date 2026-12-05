#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 7 ]; then
    printf 'Usage: %s RC9_CHECKOUT RESEARCH_CHECKOUT RC9_WHEEL GETH PYTHON OZ_5_6_1_TGZ OUTPUT\n' "$0" >&2
    exit 2
fi
rc9=$(realpath "$1")
research=$(realpath "$2")
wheel=$(realpath "$3")
geth=$(realpath "$4")
python=$(realpath -s "$5")
oz=$(realpath "$6")
out=$(realpath -m "$7")
harness=$(CDPATH= cd -- "$(dirname "$0")" && pwd)

verify_sha() {
    test "$(sha256sum "$1" | cut -d ' ' -f1)" = "$2"
}

test "$(git -C "$rc9" rev-parse HEAD)" = 055de3aea48d240a2f9cda152abfc3b7a31acbed
test "$(git -C "$research" rev-parse HEAD)" = d06f4da7b86c3d790c4906722da629f8c73a7cd5
verify_sha "$wheel" 63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2
verify_sha "$geth" 0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2
verify_sha "$oz" bd202ef9a2fd09f6005edc18437b4d3090841d0f676c01c814ee9608581d2e63
"$python" -I - "$harness" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys

harness = Path(sys.argv[1])
checks = json.loads((harness.parent / 'vesting-wallet-closure.json').read_bytes())['sha256']
for name in ('build.cjs', 'compare.py', 'restore_geth.py'):
    if sha256((harness / name).read_bytes()).hexdigest() != checks[name]:
        raise SystemExit(f'VestingWallet helper differs from the archived hash: {name}')
PY

mkdir -m 700 "$out"
mkdir -p "$out/solidity-toolchain" "$out/modules/@openzeppelin/contracts"
for name in package.json package-lock.json; do
    git -C "$rc9" show "HEAD:qualification/prague/toolchain/$name" > "$out/solidity-toolchain/$name"
done
npm ci --ignore-scripts --prefer-offline --prefix "$out/solidity-toolchain"
ln -s "$out/solidity-toolchain/node_modules/solc" "$out/modules/solc"
tar -xzf "$oz" -C "$out/modules/@openzeppelin/contracts" --strip-components=1
verify_sha "$out/modules/@openzeppelin/contracts/finance/VestingWallet.sol" c795793ef77d7f0e4a42b8e20c6ddd2be510171b831b4959a36f02c479124001
cp "$harness/build.cjs" "$out/build.cjs"
node "$out/build.cjs" "$out/modules" splitter
verify_sha "$out/vesting-wallet-solidity.json" 249942ad8ee45e2587e46b7bb91e1187e1053b1ace3a24ffb06439b69522e3f9
"$python" -m pip --disable-pip-version-check install --no-index --no-deps --target "$out/installed" "$wheel"

compare() {
    "$python" -I "$harness/compare.py" "$1" --output "$out" --installed "$out/installed" --geth "$geth" --research "$research"
}

compare native
compare native_replay
"$geth" --dev dumpgenesis > "$out/geth-genesis.json" 2> "$out/geth-genesis.log"
compare geth_prague
live="$out/geth-prague-dev-data-retry"
restored="$out/geth-prague-keyless-data"
genesis="$out/geth-prague-genesis.json"
history="$out/geth-prague-public-history.rlp"
"$geth" --dev --datadir "$live" dumpgenesis > "$genesis" 2> "$out/geth-prague-genesis.log"
"$geth" --datadir "$live" --override.genesis "$genesis" export "$history" > "$out/geth-prague-export.log" 2>&1
"$geth" --datadir "$restored" init "$genesis" > "$out/geth-prague-restore-init.log" 2>&1
"$geth" --datadir "$restored" --override.genesis "$genesis" import "$history" > "$out/geth-prague-restore-import.log" 2>&1
"$python" -I "$harness/restore_geth.py" geth-prague --output "$out" --geth "$geth"
compare compare
