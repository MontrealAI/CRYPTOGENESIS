"""Measure just the serialized public projection on the original proof-only 515 → 516 step."""
from hashlib import file_digest,sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from service import Exchange, raw, write
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'bounded'))
from check import ARCHIVE, CAP, PIN, ROOM, extract
from bridge import Bridge


def compare(path,work):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==ARCHIVE
    spool=work/'spool'
    public=spool/'out'
    cache=work/'cache'
    private=work/'holder'
    for d in (public,spool/'in',cache,private):
        d.mkdir(mode=0o700,parents=True)
    with ZipFile(path) as z:
        target,rows,headers,m=extract(z,public)
    # Encode the exact previous outer reader.json format once. No secret or node state.
    pins=json.loads((public/'pins').read_bytes())
    objects={p.name:p.read_bytes().decode() for p in public.iterdir() if p.name.startswith('baf')}
    assert len(objects)==2065
    final=rows[-1]['cid']
    reader=raw(dict(root=final,pins=pins,blocks=objects))
    write(private/'reader.json',reader)
    before=len(reader)
    assert before==311363214
    digest=sha256(reader).hexdigest()
    del reader
    proofs={k:objects[k] for k in (final,m['seals'][-1],m['receipts'][-1],m['checkpoints'][-1])}
    del objects
    for name in proofs:
        (public/name).unlink()
    seen={}
    def append(path,data):
        assert path.parent==public and path.name not in seen
        seen[path.name]=len(data)
        write(path,data)
    ex=Exchange(spool,private,append)
    ex.head=rows[-2]['cid']
    ex.entries=rows[:-1]
    # Hold historical metadata closed. No voting, admission or freshness functions run.
    earlier=dict(closed=True,online=0,renewal=None,pending=None,until=0,beat=0,entries=ex.entries)
    write(public/'certified',raw(earlier))
    bridge=Bridge(public,cache,PIN,ROOM,CAP)
    assert bridge.target()['root']==headers[-2]
    ex.append(dict(doc=dict(chain=target['chain']),manifest=m,root=final),proofs)
    assert ex.entries==rows and ex.pulse['closed'] and not ex.pulse['online']
    assert set(seen)=={'certified',*proofs} and bridge.target()==target
    for key,text in proofs.items():
        assert bridge.fetch(key)==text.encode()
    assert all(bridge.fetch(k) for k in headers)
    with (private/'reader.json').open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==digest
    leaf=sum(seen[k] for k in proofs)
    meta=seen['certified']
    return dict(scope='closed h516, public projection only',original_reader_sha256=digest,
                legacy_reader_bytes=before,incremental_reader_bytes=0,
                four_public_objects_bytes=leaf,certified_bytes=meta,legacy_total=before+leaf+meta,
                incremental_total=leaf+meta,headers=len(headers),tip=target['root'],public_writes=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks required')
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        print(json.dumps(compare(Path(sys.argv[1]),Path(tmp).resolve()),indent=2,sort_keys=True))
