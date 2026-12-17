#!/bin/bash
# Fresh private rehearsal build only. No root, install, service, credential or network access.
set -euo pipefail
umask 077
[[ $# == 2 && $EUID != 0 ]] || { echo 'Use an ordinary account. Supply ASSETS NEW_DIRECTORY.'; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd -P)
SRC=$(cd "$HERE/../.." && pwd -P)
REPO=$(cd "$SRC" && git rev-parse --show-toplevel)
ASSETS=$(realpath -e "$1")
unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
python3 -I -B "$HERE/preflight.py" assets "$ASSETS"
mkdir -m 700 -- "$2"
D=$(cd "$2" && pwd -P)
# Work on the selected commit in scratch. Keep the checkout, installed kit and NODE untouched.
git -C "$REPO" archive HEAD research/genesis_test/join | tar -xf - -C "$D"
ROOT="$D/research/genesis_test/join/native"
cd "$D"
tar -xzf "$ASSETS/Private-Linux-amd64.tar.gz"
unzip -qq "$ASSETS/Website.zip" -d private/client
(cd private && sha256sum --quiet -c CONTENTS.sha256 && cd client && sha256sum --quiet -c CONTENTS.sha256)
python3 -I -B - "$ROOT" <<'PY'
from pathlib import Path
from hashlib import sha256
import json,sys
root=Path(sys.argv[1])
for name, spec in json.loads((root/'app.json').read_bytes())['files'].items():
    path=root/'web'/name
    if not path.is_file():
        data=(Path('private/client')/name).read_bytes()
        if name=='pq.js':
            # Reconstruct the pinned base input to the existing phone2 builder.
            data=data.replace(b'suites.get(name).keygen(globalThis.walletSeeds?.get(name))',
                              b'suites.get(name).keygen()')
        if sha256(data).hexdigest()!=spec['sha256']:
            raise ValueError('Missing authenticated input '+name)
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as stream:
            stream.write(data)
PY
cd "$ROOT/multiuser/live/continuous"
export PYTHONPATH="$PWD:$PWD/routes:$PWD/..:$PWD/../..:$PWD/../../../web:$REPO"
python3 ../standing/assemble.py "$D/kit"
python3 assemble_work.py "$D/kit" "$D/work"
python3 routes/build.py "$D/work/client" "$D/site" > "$D/base.json"
(cd routes/community
 python3 build.py "$D/site" "$D/payments" > "$D/app.json"
 cmp evidence/app.json "$D/app.json")
python3 mesh/stream/integration/prepare.py "$ASSETS" "$D/payments" "$PWD/overlap" "$D/integration1"
python3 mesh/fronts/prepare.py "$D/integration1.zip" "$D/fronts"
cmp "$D/fronts/FRONTS.json" mesh/fronts/evidence/FRONTS.json
python3 -I -B mesh/passage/app/assemble.py "$D/fronts" "$D/builds"
cmp "$D/builds/candidate/PASSAGE.json" mesh/passage/evidence/candidate.json
echo "d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348  $D/builds/candidate/PASSAGE.json" | sha256sum -c -
echo 'Private build only. No signer started. Aucune mise en service.'
