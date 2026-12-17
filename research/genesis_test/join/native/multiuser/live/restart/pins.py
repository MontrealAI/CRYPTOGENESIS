"""Compare the staged native sources with the exact v3.3.3 TEST build, offline."""
from hashlib import sha1, sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys
import tomllib
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[6]


def check(kit):
    pins=json.loads((HERE/'evidence/r4/native-pins.json').read_bytes())
    suite=json.loads((HERE/'evidence/r4/kit.json').read_bytes())
    if tomllib.loads((ROOT/'pyproject.toml').read_text())['project']['version']!=pins['version']:
        raise ValueError('Project version')
    if version('wasmtime')!=pins['wasmtime']:
        raise ValueError('Native Wasmtime version')
    for name,expected in pins['git_blobs'].items():
        data=(ROOT/name).read_bytes()
        if sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=expected:
            raise ValueError(name)
    core=kit/'core.zip'
    if sha256(core.read_bytes()).hexdigest()!=suite['core.zip']:
        raise ValueError('Browser core')
    with zipfile.ZipFile(core) as z:
        for name in z.namelist():
            if z.read(name)!=(ROOT/name).read_bytes():
                raise ValueError(name)
        return len(z.namelist())


if __name__=='__main__':
    print('Verified native inputs',check(Path(sys.argv[1])))
