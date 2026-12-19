#!/bin/sh
set -eu
umask 077
cd "$(dirname "$(readlink -f "$0")")"
unset NODE_OPTIONS NODE_PATH
if [ "$(node -v)" != v24.24.0 ]; then
    echo 'This review build uses Node.js 24.24.0 / Cette version utilise Node.js 24.24.0.'
    exit 1
fi
awk '$2 != "app.car"' SHA256SUMS | sha256sum --quiet -c -
exec node node.mjs
