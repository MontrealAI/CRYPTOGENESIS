#!/usr/bin/env bash
# Issue 72, isolated Osaka execution with the exact v1.20.2 opening.
set -euo pipefail
umask 077
assets=$(realpath "$1")
campaign=$(realpath -m "$2")
plan=$(realpath -m "$3")
count=$4
expected_plan=${SOVEREIGN_LAB_PLAN_SHA256:?set the prospectively recorded plan SHA-256}
here=$(cd "$(dirname "$0")" && pwd)
(
    cd "$here/../.."
    python - "$plan" "$count" "$expected_plan" <<'PYTHON'
from pathlib import Path
import sys

from qualification.agijobmanager_transcendence.plan import load_plan

plan, digest = load_plan(Path(sys.argv[1]))
if plan["population"] != int(sys.argv[2]) or digest != sys.argv[3]:
    raise SystemExit("local Geth workload differs from the prospectively pinned plan")
PYTHON
)
geth="$assets/bin/geth"
ethers="$assets/deps/node_modules/ethers"
build="$assets/build/standard-output.json"
expected_geth=0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2
expected_build=f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c
printf '%s  %s\n' "$expected_geth" "$geth" "$expected_build" "$build" | sha256sum -c --status
mkdir -p "$campaign"
exec 8>"$campaign/campaign.lock"
flock -n 8
live="$campaign/producer"
store="$campaign/reader"
public="$campaign/evidence"
mkdir -p "$public"
cache_flags=()
node_flags=()
if [ -s "$plan" ] && jq -e '.resource_envelope != null' "$plan" >/dev/null; then
    cache=$(jq -er '.resource_envelope.geth_cache_mib' "$plan")
    floor=$(jq -er '.resource_envelope.geth_minimum_free_disk_megabytes' "$plan")
    heap=$(jq -er '.resource_envelope.driver_heap_mib' "$plan")
    test "$cache" -eq 128
    test "$floor" -ge 3900
    test "$heap" -eq 320
    cache_flags=(--cache "$cache" --db.engine pebble --datadir.minfreedisk "$floor")
    node_flags=("--max-old-space-size=$heap")
fi
declare -a ports=()
mapfile -t ports < <(python - <<'PY'
from contextlib import ExitStack
import socket
with ExitStack() as s:
    for _ in range(2):
        sock = s.enter_context(socket.socket())
        sock.bind(('127.0.0.1', 0))
        print(sock.getsockname()[1])
PY
)

measure() {
    local destination=$1
    shift
    python - "$destination" "$@" <<'PYTHON'
import json
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns

before = monotonic_ns()
status = subprocess.run(sys.argv[2:]).returncode
use = resource.getrusage(resource.RUSAGE_CHILDREN)
Path(sys.argv[1]).write_text(json.dumps({
    'wall_nanoseconds': monotonic_ns() - before,
    'user_seconds': use.ru_utime,
    'system_seconds': use.ru_stime,
    'peak_rss_kib': use.ru_maxrss,
    'input_blocks': use.ru_inblock,
    'output_blocks': use.ru_oublock,
    'exit_status': status,
}, sort_keys=True) + '\n')
sys.exit(status)
PYTHON
}

