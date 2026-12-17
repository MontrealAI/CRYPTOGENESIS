#!/bin/bash
# Disposable worker only. Never points at an existing installation.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
test "$EUID" != 0
for p in /var/lib/join-test /var/lib/join-room /opt/join-test live/started node_modules live/node_modules; do
  test ! -e "$p" || { echo "Separate unused worker required / Machine isolée requise"; exit 1; }
done
test -x "${CHROMIUM:?Set CHROMIUM to an independently verified local executable}"
[[ $CHROMIUM = /* ]]
sha256sum --quiet -c SHA256SUMS
unset PYTHONHOME PYTHONPATH PYTHONOPTIMIZE NODE_OPTIONS
python -I -B -c 'import aiohttp, playwright, cryptography, wasmtime, sys; assert sys.version_info[:2]==(3,12)'
node check-window.mjs
source env.sh
npm ci --ignore-scripts --offline --no-fund --no-audit
cd live
npm ci --ignore-scripts --offline --no-fund --no-audit
bash prep.sh
python -u run.py
python segments.py
python -u replay.py
python -u cold.py
