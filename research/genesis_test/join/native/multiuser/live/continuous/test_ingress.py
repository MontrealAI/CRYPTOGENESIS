"""Local TLS only. No public DNS, system trust changes or signer access."""
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import unittest

from aiohttp import web,ClientSession
from gateway import check_origin,descriptor,gateway,sha
from ingress import configure,pinned
from verify import HERE,read,raw,cid


class Origin(unittest.TestCase):
    def test_origin(self):
        self.assertEqual(check_origin('https://room.test'),443)
        for origin in ('http://room.test','https://bad/.','https://u@room.test',
                       'https://room.test/','https://room.test:443','https://room.test?x=1',
                       'https://Room.Test','https://a..test','https://room.test:65536',
                       'https://room.test#abc'):
            with self.assertRaises(ValueError):
                check_origin(origin)

    def test_no_unpinned_https(self):
        with self.assertRaises(ValueError):
            gateway(Path('.'),Path('.'),'https://room.test')


@unittest.skipUnless(os.environ.get('TEST_ROOM_CLIENT'),'Set TEST_ROOM_CLIENT to the assembled client')
class LocalTLS(unittest.IsolatedAsyncioTestCase):
    async def test_rollover(self):
        await self.rollover(Path(os.environ['TEST_ROOM_CLIENT']), False)

    @unittest.skipUnless(os.environ.get('TEST_WORK_CLIENT'), 'Set TEST_WORK_CLIENT for Job TLS')
    async def test_work_rollover(self):
        await self.rollover(Path(os.environ['TEST_WORK_CLIENT']), True)

    async def rollover(self,client,work_ui):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        work=Path(directory.name)
        out=work/'out'
        out.mkdir()
        data=read(HERE/'evidence/flow.json.xz')
        origin='https://room.test'
        digest=sha(descriptor(data['pins'],origin))
        (out/'pins').write_bytes(raw(data['pins']))
        root=json.loads((HERE/'evidence/flow.json').read_bytes())['events'][9]['root']
        manifest=json.loads(data['blocks'][root])
        key=manifest['receipts'][-1]
        (out/key).write_bytes(data['blocks'][key].encode())
        with self.assertRaisesRegex(ValueError,'Unexpected participant'):
            pinned(client,work,origin,digest,work_ui=not work_ui)
        with self.assertRaisesRegex(ValueError,'Unexpected TEST chain'):
            pinned(client,work,'https://second.test',digest,work_ui=work_ui)
        with self.assertRaisesRegex(ValueError,'Unexpected participant'):
            pinned(out,work,origin,digest,work_ui=work_ui)
        (out/'pins').write_bytes(raw(dict(data['pins'],chain='changed')))
        with self.assertRaisesRegex(ValueError,'Unexpected TEST chain'):
            pinned(client,work,origin,digest,work_ui=work_ui)
        (out/'pins').write_bytes(raw(data['pins']))
        fingerprints=[]
        sessions=[]
        for i in range(2):
            cert=work/'local.pem'
            secret=work/'local.key'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes',
                '-subj','/CN=room.test','-addext','subjectAltName=DNS:room.test',
                '-days','1','-keyout',secret,'-out',cert],check=True,stderr=subprocess.DEVNULL)
            fingerprints.append(sha(cert.read_bytes()))
            app=pinned(client,work,origin,digest,work_ui=work_ui)
            server=web.AppRunner(app,access_log=None)
            await server.setup()
            try:
                site=web.TCPSite(server,'127.0.0.1',0,ssl_context=configure(cert,secret))
                await site.start()
                base='https://127.0.0.1:'+str(server.addresses[0][1])
                context=ssl.create_default_context(cafile=str(cert))
                async with ClientSession(base,headers={'Host':'room.test'}) as c:
                    async def get(route,**kw):
                        return await c.get(route,ssl=context,server_hostname='room.test',**kw)
                    self.assertEqual((await get('/')).status,200)
                    self.assertEqual((await (await get('/current')).json())['room'],digest)
                    sessions.append(await (await get('/session/'+digest)).read())
                    self.assertEqual(sha(sessions[-1]),digest)
                    self.assertNotIn('expiry',json.loads(sessions[-1]))
                    self.assertEqual((await get('/feed/'+digest)).status,503)
                    self.assertEqual(cid(await (await get('/ipfs/'+key)).read()),key)
                    item={'body':{}}
                    r=await c.post('/submit/'+digest,ssl=context,server_hostname='room.test',
                        headers={'Origin':origin},json=dict(item=item,key='intent',id=sha(raw(item))))
                    self.assertEqual(r.status,503)
                    self.assertEqual((await get('/current',headers={'Host':'other.test'})).status,403)
            finally:
                await server.cleanup()
        self.assertNotEqual(*fingerprints)
        self.assertEqual(*sessions)
