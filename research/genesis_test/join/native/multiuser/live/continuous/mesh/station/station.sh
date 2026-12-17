#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
base=$PWD
cd research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONDONTWRITEBYTECODE=1 FIELD_BASE="$base"
export PYTHONPATH="$PWD:$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../../web:$base"
case "$1" in
 test) exec node --test station/tests.mjs ;;
 inspect|receipt|backup|restore|once|observe|mirror) test "$#" -ge 4 ;;
 *) exit 2 ;;
esac
case "$2" in /*) ;; *) exit 2 ;; esac
test -d "$2" && test ! -L "$2" || exit 2
exec flock --no-fork --nonblock "$2" node station/cli.mjs "$@"
