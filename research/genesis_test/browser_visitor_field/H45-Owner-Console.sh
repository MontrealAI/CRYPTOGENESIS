#!/bin/bash
# Fetch only the seven operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/ac40bb8f335873a2e46a9d42c3726bcbdd9c082a/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py" "$d/fresh_h45_attended.py" "$d/fresh_h45_link.py" "$d/fresh_h45_checkpoint.py" "$d/fresh_h45_locked_exchange.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py fresh_h45_attended.py fresh_h45_link.py fresh_h45_checkpoint.py fresh_h45_locked_exchange.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
ade0ef308918af4a46eebaca0c9d9ccd91c8ac44b19abb32860b01cc9339d14c  H45-Attend.sh
7548b21c414200ec77834f96d251d4db9386d3be7ea60ba7f4f0f67f38c91a94  fresh_h45_attestation.py
db686e64a24b922ffb4917ab559102be568b937b69b1d210a136cd1f3f39a21e  fresh_h45_terminal.py
00c722622c6faf3c59925dd4b0f765809c4ed4deb1e150ffdb56aa70758d771e  fresh_h45_attended.py
0c0d91d110a4b308dbff096f004a5d55248f90f22d8f1efc33a26030ff2742ad  fresh_h45_link.py
ee3afd1d8cd46fb0fa68160bdc352f3dbe048a5476c6e9ddeade1883a9649f00  fresh_h45_checkpoint.py
f07e936ff07b516c2ce601979a39ef48c1e8ec779568ac15ace6f88be6eb9ce0  fresh_h45_locked_exchange.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
