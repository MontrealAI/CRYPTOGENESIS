set -euo pipefail
source ./env.sh
node_modules/.bin/esbuild pqsrc.js --bundle --outfile=pq.js
python - "$root" "$live" <<'PY'
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
root,live = map(Path,sys.argv[1:])
sources = {n:root/n for n in Path('native-files.txt').read_text().splitlines()}
sources['port.py'] = live/'../../web/port.py'
with ZipFile('core.zip','w') as z:
    for name,path in sorted(sources.items()):
        if not path.resolve().is_relative_to(root):
            raise ValueError('Outside checkout')
        z.writestr(ZipInfo(name),path.read_bytes(),compress_type=ZIP_DEFLATED)
PY
