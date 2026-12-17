#!/bin/sh
# No network access. Exercise a clean mirror on the archived, valueless challenge only.
set -eu
umask 077
test "$#" -eq 1
APP=$(realpath "$1")
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
proofs="$tmp/proofs"
python -I -B audit.py "$APP" evidence/history.json.xz \
  --sha256 eb9bb32e84664e6e507a7cfd6fe122433195b16fc2be449e605fea6a7876357a \
  --export "$proofs" > "$tmp/replay.json"
cmp "$tmp/replay.json" evidence/ledger.json
sh "$APP/run.sh" check "$proofs" "$proofs/pins.json" \
  "$(sha256sum "$proofs/pins.json" | cut -d' ' -f1)" "$proofs/target.json" \
  "$(sha256sum "$proofs/target.json" | cut -d' ' -f1)" \
  bafkreiach4uyrrbg3q37cghmh4mvnyvxa2xyql5k3xgvfftld6kg2iobea \
  bafkreifhbgbizeav4ntscnxaayaniiovynfti2pdamm67revudq7wind5y
