"""Technical acceptance. Separately implemented redundancy oracle. No write access to trial."""
import argparse,hashlib,itertools,json,struct,zlib,sys,importlib.util
from pathlib import Path
D=Path(__file__).resolve().parent
def require(ok,reason):
    if not ok:raise ValueError(reason)
def digest(x):return hashlib.sha256(x).hexdigest()
def load(batch):
    terms=(D/'terms.json').read_bytes()
    require(digest(terms)=='e618d299873bc49416ca7c64f1efcc4e26ff135f98cea98996729fa72faff176','terms')
    meta=json.loads(terms)['batches'][batch]
    files={}
    for n,m in sorted(meta.items()):
        p=D/'inputs'/batch/n
        require(not p.is_symlink() and p.stat().st_size==m['bytes'],'size')
        files[n]=p.read_bytes()
        require(digest(files[n])==m['sha256'],'identity')
    return files
def oracle(files):
    blocks=[zlib.compress(item,9) for item in files.values()]
    a,b=sorted([len(x) for x in blocks],reverse=True)[:2]
    left,right=bytearray(a),bytearray(b)
    for i,block in enumerate(blocks,1):
        for k,v in enumerate(block):
            left[k]^=v
            if k>=b:continue
            for shift in range(i.bit_length()):
                if (1<<shift)&i:right[k]^=v
                v=(v*2)%256^(29 if v>=128 else 0)
    return struct.pack('>II',a,b)+bytes(left)+bytes(right)
def check(batch,raw):
    files=load(batch)
    require(type(raw)==bytes and oracle(files)==raw,'independent parity check')
    module=importlib.util.spec_from_file_location('repair_tool',D/'range.py')
    code=importlib.util.module_from_spec(module)
    module.loader.exec_module(code)
    def exact(test):require(code.recover(batch,raw,test)==files,'wrong bytes')
    def refuse(packet,test):
        try:code.recover(batch,packet,test)
        except ValueError:return
        raise ValueError('bad case accepted')
    exact(files)
    for n in files:exact({k:v for k,v in files.items() if k!=n})
    pairs=0
    for i,j in itertools.combinations(files,2):
        pairs+=1
        current={k:v for k,v in files.items() if k not in (i,j)}
        exact(current)
        exact({**current,i:files[i][:-1]})
        exact({**current,**{k:bytes([files[k][0]^1])+files[k][1:] for k in (i,j)}})
    triples=0
    for lost in itertools.combinations(files,3):
        triples+=1
        refuse(raw,{k:v for k,v in files.items() if k not in lost})
    refuse(raw,{**files,'unexpected':b''})
    refuse(raw[:-1],files)
    refuse(raw[:-1]+bytes([raw[-1]^1]),files)
    return dict(batch=batch,status='PASS',files=len(files),bytes=len(raw),sha256=digest(raw),singles=len(files),
                double_missing=pairs,mixed=pairs,double_corrupt=pairs,triple_refused=triples,other_refused=3)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('batch',choices=['A','B','C'])
    cli.add_argument('packet',type=Path)
    a=cli.parse_args()
    print(json.dumps(check(a.batch,a.packet.read_bytes()),sort_keys=True))
