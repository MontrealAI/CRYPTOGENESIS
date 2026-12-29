#!/usr/bin/env bash
# Run from a clean checkout. No host signer, cloud client or network configuration.
set -euo pipefail
umask 077
q=research/genesis_test/constitutional_testnet
kit=research/genesis_test/constitutional_experiment/newnet
scratch=$(mktemp -d)
id=ctest-$(python3 -IB -c 'import secrets; print(secrets.token_hex(8))')
python3 -B "$q/build_installed.py" "$scratch/wheels"
mkdir "$scratch/context"
cp "$kit"/*.py "$kit"/{Dockerfile,compose.yaml} "$scratch"/wheels/*.whl "$scratch/context/"
cp -r "$q/compute" "$scratch/context/compute"
cd "$scratch/context"
compose() { docker compose -p "$id" "$@"; }
# Only the container volumes and image of this randomly named exercise.
cleanup_experiment() {
    compose down --volumes
    docker image rm "$id-test-node:rc9"
}
compose config --quiet
compose build node1
trap cleanup_experiment EXIT
reader() {
    docker run --rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges \
        --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777 --entrypoint /opt/runtime/bin/python3 \
        "${mounts[@]}" "$id-test-node:rc9" -B -s -m "$@"
}
mounts=()
reader unittest newnet.test_mandate newnet.test_profile
for pass in initial restart; do
    compose up --no-build --pull never --abort-on-container-failure
    for seat in node1 node2 node3 node4; do
        container=$(compose ps -aq "$seat")
        test "$(docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$container")" = 'exited 0'
        d="$scratch/$pass-$seat"
        mkdir "$d"
        docker cp "$container:/exchange/genesis.json" "$d/genesis.json"
        docker cp "$container:/exchange/witness-12" "$d/witness-12"
        for record in genesis.json witness-12; do
            cmp "$scratch/initial-node1/$record" "$d/$record"
        done
    done
done
# Replay only public consensus files, without the signers, their volumes or any network.
d="$scratch/reader"
mkdir "$d"
container=$(compose ps -aq node2)
docker cp "$container:/exchange/genesis.json" "$d/genesis.json"
for height in {1..12}; do
    for prefix in block witness; do
        docker cp "$container:/exchange/$prefix-$height" "$d/$prefix-$height"
    done
done
chmod 755 "$d"
chmod 444 "$d"/*
mounts=(--mount "type=bind,src=$d,dst=/records,readonly")
reference="$scratch/initial-node4"
reader newnet.check_reader /records "$(sha256sum "$reference/genesis.json" | cut -d' ' -f1)" \
    "$(sha256sum "$reference/witness-12" | cut -d' ' -f1)" > "$scratch/readback.json"
python3 -IB -c 'import json,sys
x=json.load(open(sys.argv[1]))
assert x["head"]["height"]==12 and x["live_opening"]=="HOLD"
print("Conformant isolated TEST history",x["genesis_sha256"],x["checkpoint_sha256"],len(x["receipts"]))' "$scratch/readback.json"
