"""Reconstruct the 73 raw blocks using only the SHA-pinned public archive."""
import hashlib, json, sys, tarfile
from pathlib import Path
from cryptogenesis.codec import canonical
from scenario import cid, require
from audit import inspect, comparison, digest

expected='f1f22d559c43b421982866898a8c64ba43f5907f624e3c1c218479feef069f9a'
here=Path(__file__).resolve().parent/'evidence'
def read(file):
    return json.loads(file.read_bytes())
def restore(out):
    tar=here/'browser18.tar.xz'
    require(hashlib.sha256(tar.read_bytes()).hexdigest()==expected,'archive hash')
    out.mkdir(mode=0o700)
    with tarfile.open(tar,'r:xz') as f:
        f.extractall(out,filter='data')
    archive=read(out/'trial.json')
    data=archive['history']
    baseline=read(here/'comparison.json')
    require(read(out/'anchor.json')==read(here/'anchor.json'),'anchor substitution')
    require(all(baseline[k]==v for k,v in inspect(archive).items()),'state mismatch')
    require(digest(comparison(data,baseline['queries']))==baseline['replayDigest'],'comparison mismatch')
    blocks=out/'blocks'
    blocks.mkdir()
    def put(value):
        raw=canonical(value)
        key=cid(raw)
        (blocks/key).write_bytes(raw)
        return key
    fields=['seals','checkpoints','receipts']
    manifest=dict(schema='join-native-history-1',profile=put({k:v for k,v in data.items() if k not in fields}))
    for i in range(18):
        for key in fields:
            manifest.setdefault(key,[]).append(put(data[key][i]))
        require(put(manifest)==read(out/f'h{i+1}.json')['cid'],'root mismatch')
    sizes=[p.stat().st_size for p in blocks.iterdir()]
    require(len(sizes)==73 and sum(sizes)==11211838,'incomplete proof set')
    print('Verified 18 heights, 73 raw blocks,',sum(sizes),'bytes')
if __name__=='__main__':
    restore(Path(sys.argv[1]))
