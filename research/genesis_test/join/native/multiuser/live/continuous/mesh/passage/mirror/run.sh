#!/bin/sh
set -eu
umask 077
here=$(dirname "$(readlink -f "$0")")
cd "$here"
unset NODE_OPTIONS NODE_PATH PYTHONHOME PYTHONPATH
test "$(node --version)" = v24.24.0
python -I -B verify.py
case "${1-}" in
  install)
    test "$#" -eq 1
    python -I -B beacon/stream/install_stream.py "$here/native"
    exit 0 ;;
esac
base=$here/native/station1
mesh=$base/research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 BEACON_MESH="$mesh"
export PYTHONPATH="$here/beacon:$here/native/stream2:$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
shifted=${1-}
shift
case "$shifted" in
  panel) test "$#" -eq 2; exec python -I -B panel.py "$@" ;;
  identity) test "$#" -eq 1; exec node mirror.mjs "$1" identity ;;
  check) test "$#" -eq 7; exec node check.mjs "$@" ;;
  *) echo 'install | panel DIR POLICY_SHA256 | identity DIR | check …' >&2; exit 2 ;;
esac
