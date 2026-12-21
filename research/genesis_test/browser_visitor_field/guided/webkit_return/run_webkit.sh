#!/usr/bin/env bash
# Run only against exact published disposable source inputs.
set -euo pipefail
umask 077
case "${1:-}" in same|rotated) mode=$1 ;; *) echo 'Usage: run_webkit.sh same|rotated' >&2; exit 2 ;; esac
: "${RETURN_GUIDED_DIR:?exact #306 source directory}" "${SAME_GUIDED_DIR:?exact #307 source directory}"
: "${LEGACY_GUIDED_DIR:?exact original 4e8f4cc source directory}"
if [ "$mode" = same ]; then
 export FIXTURE_LEGACY_MODE=1
 src=$SAME_GUIDED_DIR
else
 unset FIXTURE_LEGACY_MODE
 src=$RETURN_GUIDED_DIR
fi
export RETURN_GUIDED_DIR LEGACY_GUIDED_DIR
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
cp "$src"/guided_integration.py "$src"/run_guided_smoke.sh "$stage"/
cp "$RETURN_GUIDED_DIR"/{guided_render.py,entrance.mjs} "$stage"/
cp "$here"/driver_webkit.py "$stage"/guided_browser_test.py
sed -i "s/subprocess.Popen(\['python',/subprocess.Popen(['\/usr\/bin\/python3',/" "$stage"/guided_integration.py
bash "$stage"/run_guided_smoke.sh
