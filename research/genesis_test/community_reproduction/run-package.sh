#!/usr/bin/env bash
# Disposable Linux x86-64 only. No deployment or operator inputs.
set -euo pipefail
umask 077
ulimit -c 0
[[ $# == 0 && $(uname -sm) == 'Linux x86_64' && $(id -u) != 0 ]]
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
base=$PWD
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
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
python3.12 -m venv env
export PATH=$PWD/env/bin:$PATH
python -m pip --disable-pip-version-check install --only-binary=:all: --require-hashes -r "$q/community_reproduction/visitor-requirements.txt"
cp "$q"/browser_return/https/package*.json .
npm ci --ignore-scripts --no-fund --no-audit
export TMPDIR=$PWD HOME=$PWD CHROMIUM_EXECUTABLE=$PWD/chromium
node --input-type=module -e "import binary from '@sparticuz/chromium'; await binary.executablePath()"
echo '78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121  chromium' | sha256sum -c -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=$STOCK/candidate/lib/libcrypto.so.3 CRYPTOGENESIS_LIBSODIUM=$STOCK/candidate/lib/libsodium.so.23
bash "$q/community_reproduction/continuity.sh"
