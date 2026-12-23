#!/bin/bash
# Fetch only the three operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/7522d47faa7a7d869f88b5ef807d3a8457568cd0/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
18bc71b6d582e3b7e2ede1976551d80cccb8986d79855eaada8a4b2600906630  H45-Attend.sh
c30c8197bbdf83cbdbf6e1f088a59f296f52e1aaafdf583baa355e15982a2d52  fresh_h45_terminal.py
4db3053bab24fc4c1bc43e1193185afb70aff335caa2ded8bc0ce0fc59c115b6  fresh_h45_attestation.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
