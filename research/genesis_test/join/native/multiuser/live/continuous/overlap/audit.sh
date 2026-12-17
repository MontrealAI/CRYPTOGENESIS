#!/bin/bash
set -euo pipefail
K=$(realpath "$1")
shift
L=$K/repo/research/genesis_test/join/native/multiuser/live
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$K/lib:$K/repo:$L:$L/continuous:$L/restart"
export CRYPTOGENESIS_LIBSODIUM="$K/lib/libsodium.so.23"
exec /usr/bin/python3 -B "$(dirname "$0")/audit.py" "$@"
