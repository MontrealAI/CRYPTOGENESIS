"""Read the exact private archive with the candidate viewer. Synthetic route trust, no active feed."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
controls=runpy.run_path(str(HERE/'compat.py'))
sys.path.insert(0,str(HERE.parent/'app'))
from build import digest, inventory, pin


def verify(archive,fronts,candidate,chromium):
    assert digest(fronts/'FRONTS.json')==pin
    assert inventory(fronts)==dict(json.loads((fronts/'FRONTS.json').read_bytes())['files'],**{'FRONTS.json':pin})
    record=candidate/'PASSAGE.json'
    assert digest(record)=='d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'
    assert inventory(candidate/'web')==json.loads(record.read_bytes())['files']
    print('Assembled candidate',digest(record))
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
    report=json.loads((HERE.parent/'native/evidence/native.json').read_bytes())
    with tempfile.TemporaryDirectory() as scratch, ZipFile(archive) as z:
        run=Path(scratch)
        public=run/'out'
        public.mkdir()
        (run/'public').symlink_to(public,target_is_directory=True)
        pins=z.read('pins.json')
        assert hashlib.sha256(pins).hexdigest()==report['pins_sha256']
        (public/'pins').write_bytes(pins)
        (run/'origin').write_text('https://localhost:8765')
        (run/'room').write_text('090da1d6961f058fa615f596a95cbf297dbaa6cafdf734a379df0eb15a6fdabe')
        subprocess.run([sys.executable,'-I',fronts/'anchor.py','unused',run,run],check=True)
        rows=[]
        for row in report['markers'][:2]:
            chunk=json.loads(z.read(row['chunk']))
            for ref in (row['chunk'],row['root'],*(chunk[k] for k in ('profile','seals','checkpoints','receipts'))):
                (public/ref).write_bytes(z.read(ref))
            tip=json.loads(z.read(chunk['checkpoints']))['statement']['block_id']
            rows.append(dict(height=row['height'],chain=report['chain'],tip=tip,ids=[row['tx']],
                             chunk=row['chunk'],cid=row['root'],requests=[]))
        (public/'feed').write_text(json.dumps(dict(closed=True,online=0,until=0,entries=rows)))
        controls['closed'](run,candidate/'web',chromium,run)
        controls['receipt'](run,candidate/'web',chromium)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    os.umask(0o077)
    verify(*(Path(a).resolve(strict=True) for a in sys.argv[1:]))