stop_node() {
    if [ -n "${pid:-}" ]; then
        kill -TERM "$pid" 2>/dev/null || true
        wait "$pid"
        unset pid
    fi
}
trap stop_node EXIT
start_node() {
    local datadir=$1 port=$2 logfile=$3
    shift 3
    "$geth" "${cache_flags[@]}" --datadir "$datadir" --ipcdisable --nodiscover --maxpeers 0 --port 0 \
        --netrestrict 127.0.0.0/8 --http --http.addr 127.0.0.1 --http.port "$port" --http.api eth,net,web3 \
        --authrpc.addr 127.0.0.1 --authrpc.port 0 "$@" > "$campaign/$logfile" 2>&1 &
    pid=$!
    local rpc='{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}'
    for (( tries=0; tries<60; tries++ )); do
        kill -0 "$pid"
        if curl --noproxy '*' --max-time 1 -sf "http://127.0.0.1:$port" \
            -H 'Content-Type: application/json' --data "$rpc" | jq -e '.result == "0x539"' >/dev/null; then
            return
        fi
        sleep 0.2
    done
    return 1
}
port=${ports[0]}
endpoint="http://127.0.0.1:$port"
if [ ! -e "$public/opening.json" ]; then
    test ! -e "$live"
    mkdir "$live"
    "$geth" --dev dumpgenesis > "$campaign/default-template.json" 2> "$campaign/default-template.log"
    password_file=$(mktemp "$campaign/faucet-password.XXXXXXXX")
    printf '\n' > "$password_file"
    public_account=$("$geth" --datadir "$live" account new --password "$password_file" 2> "$campaign/faucet.log" |
        sed -n 's/^Public address of the key: *0x\([0-9A-Fa-f]*\)$/\1/p' | tr '[:upper:]' '[:lower:]')
    rm -f "$password_file"
    test "${#public_account}" -eq 40
    jq --arg faucet "$public_account" '
        del(.config.bogotaTime,.config.amsterdamTime) |
        select(.config.osakaTime == 0) |
        .alloc[$faucet] = {"balance":"0x10000000000000000000000000"} |
        .gasLimit = "0x1c9c380"' "$campaign/default-template.json" > "$public/genesis.json"
    test -s "$public/genesis.json"
    "$geth" "${cache_flags[@]}" --datadir "$live" init "$public/genesis.json" > "$campaign/genesis-init.log" 2>&1
    node - "$ethers" "$campaign/disposable-role-wallets.json" <<'JS'
const fs = require('node:fs');
const {Wallet} = require(process.argv[2]);
const roles = ['governor', 'employer', 'agent', 'reviewer1', 'reviewer2', 'reviewer3', 'recipient30', 'recipient10'];
const fixture = Object.fromEntries(roles.map(role => [role, Wallet.createRandom().privateKey]));
fs.writeFileSync(process.argv[3], JSON.stringify(fixture), {mode: 0o600, flag: 'wx'});
JS
    start_node "$live" "$port" opening-geth.log --dev --dev.gaslimit 30000000
    measure "$public/opening-resource.json" \
        node "$here/geth-opening.mjs" execute "$ethers" "$endpoint" "$build" \
        "$public/opening.json" "$campaign/disposable-role-wallets.json"
    stop_node
fi
runtime=()
if [ -n "${5:-}" ]; then
    closed_history=$(realpath "$5")
    test -s "$public/allowance-recovery-plan.json"
    previous=$live
    live="$campaign/proof-restored-producer"
    if [ ! -e "$live" ]; then
        mkdir "$live"
        measure "$public/producer-recovery-init-resource.json" \
            "$geth" --state.scheme=hash --datadir "$live" init "$public/genesis.json"
        measure "$public/producer-recovery-import-resource.json" \
            "$geth" --state.scheme=hash --gcmode=archive --datadir "$live" import "$closed_history"
        cp -p "$previous"/keystore/* "$live/keystore/"
    fi
    runtime=(--state.scheme=hash --gcmode=archive)
fi
start_node "$live" "$port" scaling-geth.log --dev --dev.period "${SOVEREIGN_GETH_DEV_PERIOD:-0}" --dev.gaslimit 30000000 "${runtime[@]}"
measure "$public/scaling-resource.json" \
    node "${node_flags[@]}" "$here/geth.mjs" apply "$ethers" "$endpoint" "$build" "$plan" "$campaign" "$count"
stop_node
terminal=$(jq -er '.terminal.height' "$public/receipt.json")
test ! -e "$public/history.rlp"
"$geth" "${cache_flags[@]}" "${runtime[@]}" --datadir "$live" export "$public/history.rlp" 0 "$terminal" > "$campaign/export.log" 2>&1
test ! -e "$store"
mkdir "$store"
measure "$public/restore-install-resource.json" \
    "$geth" "${cache_flags[@]}" --state.scheme=hash --datadir "$store" init "$public/genesis.json" > "$campaign/restore-init.log" 2>&1
measure "$public/restore-import-resource.json" \
    "$geth" "${cache_flags[@]}" --state.scheme=hash --gcmode=archive --datadir "$store" import "$public/history.rlp" > "$campaign/restore-import.log" 2>&1
test -z "$(find "$store/keystore" -type f -print -quit)"
port=${ports[1]}
start_node "$store" "$port" readback-geth.log --syncmode full --state.scheme=hash --gcmode=archive
measure "$public/restore-verify-resource.json" \
    node "${node_flags[@]}" "$here/geth.mjs" verify "$ethers" "http://127.0.0.1:$port" "$build" "$plan" "$campaign" "$count"
stop_node
( cd "$public" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS )
