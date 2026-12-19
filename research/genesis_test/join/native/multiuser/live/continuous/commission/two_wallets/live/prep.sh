set -eu
node_modules/.bin/esbuild pqsrc.js --bundle --outfile=pq.js
python - <<'PY'
import zipfile,pathlib
r=pathlib.Path('../reader')
with zipfile.ZipFile('core.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(r.rglob('*.py')):
    if 'research' not in p.parts:z.write(p,p.relative_to(r))
 z.write(next(r.rglob('port.py')),'port.py')
PY
