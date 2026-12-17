#!/bin/sh
set -eu
umask 077
here=$(dirname "$(readlink -f "$0")")
base=$(readlink -f "$here/../station1")
mesh=$base/research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
case "$1" in
  watch) shift; exec python -P "$here/watch.py" "$here/reader.py" "$@" ;;
  once) shift; exec python -P "$here/reader.py" "$@" ;;
  *) exit 2 ;;
esac
