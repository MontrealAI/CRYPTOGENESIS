#!/bin/bash
# Fetch only the five operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/390baa9aecbe627e6273a10cd2675843b25cbb97/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py" "$d/fresh_h45_attended.py" "$d/fresh_h45_link.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py fresh_h45_attended.py fresh_h45_link.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
c202f82d52da91779d686d42f9e02d74dc75cfee0828dfd7a82ae226771e378f  H45-Attend.sh
7548b21c414200ec77834f96d251d4db9386d3be7ea60ba7f4f0f67f38c91a94  fresh_h45_attestation.py
8d3b5bf96be61f34fdf5f90592c5ea0ae7b4f47bd752467b829cb34c27a15d7f  fresh_h45_terminal.py
00c722622c6faf3c59925dd4b0f765809c4ed4deb1e150ffdb56aa70758d771e  fresh_h45_attended.py
0c0d91d110a4b308dbff096f004a5d55248f90f22d8f1efc33a26030ff2742ad  fresh_h45_link.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
