#!/bin/sh
# Run from the mesh directory. Keep trust and data outside any served tree.
set -eu
umask 077
test "$#" -ge 3 || { echo 'Usage: sh node-test.sh ACTION DIRECTORY TRUST [INPUTS...]' >&2; exit 2; }
test -f ./manage.mjs
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../../web:$(cd ../../../../../../../.. && pwd)"
case "$1" in
  sync|follow) mkdir -p -- "$2" ;;
esac
test -d "$2" && test ! -L "$2" || exit 2
exec flock --no-fork --nonblock "$2" node manage.mjs "$@"
