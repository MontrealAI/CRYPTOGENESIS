set -euo pipefail
base=$PWD
cd research/genesis_test/join/native/multiuser/live/continuous/mesh
export PYTHONPATH="$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../../web:$base"
cp "$D/transport.mjs" download-test.mjs
mkdir "$base/received"
node download-test.mjs "$base/h13" "$base/received"
