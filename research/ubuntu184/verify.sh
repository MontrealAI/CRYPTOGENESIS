#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --check --quiet SHA256SUMS
python3 -B controls.py | cmp controls.json -
python3 -B ladder.py | cmp matrix.json -
python3 -B -m unittest discover -v
(
    cd ../workload184/ubuntu_ladder
    python3 -B -m unittest -v test_ladder
    python3 -B ladder.py matrix | sha256sum | grep '^4c6ab667c5b89584022568fd3ecbc7eb5858cd574ccb6349346405c264373214 '
)
if [[ $# == 1 ]]; then
    python3 -I -B sovereign.py --smoke-zip "$1" | cmp native_result.json -
    echo 'Seven-identity historical application votes and all 47 certificates replayed.'
else
    echo 'Supply the absolute historical smoke ZIP path to include cryptographic replay.'
fi
echo 'Offline checks complete. No Ubuntu score.'
