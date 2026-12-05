#!/bin/bash
# Run Geth Prague and restore its signed blocks without a signer database.
set -euo pipefail
lab=$1
geth=$lab/bin/geth
suite=$(cd "$(dirname "$0")" && pwd)
runner=$suite/geth_lane.mjs
build=$lab/build/standard-output.json
ethers=$lab/deps/node_modules/ethers
live=$lab/geth-verified-live
restored=$lab/geth-keyless-restore
genesis=$lab/geth-genesis.json
archive=$lab/geth-blocks.rlp
trusted_terminal=${3:-}
if [ -n "$trusted_terminal" ] && [ "${2:-}" != restore ]; then
    printf '%s\n' 'Provide the trusted terminal hash only with restore.' >&2
    exit 2
fi

cleanup() {
    if [ -n "${pid:-}" ]; then
        kill -TERM "$pid" 2>/dev/null || true
        wait "$pid" || true
        unset pid
    fi
    if [ -n "${password_file:-}" ]; then
        rm -f "$password_file"
        unset password_file
    fi
}
trap cleanup EXIT

start_node() {
    local name=$1 directory=$2 port=$3
    shift 3
    "$geth" "$@" --datadir "$directory" --ipcdisable --nodiscover --maxpeers 0 --port 0 \
        --http --http.addr 127.0.0.1 --http.port "$port" --http.api eth,net,web3 \
        --authrpc.addr 127.0.0.1 --authrpc.port 0 > "$lab/$name.log" 2>&1 &
    pid=$!
    local rpc='{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}'
    for ((attempt=0; attempt<80; attempt++)); do
        kill -0 "$pid" 2>/dev/null || return 1
        if curl --max-time 1 -sf "http://127.0.0.1:$port" -H 'Content-Type: application/json' \
            --data "$rpc" | jq -e '.result == "0x539"' >/dev/null; then
            return 0
        fi
        sleep 0.2
    done
    return 1
}

# To restore a retained public run, put geth-genesis.json, geth-blocks.rlp and
# geth-results.json in the lab and pass "restore" without a producer datadir.
test ! -e "$restored"
mkdir "$restored"
if [ "${2:-}" != restore ]; then
    test ! -e "$live"
    mkdir "$live"
    "$geth" --dev dumpgenesis > "$lab/default-template.json" 2> "$lab/template.log"
    password_file=$(mktemp "$lab/blank-pass.XXXXXXXX")
    chmod 600 "$password_file"
    printf '\n' > "$password_file"
    public_account=$("$geth" --datadir "$live" account new --password "$password_file" 2> "$lab/faucet.log" |
        sed -n 's/^Public address of the key: *0x\([0-9A-Fa-f]*\)$/\1/p' | tr '[:upper:]' '[:lower:]')
    rm -f "$password_file"
    unset password_file
    test "${#public_account}" = 40
    jq --arg faucet "$public_account" \
        'del(.config.osakaTime,.config.bogotaTime,.config.amsterdamTime) |
        .alloc[$faucet] = {"balance":"0x10000000000000000000000000"}' \
        "$lab/default-template.json" > "$lab/prague-genesis-input.json"
    "$geth" --datadir "$live" init "$lab/prague-genesis-input.json" > "$lab/prague-init.log" 2>&1
    start_node geth-execute "$live" 18564 --dev
    { time node "$runner" execute "$ethers" http://127.0.0.1:18564 "$build" "$lab/geth-results.json"; } \
        2> "$lab/geth-execute-time.log"
    cleanup

    "$geth" --dev --datadir "$live" dumpgenesis > "$genesis" 2> "$lab/geth-genesis.log"
    "$geth" --datadir "$live" --override.genesis "$genesis" export "$archive" > "$lab/geth-export.log" 2>&1
fi
{ time "$geth" --datadir "$restored" init "$genesis"; } > "$lab/restore-init.log" 2>&1
{ time "$geth" --datadir "$restored" --override.genesis "$genesis" import "$archive"; } > "$lab/restore-import.log" 2>&1
test -z "$(find "$restored/keystore" -type f -print -quit)"
start_node geth-restore "$restored" 18565 --override.genesis "$genesis"
{ time node "$runner" restore "$ethers" http://127.0.0.1:18565 "$build" "$lab/geth-restored.json" "$lab/geth-results.json"; } \
    2> "$lab/geth-restore-time.log"
if [ -n "$trusted_terminal" ]; then
    node "$suite/verify_geth_economics.mjs" "$ethers" http://127.0.0.1:18565 "$build" \
        "$lab/geth-results.json" "$trusted_terminal" > "$lab/geth-economic-history.json"
fi
du -b "$archive" "$genesis"
