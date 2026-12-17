set -eu
umask 077
base="$BEACON_HOME/station1"
project="$base/research/genesis_test/join/native"
continuous="$project/multiuser/live/continuous"
export PYTHONPATH="$continuous:$continuous/..:$continuous/../..:$project/web:$base"
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
