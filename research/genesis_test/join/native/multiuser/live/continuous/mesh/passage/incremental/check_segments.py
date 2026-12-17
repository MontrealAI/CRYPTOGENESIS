"""Byte and failure controls on the closed public-proof fixture. No uploads."""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from segments import RAW, cid, pack as write_segments, restore
from functools import partial

pack=partial(write_segments,files=500,capacity=1_000_000_000)

def refuse(call):
    try:
        call()
    except (ValueError, OSError):
        return
    raise AssertionError('Expected refusal')


def check(archive,early,root):
    with archive.open('rb') as stream:
        assert file_digest(stream,'sha256').hexdigest()=='a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
    assert sha256(early.read_bytes()).hexdigest()=='b3f2be927d5c9e4ebf165fb2d307095e876c3803e3f95525ffc4c0279bb380be'
    before=json.loads(early.read_bytes())
    source,packs,out=[root/k for k in ('original','backup','restored')]
    for d in (source,packs,out):
        d.mkdir(mode=0o700)
    with ZipFile(archive) as z:
        final=json.loads(z.read('target-516.json'))
        for name in z.namelist():
            if RAW.fullmatch(name):
                (source/name).write_bytes(z.read(name))
    first=pack(source,packs,before)
    def index():
        return {p.name:(p.stat().st_size,p.stat().st_ino,p.stat().st_mtime_ns) for p in packs.iterdir()}
    old=index()
    refuse(lambda:write_segments(source,packs,final,first['head'],files=len(old),capacity=1_000_000_000))
    refuse(lambda:write_segments(source,packs,final,first['head'],files=500,capacity=first['bytes']))
    assert old==index()
    second=pack(source,packs,final,first['head'])
    assert second['created']==1
    same=pack(source,packs,final,second['head'])
    assert same['created']==same['bytes']==0 and same['head']==second['head']
    assert all(index()[name]==a for name,a in old.items())
    refuse(lambda:pack(source,packs,before,second['head']))
    shutil.rmtree(source)
    # Damage a temporary copy, then interrupt recovery after the newest segment.
    path=packs/(first['head']+'.zip')
    good=path.read_bytes()
    path.write_bytes(good[:-1])
    refuse(lambda:restore(packs,out,final,second['head']))
    assert len(list(out.iterdir()))==4
    path.write_bytes(good)
    refuse(lambda:restore(packs,out,final,first['head']))
    restored=restore(packs,out,final,second['head'])
    assert restored['reused']==4 and restored['objects']==2066 and restored['segments']==18
    total=0
    with ZipFile(archive) as z:
        for obj in out.iterdir():
            b=obj.read_bytes()
            assert cid(b)==obj.name and b==z.read(obj.name)
            total+=len(b)
    assert total==285468728
    receipt='bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri'
    assert (out/receipt).is_file()
    # Reconstruct the old two-block receipt prefix from the reassembled graph.
    key=final['root']
    for h in range(516,1,-1):
        row=json.loads((out/key).read_bytes())
        assert row['height']==h
        key=row['previous']
    prefix=json.loads((out/final['first']).read_bytes())
    for column in ('seals','receipts','checkpoints'):
        prefix[column].append(row[column])
    from segments import raw
    grant=cid(raw(prefix))
    assert grant=='bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu'
    assert prefix['receipts'][-1]==receipt
    return dict(archive_scope='private offline backup only',source_bytes=total,through_515=first,
                added_516=second,stored_bytes=sum(v[0] for v in index().values()),
                largest_file=max(v[0] for v in index().values()),repeat_writes=same['bytes'],
                restored=restored,original_receipt=receipt,old_link=grant,uploaded=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2]),Path(tmp)),indent=2,sort_keys=True))
