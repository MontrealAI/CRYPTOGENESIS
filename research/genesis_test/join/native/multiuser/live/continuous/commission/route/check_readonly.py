"""Only localhost TLS with a disposable .invalid authority and no operational inputs."""
import asyncio,json,ssl,sys,tempfile,subprocess
from pathlib import Path
from hashlib import sha256
from contextlib import closing
from aiohttp import ClientSession
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readonly import load, verify, start, FIRST, LAST, HOST, Gate, raw
from gate import SITE

async def check(kit,source,work):
    export=work/'approved'
    report=verify(kit,source,export)
    records,chain=load(export)
    assert report['chain']==chain
    session=dict(purpose='continuous-test',launch='pq-only-valueless-v1',pins=dict(height=1,chain=chain,cid=FIRST))
    room=sha256(raw(session)).hexdigest()
    gate=Gate(work/'budget',HOST,session,room,Ed25519PrivateKey.generate())
    gate.initialize(64,64<<20)
    cert,key=work/'cert',work/'tls-key'
    subprocess.run(['openssl','req','-new','-x509','-newkey','ed25519','-nodes','-days','1',
        '-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,'-keyout',key,'-out',cert],
        check=True,stderr=subprocess.PIPE)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert,key)
    trust=ssl.create_default_context(cafile=cert)
    runner=await start(gate,records,ctx,private_test=True)
    host,port=runner.addresses[0]
    assert host=='127.0.0.1'
    replica=work/'received'
    replica.mkdir()
    denied=0
    async with ClientSession(trust_env=False) as client:
        async def get(path,expected,method='GET'):
            async with client.request(method,f'https://127.0.0.1:{port}'+path,ssl=trust,server_hostname=HOST,
                    headers={'Host':HOST,'Origin':SITE},allow_redirects=False) as response:
                assert response.status==expected,(path,response.status)
                return await response.read()
        try:
            await get('/ipfs/'+FIRST,503)
            gate.mode('read')
            for method,path in [('POST','/turn/'+room),('POST','/submit/'+room),('POST','/ipfs/'+LAST),
                                ('GET','/routes.json'),('GET','/feed/'+room),('GET','/admin'),
                                ('GET','/api/v0/pin/ls'),('GET','/wallet.html'),('GET','/validator')]:
                await get(path,403,method)
                denied+=1
            for k,b in records.items():
                received=await get('/ipfs/'+k+'?format=raw',200)
                assert received==b
                (replica/k).write_bytes(received)
            gate.mode('off')
            await get('/ipfs/'+LAST,503)
        finally:
            await runner.cleanup()
    try:
        _,w=await asyncio.open_connection(host,port)
    except ConnectionRefusedError:pass
    else:
        w.close()
        raise AssertionError('Still listening')
    assert verify(kit,replica,work/'recovered')==report
    with closing(gate.open()) as db:
        assert db.execute('select mode,requests,payload from state').fetchone()==('off',11,11<<20)
    print(json.dumps(dict(objects=len(records),payload=sum(map(len,records.values())),refused=denied,
          closed=True,replayed_after_stop=True,public=False,live_consensus_tested=False)))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(check(*map(Path,sys.argv[1:]),Path(d)))
