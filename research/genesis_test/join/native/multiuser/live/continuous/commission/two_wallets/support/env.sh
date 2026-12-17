umask 077
export BEACON_MESH=$PWD/reader/research/genesis_test/join/native/multiuser/live/continuous/mesh
m=$BEACON_MESH
export PYTHONPATH=$PWD:$m:$m/..:$m/../..:$m/../../..:$m/../../../../web:$PWD/reader:$PWD/deps
export PYTHONDONTWRITEBYTECODE=1
export CHROMIUM=${CHROMIUM:-$PWD/engine/chromium}

