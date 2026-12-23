#!/bin/bash
# Fetch only the three operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/e3b98769c1966d5ae286bfb6f5419f19d30fc7a5/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
326ce5833a4145f5ce451dc7d8d160be134cb228bdb88e1564d15fa246dfc69a  H45-Attend.sh
e9d8125a4c4eeb9bdc961106003f1d721877bdcbfa4551ae62aaf42ac169f703  fresh_h45_terminal.py
4db3053bab24fc4c1bc43e1193185afb70aff335caa2ded8bc0ce0fc59c115b6  fresh_h45_attestation.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
