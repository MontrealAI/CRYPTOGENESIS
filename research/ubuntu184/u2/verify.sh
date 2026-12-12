#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
zip=${1:?absolute path to the original seven-identity smoke ZIP}
provider=${2:?absolute path to the pinned OpenSSL library}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum --quiet --check SHA256SUMS
bash ../verify.sh "$zip"
python3 -B -m unittest -v test_u2
python3 -I -B runner.py plan "$tmp/plan.json"
cmp "$tmp/plan.json" plan-25.json
python3 -I -B - "$zip" "$tmp" <<'PY'
import sys,zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    z.extract('cryptogenesis_omega-1.1.0-py3-none-any.whl',sys.argv[2])
PY
python3 -I -B signed_control.py "$tmp"/*.whl "$provider"
if [[ $# -gt 2 ]]; then
    python3 -B reference.py "$3"
fi
echo 'Offline readback complete. No Ubuntu measurement or score.'
