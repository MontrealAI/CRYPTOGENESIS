"""Test a late reply at the actual TEST timeout, with a real publisher and no signer."""
import ast
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]),str(HERE.parents[1])]
from pulse import candidate
from gateway import publisher_present, raw


async def check(service):
    code=candidate(service.read_bytes())
    exchange=service.with_name('exchange.py')
    assert sha256(exchange.read_bytes()).hexdigest() in {
        '1756b9d8161840d8a9afb1b09245dab31c0c6f8445b2a5e7fd10fc188cc38277',
        '9ae83542b0059342b057f3f602ba1d3ed31d0c80cb4e73d147a94de9bba7b45b'}
    module=ast.parse(code)
    selected=[f for f in module.body if getattr(f,'name',None) in ('require','quorum_pulse','maintain')]
    assert len(selected)==3
    scope=dict(asyncio=asyncio,os=os,history=SimpleNamespace(retained_anchor=lambda v:v))
    exec(compile(ast.Module(body=selected,type_ignores=[]),'service','exec'),scope)
    transport={}
    exec(compile(exchange.read_bytes(),'exchange','exec'),transport)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        folder=root/'dummy'
        path=root/'spool'
        for p in (folder,path/'in',path/'out'):
            p.mkdir(parents=True,mode=0o700)
        channel=transport['Exchange'](path,folder,Path.write_bytes)
        generation=channel.bind()
        channel.pulse=dict(online=3,closed=False,publisher=generation,pending=None)
        channel.emit('feed',raw(channel.pulse))
        assert publisher_present(channel.out,generation)
        calls=[]
        async def late(query):
            calls.append(query)
            await asyncio.sleep(31)
            assert not publisher_present(channel.out,generation)
            feed=json.loads((channel.out/'feed').read_bytes())
            assert feed['closed'] and feed['online']==0
            return ['tip']*3
        saved=dict(doc=dict(checkpoints=[dict(statement=dict(block_id='tip',height=11))]))
        try:
            rotate=await scope['maintain'](SimpleNamespace(evaluate=late),saved,asyncio.Event(),folder,
                                           exchange=channel)
        finally:
            channel.close()
        assert rotate is False and calls==["call(active,'ping_seat')"]
        assert not (folder/'freshness').exists() and not publisher_present(channel.out,generation)
        print('PASS late matching reply, publisher closed, single read, no renewal, no rotation')


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0:
        raise SystemExit('Use an unprivileged isolated test')
    os.umask(0o077)
    asyncio.run(check(Path(sys.argv[1])))
