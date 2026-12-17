#!/bin/bash
# Run from the app source as a non-root account. No argument may name an existing directory.
set -euo pipefail
umask 077
out=${1:?supply a new absolute scratch directory}
[[ "$out" == /* && "$UID" != 0 ]]
mkdir "$out"
python3 -B build.py "$out/index.html"
python3 -B -c 'from build import assemble; import sys; open(sys.argv[1],"xb").write(assemble(False))' "$out/empty.html"
python3 -I -B transport/source_off.py "$out/trial"
node --max-old-space-size=192 check.mjs "$out/index.html" "$out/empty.html" "$out/trial"
python3 -B packaging/check.py "$out/index.html"
python3 -B packaging/build.py "$out/index.html" "$out/packages" "${@:2}"
if [[ -n "${CHROME:-}" ]]; then
    python3 -B browser.py "$out/index.html" "$out/empty.html" "$out/trial" "$CHROME"
else
    printf '%s\n' 'Browser test skipped. Set CHROME to an installed Chrome executable.'
fi
