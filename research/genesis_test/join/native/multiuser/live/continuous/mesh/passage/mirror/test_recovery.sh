#!/bin/sh
# Usage: sh test_recovery.sh ABSOLUTE_INSTALLED_APP ABSOLUTE_H516_PUBLIC_DIRECTORY
set -eu
umask 077
dir=$(dirname "$(readlink -f "$0")")
app=$1
base=$app/native/station1
mesh=$base/research/genesis_test/join/native/multiuser/live/continuous/mesh
test "$(node --version)" = v24.24.0
python -I -B "$app/verify.py"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 BEACON_MESH="$mesh"
export PYTHONPATH="$app/beacon:$app/native/stream2:$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
node "$dir/test_recovery.mjs" "$app" "$2" "$root"
for path in direct relay; do
  python -P -B "$dir/../retention/verify_receipt.py" "$root/$path" "$2/pins.json"
done
