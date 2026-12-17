"""Review downloaded TEST material without extracting or starting any service.
This checks byte integrity and the recorded transfer counters. Use the installed
reader separately for native finality. Supply an independently checked record hash.
"""
import base64
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
e = here/'evidence'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def audit(assets, record):
    cfg = (e/'configuration.json').read_bytes()
    require(sha(cfg)==record, 'record')
    cfg = json.loads(cfg)
    for name, expected in cfg['artifacts_sha256'].items():
        with (assets/name).open('rb') as f:
            require(hashlib.file_digest(f,'sha256').hexdigest()==expected, name)
        with ZipFile(assets/name) as z:
            names = z.namelist()
            require(len(names)==len(set(names)) and z.testzip() is None, 'archive')
            if 'Payments' in name:
                build = z.read('BUILD.json')
                require(build==(e/'BUILD.json').read_bytes() and sha(build)==cfg['overlay']['manifest_sha256'], 'app')
                files = json.loads(build)['files']
                require(set(names)==set(files)|{'BUILD.json'}, 'app list')
                for path, digest in files.items():
                    require(sha(z.read(path))==digest,path)
            elif 'NODE' in name:
                require(sha(z.read('station1.zip'))==cfg['station1']['sha256'],'station1')
                manifest = z.read('STREAM.sha256').decode().splitlines()
                require(set(names)=={line.split()[1] for line in manifest}|{'STREAM.sha256'},'observer list')
                for line in manifest:
                    digest, path = line.split()
                    data = z.read(path)
                    require(sha(data)==digest and (path=='station1.zip' or data==(here/path).read_bytes()), path)
            else:
                for key, digest in cfg['observer_fixture'].items():
                    data = z.read(key.removeprefix('h515-'))
                    require(sha(data)==digest and data==(e/key).read_bytes(),key)
                total = count = 0
                for key in names:
                    if not key.startswith('bafkrei'):
                        continue
                    data = z.read(key)
                    raw = bytes([1,85,18,32])+hashlib.sha256(data).digest()
                    require('b'+base64.b32encode(raw).decode().lower().rstrip('=')==key, key)
                    count += 1
                    total += len(data)
                rows = [json.loads(line) for line in (e/'stream.jsonl').read_text().splitlines()]
                a,b = [r for r in rows if 'proof' in r]
                stopped, = [r for r in rows if 'interrupted' in r]
                require(stopped['bytes']+a['read_bytes']==a['bytes']>128*1024**2,'resume')
                require(a['bytes']+b['read_bytes']==total==b['bytes'] and b['read_objects']==8,'advance')
                require(count==4*515+2 and rows[-1]==dict(https_objects=count,payload_bytes=total,repeated=0),'transfer')
                require([a['height'],b['height']]==[513,515] and a['proof']==b['proof'],'proof')
                for r in map(json.loads,(e/'restore.jsonl').read_text().splitlines()):
                    if 'proof' in r:
                        require(all(r[k]==b[k] for k in ('root','tip','proof','first','bytes','objects')), 'restore')
                print(count,'raw CIDs,',total,'bytes')
        print(name,'OK')


if __name__=='__main__':
    audit(Path(sys.argv[1]),sys.argv[2])
