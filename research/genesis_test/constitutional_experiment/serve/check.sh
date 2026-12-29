#!/usr/bin/env bash
# Disposable by default. No production storage, host ports or AWS credentials.
set -euo pipefail
umask 077
q=research/genesis_test/constitutional_testnet
kit="$PWD/research/genesis_test/constitutional_experiment"
if [[ $# == 0 ]]; then
    scratch=$(mktemp -d)
    retain=0
elif [[ $# == 2 && $1 == --new-private-test && $2 == /* && ! -L $2 && -d $(dirname "$2") ]]; then
    # The caller explicitly requests a distinct, private TEST network.
    # Never reuse a directory and never tear down this project automatically.
    mkdir -m 700 -- "$2"
    scratch=$(realpath "$2")
    retain=1
else
    echo 'Expected no arguments or --new-private-test /absent/absolute/directory' >&2
    exit 2
fi
id=private-test-$(python3 -IB -c 'import secrets; print(secrets.token_hex(12))')
printf '%s\n' "$id" > "$scratch/project"
python3 -B "$q/build_installed.py" "$scratch/wheels"
python3 -IB "$kit/serve/stage.py" "$kit/newnet" "$scratch/context"
cp "$scratch"/wheels/*.whl "$scratch/context/"
cp -r "$q/compute" "$scratch/context/compute"
cd "$scratch/context"
private_compose() { docker compose -p "$id" -f compose.yaml -f private.yaml "$@"; }
check_nodes() {
    for seat in "$@"; do
        container=$(private_compose ps -aq "$seat")
        test "$(docker inspect --format '{{.State.Running}} {{.RestartCount}}' "$container")" = 'true 0' ||
            { echo "Unexpected termination of $seat"; return 1; }
    done
}
cleanup_experiment() {
    status=$?
    if [ "$status" != 0 ]; then private_compose logs --tail=25 node1 node2 node3 node4 || true; fi
    private_compose --profile client down --volumes
    docker image rm "$id-test-node:rc9"
}
private_compose --profile client config --format json | python3 -IB "$kit/serve/check_private_config.py"
existing=$(docker volume ls -q --filter "name=^${id}_")
test -z "$existing"
private_compose build node1
if [[ $retain == 0 ]]; then trap cleanup_experiment EXIT; fi
private_compose --profile client create --no-build --pull never
for seat in node1 node2 node3 node4; do
    docker inspect --type container --format '{{.Id}}' "$(private_compose ps -aq "$seat")" > "$scratch/container-$seat"
done
docker image inspect --format '{{.Id}}' "$id-test-node:rc9" > "$scratch/image"
offline() {
    docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777 --entrypoint /opt/runtime/bin/python3 \
        "${mounts[@]}" "$id-test-node:rc9" -B -s "$@"
}
mounts=()
offline -m unittest newnet.test_admission newnet.test_mandate newnet.test_profile
mounts=(-v "${id}_walletdata:/wallet" -v "${id}_walletwrapping:/wrapping" -v "${id}_ownerconfig:/config")
offline -m newnet.client bootstrap
mounts=(-v "${id}_ownerconfig:/var/lib/sovereign:ro" -v "${id}_serverconfig:/var/lib/wrapping"
        -v "${id}_walletconfig:/exchange")
offline -m newnet.fixture tls /var/lib/sovereign /var/lib/wrapping /exchange
seats=(node1 node2 node3 node4)
for n in 1 2 3 4; do
    mounts=(-v "${id}_ownerconfig:/config:ro" -v "${id}_wrapping$n:/var/lib/wrapping")
    offline -m newnet.fixture provision "node$n"
done
wait_witness() {
    height=$1
    shift
    check_nodes "$@"
    for name in "$@"; do
        until private_compose exec -T "$name" test -f "/var/lib/sovereign/witness-$height"; do
            check_nodes "$@"
            sleep 2
        done
    done
}
ready() {
    until private_compose exec -T node1 /opt/runtime/bin/python3 -IB -c \
        'import socket,ssl
ctx = ssl.create_default_context(cafile="/config/server.crt")
with ctx.wrap_socket(socket.create_connection(("node1",8443),2),server_hostname="node1") as sock:
    sock.sendall(b"GET /head.json HTTP/1.0\r\nHost: node1\r\n\r\n")
    assert b"200" in sock.makefile("rb").readline()' 2>/dev/null; do
        check_nodes "${seats[@]}"
        sleep 2
    done
    private_compose run --rm --no-deps -T --entrypoint /opt/runtime/bin/python3 wallet \
        -B -s -m newnet.fixture pages "$pin"
}
wallet() { private_compose run --rm --no-deps -T wallet "$@" --genesis "$pin"; }
private_control() { bash "$kit/serve/control.sh" "$scratch" "$@"; }
if [[ $retain == 1 ]]; then trap 'private_control stop' EXIT; fi
private_compose start "${seats[@]}"
wait_witness 12 "${seats[@]}"
pin=$(private_compose exec -T node4 sha256sum /var/lib/sovereign/genesis.json | cut -d' ' -f1)
ready
printf '%s\n' "$pin" > "$scratch/origin"
private_control status
if [[ $retain == 1 ]]; then
    trap - EXIT
    printf 'Private TEST only. Keep this project and its stores.\n%s\nGenesis SHA-256 %s\n' "$id" "$pin"
    exit 0
fi
private_compose stop node3
wallet send --amount 250 --lose-response > "$scratch/pending"
wait_witness 13 node1 node2 node4
private_control stop
private_control resume
ready
private_control reconcile > "$scratch/first"
wait_witness 13 "${seats[@]}"
private_control pay 700 > "$scratch/second"
wait_witness 14 "${seats[@]}"
wallet reconcile > "$scratch/returning"
cmp "$scratch/second" "$scratch/returning"
python3 -IB - "$scratch" <<'PY'
import json, sys
from pathlib import Path
p, a, b = (json.loads((Path(sys.argv[1])/f).read_bytes()) for f in ("pending","first","second"))
assert p == {"id": a["id"], "status":"PENDING"} and a["id"] != b["id"]
for x, h, amount, balance in ((a,13,250,9741),(b,14,700,9032)):
    assert x["status"] == "FINALIZED" and x["height"] == x["verified_tip"]["height"] == h
    assert x["verified_tip"]["tip"] == x["block"]
    assert x["balance_atoms"] == balance and x["amount"] == amount and x["fee"] == 9
    print("Verified TEST-only receipt", h, x["id"], balance)
PY
for seat in "${seats[@]}"; do
    private_compose exec -T "$seat" sha256sum /var/lib/sovereign/{genesis.json,block-13,witness-13,block-14,witness-14} > "$scratch/$seat"
    cmp "$scratch/node1" "$scratch/$seat"
done
cat "$scratch/node4"
# No network or participant volumes. Replay from the recovered peer, pinned by another seat.
mounts=(-v "${id}_public3:/records:ro")
offline -c 'import sys
from pathlib import Path
from newnet.continuity import replay
ledger=replay(Path("/records"), sys.argv[1])
assert ledger.height == 14 and ledger.state["accounts"]["visitor"]["balance"] == 9032
print("Recovered H14 and conserved TEST",ledger.genesis["name"],ledger.tip)' "$pin"
check_nodes "${seats[@]}"
