#!/bin/bash
# Linux amd64. Work outside the checkout. Public evidence and ephemeral local execution only.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$1" && pwd)
site=$(cd "$2" && pwd)
wheel=$(realpath "$3")
cache=$(cd "$4" && pwd)
mkdir -- "$5"
cd -- "$5"
pin=cf97c8d2372962af6139e35fb7949cb2ed088c83
candidate=5be394da7b08ed262bf2d381026842e3790b1ccb
export GIT_NO_REPLACE_OBJECTS=1 PIP_NO_CACHE_DIR=1
unset PYTHONPATH PYTHONHOME
test "$(git -C "$repo" rev-parse "$pin^{tree}")" = 4ef7923c2f1865662c6d644d50616b1be79a043e
test "$(git -C "$repo" rev-parse "$candidate^{tree}")" = 2b53db05d0beda4f3a0a84a6b2d242e92a3a6dd3
mkdir repo detached
git -C "$repo" archive "$pin" research/genesis_test/{constitutional_experiment,constitutional_testnet/compute} | tar -xf - -C repo
git -C "$repo" archive "$candidate" docs/test-y/{ledger,observer} | tar -xf - -C repo
ln -s "$site" finalsite
printf '%s  %s\n' c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d finalsite/test-y/TEST-Y-H15.zip 785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa "$wheel" | sha256sum -c -
q=repo/research/genesis_test/constitutional_testnet/compute
kit=repo/research/genesis_test/constitutional_experiment
echo 'cryptography==51.0.0 --hash=sha256:f757462a434cacd8ce84f669b6ff375bf4dcf15588bbba66fa8fd0ddb8b6483d' >detached/aes.txt
python3 -IB "$kit"/serve/stage.py "$kit"/newnet detached/newnet
python3 -IB detached/newnet/prepare.py "$wheel" detached/app
mkdir detached/app/newnet
cp detached/newnet/*.py detached/app/newnet
cp repo/docs/test-y/observer/*.py detached/app/
echo '5b6865975113143590a19101a827dabf661e03bad5536a7d4346ae57581d80b6  detached/app/cryptogenesis/ledger.py' | sha256sum -c -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
python3 -IB "$q"/install_compute.py "$wheel" "$cache" "$PWD/detached/venv"
python3 -Im pip --python detached/venv/bin/python3 install -q --no-index --find-links="$cache" --only-binary=:all: --no-deps --no-compile --require-hashes -r detached/aes.txt
python3 -Im pip --python detached/venv/bin/python3 check
cp "$here/recheck.sh" detached/
(cd detached/app && PATH="$PWD/../venv/bin:$PATH" ../venv/bin/python3 -B -s -m verify ../../finalsite/test-y/TEST-Y-H15.zip > ../report.json)
bash detached/recheck.sh
for name in report admission recovery absent; do cmp "$here/$name.json" "detached/$name.json"; done
