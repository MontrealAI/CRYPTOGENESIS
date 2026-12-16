"""Offline-only Helia import, full process exit and retrieval into an empty directory."""
import asyncio
import hashlib
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from aiohttp import ClientSession, DummyCookieJar
from compose import here
from rehearsal import Route
from prefix import audit
from reconcile import cid, reconstruct


async def restore(source, tmp):
    run,doc,n=reconstruct(source)
    del doc
    blocks=source/'blocks'
    assert len(list(blocks.iterdir()))==n
    clean=tmp/'reader'
    clean.mkdir()
    for name in ['anchor.json','run.json']:
        shutil.copy(source/name,clean/name)
    store=tmp/'ipfs'
    writer=await Route().start(store,blocks)
    try:
        for row in run['blocks']:
            pin=await writer.ask(dict(height=row['height'],cid=row['cid'],ids=[],requests=[]))
            assert pin['pinned']==3*row['height']+2
    finally:
        await writer.close()
    assert writer.proc.returncode==0
    # The new process receives only the surviving datastore and an empty source.
    # It must serve the raw content with its original pins. No second import.
    empty=tmp/'empty'
    empty.mkdir()
    reader=await Route().start(store,empty)
    out=clean/'blocks'
    out.mkdir()
    total=0
    try:
        async with ClientSession(cookie_jar=DummyCookieJar(),trust_env=False) as http:
            async def fetch(key):
                nonlocal total
                assert len(key)==59 and key.isalnum()
                if (out/key).exists():
                    return json.loads((out/key).read_bytes())
                async with http.get(reader.url+'/ipfs/'+key+'?format=raw',
                        headers={'Cache-Control':'no-cache'},allow_redirects=False) as r:
                    assert r.status==200 and r.headers.get('Cache-Control')=='no-store'
                    raw=await r.read()
                    assert len(raw)<=1048576 and cid(raw)==key
                total+=len(raw)
                (out/key).write_bytes(raw)
                return json.loads(raw)
            for row in run['blocks']:
                manifest=await fetch(row['cid'])
                for key in [manifest['profile'],*manifest['seals'],*manifest['receipts'],*manifest['checkpoints']]:
                    if not (out/key).exists():
                        await fetch(key)
            missing=cid(b'no such proof')
            async with http.get(reader.url+'/ipfs/'+missing+'?format=raw',allow_redirects=False) as r:
                assert r.status==503
        stats=await reader.ask(dict(stats=True))
        assert len(list(out.iterdir()))==stats['reads']==n
        assert not list(empty.iterdir())
    finally:
        await reader.close()
    assert reader.proc.returncode==0
    restored=audit(clean)
    assert restored==audit(source)
    return dict(scope='One Linux host, new Helia process, previous store, no import source',
                bytes=total,verified=n,unknownRefused=True,recovered=restored)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    with TemporaryDirectory() as tmp:
        result=asyncio.run(restore(Path(sys.argv[1]).resolve(),Path(tmp)))
        Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+'\n')
        print(result['verified'],result['bytes'])
