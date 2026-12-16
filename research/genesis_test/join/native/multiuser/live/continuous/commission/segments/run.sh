#!/bin/sh
set -eu
umask 077
base=$(cd "$1" && pwd)
mesh=$base/research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
case "$2" in
 recovery-check) exec python "$(dirname "$0")/recovery_check.py" "$base" ;;
 recover) shift 2; exec python "$(dirname "$0")/recovery.py" "$@" ;;
 transfer) exec python "$(dirname "$0")/transfer_check.py" "$base" ;;
 retain) shift 2; exec python "$(dirname "$0")/retain.py" "$@" ;;
 h13|h96|h256) exec python "$(dirname "$0")/measure.py" "$base" "$2" ;;
 interruption) exec python "$(dirname "$0")/interruption.py" "$base" ;;
 *) exit 2 ;;
esac
