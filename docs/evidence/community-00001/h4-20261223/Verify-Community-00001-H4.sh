#!/usr/bin/env bash
# Offline operator check only. Linux x86-64, unprivileged. No provider or wallet.
# Vérification hors ligne uniquement. Aucun accès au réseau ou au portefeuille.
# Usage: bash Verify-Community-00001-H4.sh Community-00001-Continuity.tar inactive-provider-1.tar.gz
set -euo pipefail
umask 077
ulimit -c 0
[[ $# == 2 && $(uname -sm) == 'Linux x86_64' && $(id -u) != 0 ]] || { echo 'Expected two archives and unprivileged Linux x86-64'; exit 2; }
export PATH=/usr/bin:/bin
unset PYTHONHOME PYTHONPATH TAR_OPTIONS
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
cp -- "$1" "$root/continuity.tar"
cp -- "$2" "$root/source.tar.gz"
cd "$root"
export ARC=$root/source.tar.gz HOME=$root TMPDIR=$root
sha256sum -c - <<'PINS'
0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4  continuity.tar
4b0d1500492fcab1a877de7c34d1ed3e32b19b9788c41419d53ebac5649818ff  source.tar.gz
PINS
[[ $(stat -c %s source.tar.gz) == 81253 ]]
mkdir check
tar xf continuity.tar -C check --no-same-owner
cd check
[[ $(cat SOURCE_TREE) == 30e954130a20c80ba9749b4b975712ae657d8672 ]]
sha256sum --quiet -c SHA256SUMS
base=$PWD
work=$(mktemp -d)
cd "$work"
tar xf "$base/community-00001-TEST.tar" --no-same-owner adapters/trial_grants.py site/community sovereign-validator-TEST.tar.gz
echo 'a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz' | sha256sum -c -
tar xzf sovereign-validator-TEST.tar.gz --no-same-owner
export STOCK=$PWD/SOVEREIGN-Validator-TEST GRANTS_DIR=$PWD/adapters READER_SITE_DIR=$PWD/site/community
(cd "$STOCK"; env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py 37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626)
q=$base/research/genesis_test
export BASE_SOURCE_DIR=$base/legacy DYNAMIC_MODULE_DIR=$q/browser_return
export ADAPTER_DIR=$q/browser_visitor_service EDGE_SOURCE_DIR=$q/browser_visitor_edge
export EXACT_FIXTURE=$q/browser_visitor_https/fixture.py
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=$STOCK/candidate/lib/libcrypto.so.3 CRYPTOGENESIS_LIBSODIUM=$STOCK/candidate/lib/libsodium.so.23
field=$q/browser_visitor_field
export PYTHONDONTWRITEBYTECODE=1
native() {
  LD_LIBRARY_PATH="$STOCK/candidate/lib" \
  PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$field/disposable_db" \
    "$STOCK/python/bin/python3.12" -B "$@"
}
mkdir -m700 exact
tar xzf "$ARC" -C exact --no-same-owner
export EXACT=$PWD/exact
cmp exact/sources/SHA256SUMS "$field/H4-INACTIVE-SOURCES.sha256"
(cd exact/sources; [[ $(wc -l <SHA256SUMS) == 26 ]]; sha256sum --quiet -c SHA256SUMS; echo "26/26 OK")
cd "$field"
native - <<'PY'
import pending_boot_installer as guard,test_payment_boot_source_stage as stage,test_payment_boot_delivery as delivery
import os,pathlib
delivery.run(os.environ['ARC'],'payment_boot_source_stage.py','pending_boot_installer.py')
stage.run(guard,pathlib.Path(os.environ['EXACT']))
PY
echo 'PASS OFFLINE ONLY / HORS LIGNE UNIQUEMENT. No live STOP, wallet, H4 settlement or public access verified.'
