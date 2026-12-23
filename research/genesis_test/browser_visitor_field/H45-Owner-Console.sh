#!/bin/bash
# Fetch only the four operator entry files. No vault discovery or key transfer.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 077
test -t 0 && test -t 1 || exit 1
stage=${1:?Private prepared stage required}
test -d "$stage" && test ! -L "$stage" && test -f "$stage/PREPARED.json" || exit 1
stage=$(realpath -e -- "$stage")
base=https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/c7f3b65555119b05d0c7e1e6e4968e2fa21f602d/research/genesis_test/browser_visitor_field
d=$(mktemp -d)
trap 'rm -f -- "$d/H45-Attend.sh" "$d/fresh_h45_attestation.py" "$d/fresh_h45_terminal.py" "$d/fresh_h45_attended.py"; rmdir -- "$d"' EXIT
cd "$d"
for f in H45-Attend.sh fresh_h45_attestation.py fresh_h45_terminal.py fresh_h45_attended.py; do
    curl -q --proto '=https' -fsS --max-time 45 "$base/$f" -o "$f"
done
sha256sum --quiet -c - <<'CHECKS'
133ecac242eebb98e5176a01c567fde9a632babd3d39bebcddf315235446a1ad  H45-Attend.sh
a517e946be822ba5dd40eb504f8bf477c33f4cf641c69f811c2861c2562d24ad  fresh_h45_terminal.py
7548b21c414200ec77834f96d251d4db9386d3be7ea60ba7f4f0f67f38c91a94  fresh_h45_attestation.py
00c722622c6faf3c59925dd4b0f765809c4ed4deb1e150ffdb56aa70758d771e  fresh_h45_attended.py
CHECKS
echo "H45 OWNER CONSOLE | Keep the vault locked until the independent session details arrive."
bash "$d/H45-Attend.sh" "$stage"
