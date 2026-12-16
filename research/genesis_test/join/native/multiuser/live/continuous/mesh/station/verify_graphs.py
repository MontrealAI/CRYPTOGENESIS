"""Read #200 browser graphs with the separately installed NODE, with no checkout on sys.path."""
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tempfile

KIT = Path(sys.argv[1]).resolve()
MESH = KIT / 'research/genesis_test/join/native/multiuser/live/continuous/mesh'
EVIDENCE = Path(__file__).resolve().parents[2] / 'routes/community/evidence'
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=os.pathsep.join(map(str, (
    MESH, MESH.parent, MESH.parents[1], MESH.parents[2], MESH.parents[3]/'web', KIT))))
for name, expected in (
    ('jobs', '5f233fec5d19888868e157180942aa6c8307a87d91ac4fa560f2759fbd75e4ed'),
    ('overlap', 'e4e1b624379885f7e3bc08206648e76bf43e7d1abaa78e0744c37669d4a78965')
):
    data = (EVIDENCE / (name+'.json.xz')).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Source mismatch')
    graph = json.loads(lzma.decompress(data))
    with tempfile.TemporaryDirectory() as tmp:
        for key, value in graph['blocks'].items():
            raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
            digest = base64.b32encode(bytes([1, 85, 18, 32])+hashlib.sha256(raw).digest())
            if key != 'b'+digest.decode().strip('=').lower():
                raise ValueError('CID mismatch')
            (Path(tmp)/key).write_bytes(raw)
        result = json.loads(subprocess.check_output([sys.executable, 'archive.py', tmp], cwd=MESH,
                            env=ENV, input=json.dumps(graph['info']).encode(), timeout=300))
        if sorted(graph['blocks']) != result.pop('objects'):
            raise ValueError('Incomplete inventory')
        print(json.dumps(dict(fixture=name, count=len(graph['blocks']), **{k:result[k]
            for k in ('root','first','height','last','fees','changes','legacy')})))
