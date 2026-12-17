#!/bin/bash
set -euo pipefail
umask 077
here=$(dirname "$(readlink -f "$0")")
: "${BEACON_HOME:?Installed runtime}" "${BUNDLE:?Verified ZIP extraction directory}"
export BEACON_MESH="$BEACON_HOME/station1/research/genesis_test/join/native/multiuser/live/continuous/mesh"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export PYTHONPATH="$BUNDLE:$BEACON_HOME/stream2:$BEACON_MESH:$BEACON_MESH/..:$BEACON_MESH/../..:$BEACON_MESH/../../..:$BEACON_MESH/../../../../web:$BEACON_HOME/station1"
source_dir=$1
work=$2
pins=$3
pin=$4
receipt=$5
original=$6
expected=$7
until_height=$8
mkdir -m700 "$work" "$work/publisher" "$work/subscriber"
mkfifo -m600 "$work/channel"
sh "$BUNDLE/run.sh" project "$source_dir" "$work/publisher" "$pins" "$pin" --quota 134217728 --receipt "$receipt" --watch > "$work/channel" &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
python -P -u "$here/observe_payment.py" "$work/publisher" "$work/subscriber" "$pins" "$pin" "$receipt" "$original" "$expected" "$until_height" < "$work/channel"
