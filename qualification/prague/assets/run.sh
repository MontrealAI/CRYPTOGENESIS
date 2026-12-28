#!/usr/bin/env bash
# Fresh disposable native certificates and Ethereum comparisons. No live endpoint.
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
cd "$repo"
base=942737e8d66f59c0d59931c3af306cfcb0e95866
root=$(mktemp -d)
echo "TEST evidence $root"
: "${ANVIL:?Foundry 1.3.1 Linux absolute binary path}"
: "${LIBCRYPTO:?absolute OpenSSL 3.5 library path}"
echo "9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2  $ANVIL" | sha256sum -c -
if [[ -n ${CAST:-} ]]; then
  echo "254b7c0c2c46286b25dc9dc071c08b36b9e9c3f886125e0389b2ce2c08cd232c  $CAST" | sha256sum -c -
fi
git worktree add --detach "$root/source" "$base"
trap 'git -C "$repo" worktree remove "$root/source"' EXIT
q=qualification/prague
mkdir "$root/toolchain"
cp "$root/source/$q/toolchain/"package*.json "$root/toolchain/"
npm ci --prefix "$root/toolchain" --ignore-scripts --no-fund --no-audit
for suite in erc1155 assets; do
  dir="$root/$suite"
  mkdir "$dir"
  cp "$q/erc1155/"{compile.cjs,ethereum_reference.cjs,native_port.py} "$dir/"
  cp "$q/$suite/"{protocol.json,*.sol} "$dir/"
  if [[ $suite == erc1155 ]]; then
    # Re-register the historical scenario on this base only in the scratch copy.
    sed -i "s/3dc9812dacf9587ade1e024d2c55e30bbde80f24/$base/" "$dir/protocol.json"
  fi
  (
    cd "$dir"
    ln -s ../source source
    ln -s ../toolchain toolchain
    node compile.cjs compiled.json
    python native_port.py certify native --compiled compiled.json --libcrypto "$LIBCRYPTO" >cert.json
    cp native/pins.json "../$suite.pin"
    python native_port.py verify native --compiled compiled.json --pins "../$suite.pin" >verified.json
    for mode in aliases signed; do
      node ethereum_reference.cjs "$mode" native/report.json compiled.json "$ANVIL" "$mode.json"
    done
  )
done
cp "$q/assets/"{explore.py,explore.cjs,hardhat*.cjs,isolation.py,replay_window.py} "$root/assets/"
cd "$root/assets"
if [[ ${HARDHAT_READ:-} == 1 ]]; then
  npm install --prefix . --ignore-scripts --no-audit --no-fund --save-exact hardhat@2.26.3
fi
export PYTHONPATH="$root/source"
python isolation.py ../assets.pin ../erc1155/native >isolation.json
python explore.py ../assets.pin | tee view.json
