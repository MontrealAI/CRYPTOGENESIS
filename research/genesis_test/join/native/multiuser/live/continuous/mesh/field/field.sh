#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
base=$PWD
cd research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../../web:$base"
case "${1:-}" in
  test) export FIELD_BASE="$base"; exec node --test field/tests.mjs ;;
  reconcile) shift; exec python field/audit.py "$@" ;;
  identity|gateway) exec node field/cli.mjs "$@" ;;
  sync|mirror|check|relay) test "$#" -ge 5 ;;
  *) echo "Select identity, sync, check, mirror, relay, reconcile or test" >&2; exit 2 ;;
esac
test -d "$2" && test ! -L "$2"
exec flock --no-fork --nonblock "$2" node field/cli.mjs "$@"
