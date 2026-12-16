"""Run with the extracted JOIN-1-96-TEST archive. No signing materials."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
from aiohttp import web
from aiohttp.test_utils import TestServer, TestClient
from gateway import gateway, descriptor, sha
def configure(cert,key):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert,key)
    return context
from proof_mirror import pull, reader, prefix, audit, require, local, cid, raw

FIRST = 'bafkreigg4btqr4nsqs4xh7vedxo4d55cccoogdh47i6ydryhxvjde5uyra'
LAST = 'bafkreiguw54fsd4hiqy2wp3h2oweom6owd3dhbepsk2kpdws3z7qi3e2d4'


async def run(source, work):
    index = json.loads((source/'index.json').read_bytes())
    require(len(index)==96 and index[0]['cid']==FIRST and index[-1]['cid']==LAST, 'Fixture')
    pins = {k:index[0][k] for k in ('height','tip','head','cid','chain','pin')}
    out, archive = work/'out', work/'mirror'
    shutil.copytree(source/'blocks',out)
    m = json.loads(local(out,LAST))
    (out/'pins').write_bytes(raw(pins))
    client = work/'empty'
    client.mkdir()
    key, cert = work/'test.key', work/'test.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=localhost',
                    '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',key,'-out',cert],
                   check=True,stderr=subprocess.DEVNULL)
    sock = socket.socket()
    sock.bind(('127.0.0.1',0))
    origin = 'https://localhost:'+str(sock.getsockname()[1])
    room = sha(descriptor(pins,origin))
    host = web.AppRunner(gateway(client,work,origin,expected_room=room),access_log=None)
    await host.setup()
    await web.SockSite(host,sock,ssl_context=configure(cert,key)).start()
    try:
        for height in (41,96):
            entries = [dict(height=i,chain=pins['chain'],cid=cid(prefix(m,i))) for i in range(1,height+1)]
            (out/'feed').write_bytes(raw(dict(entries=entries,closed=True,online=0,beat=0,until=0)))
            result = await pull(archive,origin,room,80<<20,context=ssl.create_default_context(cafile=cert))
            require(result['root']==index[height-1]['cid'] and result['objects']==4*height+1,'Incomplete')
            print(json.dumps(result),flush=True)
    finally:
        await host.cleanup()
    shutil.rmtree(out)
    if os.getenv('TEST_HELIA')=='1':
        tool = ['node',str(Path(__file__).resolve().parents[1]/'pin_history.mjs')]
        a = subprocess.check_output(tool+['pin',work/'store',archive])
        b = subprocess.check_output(tool+['check',work/'store',LAST])
        require(json.loads(a)==json.loads(b),'Pin loss')
        print('Helia',b.decode().strip())
    async with TestClient(TestServer(reader(archive))) as replica:
        for h in (1,41,96):
            root = index[h-1]['cid']
            r = await replica.get('/ipfs/'+root)
            data = await r.read()
            require(r.status==200 and cid(data)==root, 'Root')
            receipt = json.loads(data)['receipts'][-1]
            r = await replica.get('/ipfs/'+receipt)
            buf = await r.read()
            require(r.status==200 and cid(buf)==receipt==m['receipts'][h-1] and
                    sha(raw(json.loads(buf)[0]))==index[h-1]['settlement'],'Receipt')
            print(h,root,receipt,index[h-1]['id'],flush=True)
    result = audit(archive,pins,LAST)
    require(result['last']==[index[-1]['id']] and result['tip']==index[-1]['tip'],'Tip')
    print(json.dumps(result),flush=True)
    (archive/m['checkpoints'][40]).unlink()
    try:
        audit(archive,pins,LAST)
    except ValueError as exc:
        require('Missing archived object' in str(exc),'Wrong failure')
        print('PASS · missing checkpoint rejected with head intact')
    else:
        raise AssertionError('Missing checkpoint accepted')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        asyncio.run(run(Path(sys.argv[1]),Path(work)))
