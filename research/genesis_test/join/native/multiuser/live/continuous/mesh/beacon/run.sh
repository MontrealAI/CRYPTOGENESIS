#!/bin/sh
set -eu
umask 077
here=$(dirname "$(readlink -f "$0")")
: "${BEACON_HOME:?Absolute directory containing verified station1 and stream2}"
base=$BEACON_HOME/station1
mesh=$base/research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 BEACON_MESH="$mesh"
export PYTHONPATH="$here:$BEACON_HOME/stream2:$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
printf '%s  %s\n' 01d130abde18db7bd618423a4642f7af60187dfc95be8f80728c295861985179 "$BEACON_HOME/stream2/reader.py" | sha256sum -c --quiet -
entry=follow.py
case "$1" in
  qualify|controls|fixture|project|check_projection|prefix) entry="$1.py"; shift ;;
esac
exec python -P -u "$here/$entry" "$@"
