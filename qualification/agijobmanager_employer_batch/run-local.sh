#!/usr/bin/env bash
# Only the exact public application build and a newly created local development chain are used.
set -euo pipefail
umask 077
assets=$(realpath "${1:?verified reference assets}")
campaign=$(realpath -m "${2:?new campaign directory}")
here=$(cd "$(dirname "$0")" && pwd)
geth="$assets/bin/geth"
solc="$assets/bin/solc"
build="$assets/build/standard-output.json"
dependencies="$assets/deps/node_modules"
printf '%s  %s\n' \
    0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2 "$geth" \
    5de843c2c93563cc66425c99a4fb13fdbf32b4c4ae07469480faaf126e14404a "$solc" \
    39cb338237716ab47f998b199abe26623f2f787049976dbffb94de4729dc0e9a "$assets/build/standard-input.json" \
    f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c "$build" | sha256sum -c --status
jq -e '.version == "4.9.6"' "$dependencies/@openzeppelin/contracts/package.json" >/dev/null
jq -e '.version == "6.17.0"' "$dependencies/ethers/package.json" >/dev/null
mkdir "$campaign"
mkdir "$campaign/public" "$campaign/dev"
python - "$assets/build/standard-input.json" "$here/ValuelessEmployerBatch.sol" "$campaign/public" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

frozen, wrapper, directory = map(Path, sys.argv[1:])
settings = json.loads(frozen.read_bytes())["settings"]
source = wrapper.read_text()
data = {"language": "Solidity", "settings": settings, "sources": {wrapper.name: {"content": source}}}
(directory / "wrapper-input.json").write_text(json.dumps(data, sort_keys=True) + "\n")
scope = {"sizes": [1, 3, 6], "max_spec_bytes": 96, "max_details_bytes": 128, "chain_id": 1337, "fork": "Prague",
         "comparison": ["direct EOA individual calls", "same wrapper individual calls", "same wrapper grouped calls"],
         "accepted_observation": "Every Job retains its terms; exact cancellation, zero allowances, liabilities and escrow; assigned Job's settlement, NFT and bond reconcile.",
         "repeated_comparison": "Five successive six-Job cycles on each arm's original Manager against direct and grouped calls, including one-time helper deployment.",
         "required_limits": {"call_gas": 2_000_000, "inputs_bytes": 49_152, "state_reads": 512, "net_slot_writes": 256},
         "wrapper_sha256": hashlib.sha256(wrapper.read_bytes()).hexdigest()}
(directory / "plan.json").write_text(json.dumps(scope, sort_keys=True, indent=2) + "\n")
PY
"$solc" --standard-json --base-path "$here" --include-path "$dependencies" \
    < "$campaign/public/wrapper-input.json" > "$campaign/public/wrapper-build.json"
jq -e '(.errors // []) | all(.severity != "error")' "$campaign/public/wrapper-build.json" > /dev/null

"$geth" --dev dumpgenesis > "$campaign/default-genesis.json" 2> "$campaign/template.log"
password_file=$(mktemp "$campaign/faucet-password.XXXXXXXX")
printf '\n' > "$password_file"
faucet=$("$geth" --datadir "$campaign/dev" account new --password "$password_file" 2> "$campaign/faucet.log" |
    sed -n 's/^Public address of the key: *0x\([0-9A-Fa-f]*\)$/\1/p' | tr '[:upper:]' '[:lower:]')
rm -f "$password_file"
test "${#faucet}" -eq 40
jq --arg faucet "$faucet" 'del(.config.osakaTime,.config.bogotaTime,.config.amsterdamTime) |
    select(.config.pragueTime == 0 and .config.chainId == 1337) |
    .alloc[$faucet] = {"balance":"0x10000000000000000000000000"} | .gasLimit = "0x1c9c380"' \
    "$campaign/default-genesis.json" > "$campaign/public/genesis.json"
test -s "$campaign/public/genesis.json"
"$geth" --datadir "$campaign/dev" init "$campaign/public/genesis.json" > "$campaign/init.log" 2>&1
port=$(python - <<'PY'
import socket
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    print(listener.getsockname()[1])
PY
)
"$geth" --datadir "$campaign/dev" --ipcdisable --nodiscover --maxpeers 0 --port 0 --netrestrict 127.0.0.0/8 \
    --http --http.addr 127.0.0.1 --http.port "$port" --http.api eth,net,web3,debug \
    --authrpc.addr 127.0.0.1 --authrpc.port 0 --dev --dev.gaslimit 30000000 > "$campaign/geth.log" 2>&1 &
pid=$!
stop() {
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
}
trap stop EXIT
endpoint="http://127.0.0.1:$port"
for ((try=0; try<60; try++)); do
    kill -0 "$pid"
    if curl --noproxy '*' -fsS --max-time 1 "$endpoint" -H 'Content-Type: application/json' \
        --data '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}' 2>/dev/null |
        jq -e '.result == "0x539"' >/dev/null; then
        break
    fi
    sleep 0.2
done
node "$here/measure.mjs" "$dependencies/ethers" "$endpoint" "$build" "$campaign/public/wrapper-build.json" \
    "$campaign/public/receipt.json"
stop
trap - EXIT
"$geth" --datadir "$campaign/dev" export "$campaign/public/signed-blocks.rlp" > "$campaign/export.log" 2>&1
test -s "$campaign/public/signed-blocks.rlp"
( cd "$campaign/public" && sha256sum genesis.json plan.json receipt.json signed-blocks.rlp wrapper-{input,build}.json > SHA256SUMS )
