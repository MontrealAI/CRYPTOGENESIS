#!/bin/bash
# Private Linux replay. No packages installed globally. No network or signing profiles.
set -euo pipefail
umask 077
H=$(cd "$(dirname "$0")" && pwd)
K=$(realpath "$1")
L=$K/repo/research/genesis_test/join/native/multiuser/live
(cd "$K" && sha256sum -c --quiet CONTENTS.sha256)
unset PYTHONOPTIMIZE
V=$(mktemp -d)
/usr/bin/python3 -m venv --without-pip "$V"
# Compute launches Python with -I. PYTHONPATH alone cannot supply its pinned Wasmtime.
echo "$K/lib" > "$V/lib/python3.13/site-packages/kit.pth"
export CRYPTOGENESIS_LIBSODIUM="$K/lib/libsodium.so.23"
export PYTHONPATH="$K/repo:$L:$H/../../../inherit/journey"
"$V/bin/python3" -B -I -c 'from importlib.metadata import version;import wasmtime;assert version("wasmtime")=="51.0.0"'
exec "$V/bin/python3" -B -u "$H/histories.py" "$2" "$3"
