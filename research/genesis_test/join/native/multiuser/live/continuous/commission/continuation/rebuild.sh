#!/bin/bash
# Offline TEST-only assembly. No installation on the host or release credentials.
set -euo pipefail
umask 077
unset PYTHONPATH NODE_PATH NODE_OPTIONS PYTHONHOME PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
HERE=$(cd "$(dirname "$0")" && pwd -P)
M=$(realpath "$HERE/../../mesh")
INPUTS=$(realpath -e "$1")
mkdir -m700 "$2"
D=$(realpath "$2")
cd "$D"
echo "997de417378a08b5ab05085020ccef6288bdbb8454e1e580de8ccb3deafe59e4  $INPUTS/mesh.zip" | sha256sum -c -
echo "5aee91e795d719f66178cd9da0c78ea2841b71a1f7dabd8feac0abdb9745c13a  $INPUTS/u1.zip" | sha256sum -c -
python -I -B "$M/field/build.py" "$INPUTS/mesh.zip" field.zip
python -B "$M/station/build.py" field.zip station.zip
python -B "$M/stream/pack.py" station.zip stream.zip
python -I -B "$M/beacon/package.py" stream.zip beacon.zip
mkdir retention
cp "$M"/passage/retention/{archive.mjs,operator.mjs,package.json,package-lock.json} retention
unzip -qq "$INPUTS/u1.zip" 'node_modules/*' -d retention
python -I -B "$M/passage/mirror/build.py" beacon.zip retention mirror.zip
echo "10b6cb0f5ea6da9858d3609f9959c2766398ee1cce10ced03e57f0f752074c1f  mirror.zip" | sha256sum -c -
# Isolated author-side inventory check only, never release.approved.
python -I -B - "$HERE/../archive_trial" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0,sys.argv[1])
import release
release.runtime()
print('Installed entries',release.install(release.inspect(Path('mirror.zip')),Path.cwd()/'reader'))
PY
