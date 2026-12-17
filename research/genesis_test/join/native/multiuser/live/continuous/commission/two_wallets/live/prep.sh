set -eu
node_modules/.bin/esbuild pqsrc.js --bundle --outfile=pq.js
python - <<'PY'
import zipfile,pathlib
r=pathlib.Path('../reader')
with zipfile.ZipFile('core.zip','w',zipfile.ZIP_DEFLATED) as z:
 def store(p,name):
    info=zipfile.ZipInfo(str(name))
    info.external_attr=0o100600<<16
    z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
 for p in sorted(r.rglob('*.py')):
    if 'research' not in p.parts:store(p,p.relative_to(r))
 store(next(r.rglob('port.py')),'port.py')
PY
