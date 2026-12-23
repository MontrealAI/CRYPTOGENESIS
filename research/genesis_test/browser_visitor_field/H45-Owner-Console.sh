#!/bin/bash
# Fetch only the three operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/0e54b1846fe8da43aba00b72c57edf17f14e43fd/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
1a9bdb70178c45d295a3c81a12fbfa9855d6d965fef364b51e3e834f6adaf9a5  H45-Attend.sh
453a29b16d3e83319059c3c119cd19a01c3883009aeae0fdeae33a1689b28445  fresh_h45_terminal.py
4db3053bab24fc4c1bc43e1193185afb70aff335caa2ded8bc0ce0fc59c115b6  fresh_h45_attestation.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
