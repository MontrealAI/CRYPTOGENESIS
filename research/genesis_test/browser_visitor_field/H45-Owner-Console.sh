#!/bin/bash
# Fetch only the three operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/f4aa07d35c2d45dadf7850d5813a363e2a8e5ce1/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
90d17b7b99e69104a0adf586624aade908c33dbb21cc84517f2cd8a5d0d6d192  H45-Attend.sh
ffcad514b8b7a35f3fa7239bbfc3aabc3c5663222853b56de4f7af8d3ffc0c9a  fresh_h45_terminal.py
4db3053bab24fc4c1bc43e1193185afb70aff335caa2ded8bc0ce0fc59c115b6  fresh_h45_attestation.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
