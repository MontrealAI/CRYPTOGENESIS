#!/usr/bin/env bash
# Only the public, immutable continuity tar crosses the container boundary.
set -euo pipefail
case "${1:-}" in
  -h|--help) echo "Usage: bash $0 Community-00001-Continuity.tar"; exit 0 ;;
esac
[[ $# == 1 && -f $1 && ! -L $1 ]] || { echo "Expected one regular continuity tar file" >&2; exit 2; }
image=docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
docker pull --platform linux/amd64 "$image"
docker image inspect --format 'Base {{.Os}}/{{.Architecture}} {{.Id}}' "$image"
docker run --pull=never --platform linux/amd64 --rm -i --network none --read-only \
  --user 65532:65532 --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 128 --ulimit core=0 --tmpfs /tmp:rw,exec,nosuid,nodev,size=1g,mode=1777 \
  --env HOME=/tmp --env TMPDIR=/tmp --workdir /tmp "$image" bash -euc '
set -o pipefail
umask 077
test "$(id -u)" = 65532
test "$(uname -m)" = x86_64
test ! -w /usr
grep -Eq "^CapEff:[[:space:]]+0+$" /proc/self/status
grep -Eq "^NoNewPrivs:[[:space:]]+1$" /proc/self/status
test "$(ls /sys/class/net)" = lo
head -c 52592641 > kit.tar
echo "0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4  kit.tar" | sha256sum -c -
mkdir kit
cd kit
tar xf ../kit.tar --no-same-owner
test "$(cat SOURCE_TREE)" = 30e954130a20c80ba9749b4b975712ae657d8672
sha256sum --quiet -c SHA256SUMS
tar xf community-00001-TEST.tar --no-same-owner sovereign-validator-TEST.tar.gz adapters/trial_grants.py site/community
echo "a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz" | sha256sum -c -
tar xzf sovereign-validator-TEST.tar.gz --no-same-owner
export STOCK=$PWD/SOVEREIGN-Validator-TEST
(cd "$STOCK"; env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py 37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626)
q=$PWD/research/genesis_test
export GRANTS_DIR=$PWD/adapters READER_SITE_DIR=$PWD/site/community BASE_SOURCE_DIR=$PWD/legacy
export DYNAMIC_MODULE_DIR=$q/browser_return ADAPTER_DIR=$q/browser_visitor_service EDGE_SOURCE_DIR=$q/browser_visitor_edge
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=$STOCK/candidate/lib/libcrypto.so.3
export CRYPTOGENESIS_LIBSODIUM=$STOCK/candidate/lib/libsodium.so.23
export LD_LIBRARY_PATH=$STOCK/candidate/lib
export PYTHONPATH=$STOCK/candidate/baseline:$q/browser_visitor_field/disposable_db
"$STOCK/python/bin/python3.12" -B "$q/browser_visitor_field/test_guarded_h2_round.py" > result
grep -F "PASS COLD H3 PAYMENT ONLY" result
grep -F "PASS GUARDED H2" result
export PYTHONPATH="$PYTHONPATH:$GRANTS_DIR:$ADAPTER_DIR"
DISPOSABLE_PUBLIC_SNAPSHOT=1 "$STOCK/python/bin/python3.12" -B "$ADAPTER_DIR/test_disposable_public_proof_store.py" > proof
grep -F "PASS atomic public proof store" proof
echo "Disposable TEST only. No live settlement or public opening."
' < "$1"
