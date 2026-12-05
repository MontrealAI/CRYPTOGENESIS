#!/usr/bin/env bash
# Restore the signed public history into an empty store without any signing keys.
set -euo pipefail
umask 077
assets=$(realpath "${1:?verified reference assets}")
evidence=$(realpath "${2:?public evidence directory}")
restored=$(realpath -m "${3:?new restoration directory}")
here=$(cd "$(dirname "$0")" && pwd)
geth="$assets/bin/geth"
build="$assets/build/standard-output.json"
dependencies="$assets/deps/node_modules"
printf '%s  %s\n' \
    0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2 "$geth" \
    f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c "$build" | sha256sum -c --status
(cd "$evidence" && sha256sum -c SHA256SUMS)
jq -e '.version == "6.17.0"' "$dependencies/ethers/package.json" >/dev/null
mkdir "$restored" "$restored/store"
genesis="$evidence/genesis.json"
"$geth" --datadir "$restored/store" init "$genesis" > "$restored/init.log" 2>&1
"$geth" --datadir "$restored/store" --override.genesis "$genesis" import "$evidence/signed-blocks.rlp" > "$restored/import.log" 2>&1
port=$(python - <<'PY'
import socket
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    print(listener.getsockname()[1])
PY
)
"$geth" --datadir "$restored/store" --override.genesis "$genesis" --ipcdisable --nodiscover --maxpeers 0 --port 0 \
    --http --http.addr 127.0.0.1 --http.port "$port" --http.api eth,net,web3 \
    --authrpc.addr 127.0.0.1 --authrpc.port 0 > "$restored/geth.log" 2>&1 &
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
node "$here/verify-restored.mjs" "$dependencies/ethers" "$endpoint" "$build" "$evidence" > "$restored/readback.json"
