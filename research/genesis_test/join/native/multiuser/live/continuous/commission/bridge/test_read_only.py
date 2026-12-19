"""Exercise a new HTTPS listener against a disposable export of the pinned 13-block room."""
import asyncio
from hashlib import sha256
import json
import lzma
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest
from aiohttp import ClientSession, web

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host')]
from edge import linked_front as link
from read_only import application, enable, inventory, MAX

HOST='observer.invalid'
ORIGIN='https://montrealai.github.io'


class Observer(unittest.IsolatedAsyncioTestCase):
    async def test_delivery(self):
        packed=(HERE.parent/'sustain/evidence/height13.json.xz').read_bytes()
        self.assertEqual(sha256(packed).hexdigest(),'af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7')
        objects=json.loads(lzma.decompress(packed))
        self.assertEqual(len(objects),53)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            out=root/'public'
            out.mkdir()
            for key,value in objects.items():
                self.assertEqual(link.cid(value.encode()),key)
                (out/key).write_bytes(value.encode())
            key=next(iter(objects))
            extra=link.cid(b'not approved')
            (out/extra).write_bytes(b'not approved')
            db=root/'quota'
            inventory(db, objects, 56, 55*MAX)
            cert=root/'server.pem'
            tlskey=root/'server.key'
            subprocess.run(['openssl','req','-new','-x509','-newkey','ed25519','-nodes',
                            '-days','1','-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,
                            '-keyout',tlskey,'-out',cert], check=True,stderr=subprocess.PIPE)
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,tlskey)
            trust=ssl.create_default_context(cafile=cert)

            async def boot():
                runner=web.AppRunner(application(out,db,HOST,ORIGIN),access_log=None)
                await runner.setup()
                self.addAsyncCleanup(runner.cleanup)
                site=web.TCPSite(runner,'127.0.0.1',0,ssl_context=ctx)
                await site.start()
                return runner,'https://127.0.0.1:'+str(runner.addresses[0][1])

            runner,url=await boot()
            async with ClientSession(trust_env=False) as client:
                async def request(path,status,method='GET',**headers):
                    async with client.request(method,url+path,headers={'Host':HOST,'Origin':ORIGIN,**headers},
                                server_hostname=HOST,ssl=trust,allow_redirects=False) as r:
                        self.assertEqual(r.status,status,path)
                        return await r.read()
                path='/ipfs/'+key
                await request(path,503)
                enable(db,True)
                for p in ('/','/admin','/routes.json','/feed/x','/api/v0/id','/validator','/submit/x'):
                    await request(p,404)
                await request(path,405,'POST')
                await request(path,403,Origin='https://other.invalid')
                await request(path,403,Host='other.invalid')
                await request(path+'?format=car',403)
                await request('/ipfs/'+extra,404)
                (out/key).write_bytes(b'broken')
                await request(path,503)
                (out/key).write_bytes(objects[key].encode())
                enable(db,False)
                await request(path,503)
                await runner.cleanup()
                runner,url=await boot()
                await request(path,503)
                enable(db,True)
                for i,k in enumerate(objects):
                    if i==27:
                        await asyncio.sleep(1.05)
                    data=await request('/ipfs/'+k+'?format=raw',200)
                    self.assertEqual(link.cid(data),k)
                await runner.cleanup()
                runner,url=await boot()
                await request(path,200)
                await request(path,503)
                db.unlink()
                await request(path,503)
                self.assertFalse(db.exists())


if __name__=='__main__':
    unittest.main()
