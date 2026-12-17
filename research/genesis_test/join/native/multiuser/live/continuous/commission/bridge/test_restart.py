"""TEST only. Restart a disposable proof listener once after process loss."""
import asyncio
import json
import lzma
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile

from aiohttp import ClientSession, web

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host')]
from edge import linked_front as link
from read_only import application, enable, inventory, MAX

HOST='observer.invalid'
ORIGIN='https://montrealai.github.io'


async def child():
    root=Path.cwd()
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(root/'server.pem',root/'server.key')
    runner=web.AppRunner(application(root/'public',root/'quota',HOST,ORIGIN),access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner,'127.0.0.1',0,ssl_context=ctx).start()
        print(runner.addresses[0][1],flush=True)
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def trial(root):
    source=(HERE.parent/'sustain/evidence/height13.json.xz').read_bytes()
    assert link.sha(source)=='af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7'
    key='bafkreidogxtas2t43hziy2nxejcohs6xhqvrpyaas4s6gvu4guhgqk63ka'
    data=json.loads(lzma.decompress(source))[key].encode()
    assert link.cid(data)==key
    (root/'public').mkdir()
    (root/'public'/key).write_bytes(data)
    db=root/'quota'
    inventory(db,[key],2,2*MAX)
    enable(db,True)
    subprocess.run(['openssl','req','-new','-x509','-newkey','ed25519','-nodes',
                    '-days','1','-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,
                    '-keyout',root/'server.key','-out',root/'server.pem'],check=True,stderr=subprocess.PIPE)
    trust=ssl.create_default_context(cafile=root/'server.pem')
    started=asyncio.Queue()

    async def supervise():
        for attempt in range(2):
            proc=await asyncio.create_subprocess_exec(sys.executable,'-I','-B',str(HERE/'test_restart.py'),
                 '--disposable-child',cwd=root,stdout=asyncio.subprocess.PIPE,
                 env={'PATH':os.environ['PATH'],'HOME':str(root)})
            try:
                port=int(await asyncio.wait_for(proc.stdout.readline(),30))
                await started.put((proc,port))
                if await proc.wait()==0:
                    return
            finally:
                if proc.returncode is None:
                    proc.terminate()
                    await proc.wait()
            await asyncio.sleep(.25)

    supervisor=asyncio.create_task(supervise())
    try:
        async with ClientSession(trust_env=False) as client:
            async def read(port,status):
                async with client.get('https://127.0.0.1:'+str(port)+'/ipfs/'+key,
                       ssl=trust,server_hostname=HOST,headers={'Origin':ORIGIN,'Host':HOST}) as r:
                    assert r.status==status
                    if status==200:
                        assert await r.read()==data
            proc,p=await asyncio.wait_for(started.get(),40)
            await read(p,200)
            proc.kill()
            second,q=await asyncio.wait_for(started.get(),40)
            assert proc.pid!=second.pid
            enable(db,False)
            await read(q,503)
            enable(db,True)
            await read(q,200)
            await read(q,503)
            print('PASS process loss, bounded automatic restart, operator stop and persistent two-read quota')
    finally:
        supervisor.cancel()
        await asyncio.gather(supervisor,return_exceptions=True)


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0:
        raise SystemExit('Unprivileged TEST only')
    if sys.argv[1:]==['--disposable-child']:
        asyncio.run(child())
    elif not sys.argv[1:]:
        with tempfile.TemporaryDirectory() as d:
            asyncio.run(trial(Path(d)))
