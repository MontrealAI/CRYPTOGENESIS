"""Two isolated local stores, real TEST certificates, no signer or browser profile."""
import json
import os
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
import unittest

from aiohttp import web
from aiohttp.test_utils import TestServer, TestClient
from gateway import gateway, descriptor, sha
from ingress import configure
from proof_mirror import pull, reader, prefix
from replica import add_replica
from verify import HERE, raw, cid, read


class Archive(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.archive = self.work / 'keyless'
        self.out = self.work / 'out'
        self.out.mkdir()
        self.client = self.work / 'client'
        self.client.mkdir()
        self.data = read(HERE/'evidence/flow.json.xz')
        self.m = json.loads(self.data['blocks'][self.data['root']])
        self.pins = self.data['pins']
        (self.out/'pins').write_bytes(raw(self.pins))
        for key, buf in self.data['blocks'].items():
            (self.out/key).write_bytes(buf.encode())
        cert, key = self.work/'cert', self.work/'key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes',
                        '-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost',
                        '-days','1','-keyout',key,'-out',cert],check=True,stderr=subprocess.DEVNULL)
        self.trust = ssl.create_default_context(cafile=str(cert))
        import socket
        sock = socket.socket()
        sock.bind(('127.0.0.1',0))
        self.origin = 'https://localhost:' + str(sock.getsockname()[1])
        self.room = sha(descriptor(self.pins, self.origin))
        self.host = web.AppRunner(gateway(self.client, self.work, self.origin,
                                          expected_room=self.room), access_log=None)
        await self.host.setup()
        self.addAsyncCleanup(self.host.cleanup)
        await web.SockSite(self.host, sock, ssl_context=configure(cert,key)).start()

    def feed(self, height):
        entries = [dict(height=i, chain=self.pins['chain'], cid=cid(prefix(self.m,i)))
                   for i in range(1,height+1)]
        (self.out/'feed').write_bytes(raw(dict(entries=entries,closed=True,online=0,until=0,beat=0)))

    async def copy(self, limit=32<<20, room=None):
        return await pull(self.archive,self.origin,room or self.room,limit,context=self.trust)

    async def test_cold_incremental(self):
        self.feed(6)
        first = await self.copy()
        self.assertEqual((first['height'], first['objects']), (6,25))
        self.feed(11)
        receipt = self.m['receipts'][-1]
        (self.out/receipt).unlink()
        with self.assertRaisesRegex(ValueError, 'source unavailable'):
            await self.copy()
        self.assertEqual(json.loads((self.archive/'head').read_bytes())['height'], 6)
        (self.out/receipt).write_text(self.data['blocks'][receipt])
        last = await self.copy()
        self.assertEqual((last['added'], last['fetched'], last['objects']), (20,16,45))
        self.assertEqual(last['root'], self.data['root'])
        self.assertEqual((await self.copy())['fetched'], 0)
        if os.environ.get('TEST_HELIA') == '1':
            tool = ['node', str(HERE/'pin_history.mjs')]
            store = self.work/'helia'
            pinned = json.loads(subprocess.check_output(tool+['pin',store,self.archive]))
            self.assertEqual(pinned, dict(root=last['root'],height=11,objects=45,bytes=last['stored_bytes']))
        self.feed(6)
        with self.assertRaisesRegex(ValueError,'regression'):
            await self.copy()
        await self.host.cleanup()
        if os.environ.get('TEST_HELIA') == '1':
            # A new process receives only the root and store after the origin stops.
            self.assertEqual(json.loads(subprocess.check_output(tool+['check',store,last['root']])),pinned)
        # A different relay has only the public pins. The first source is stopped.
        cold = self.work/'cold'
        (cold/'out').mkdir(parents=True)
        (cold/'out/pins').write_bytes(raw(self.pins))
        async with TestServer(reader(self.archive)) as source:
            app = add_replica(gateway(self.client,cold,'http://127.0.0.1:8764'),source.port)
            async with TestClient(TestServer(app),headers={'Host':'127.0.0.1:8764'}) as relay:
                for key, data in self.data['blocks'].items():
                    r = await relay.get('/ipfs/'+key)
                    self.assertEqual(r.headers['X-Test-Source'],'replica')
                    self.assertEqual(await r.read(), data.encode())
                other = (await (await relay.get('/current')).json())['room']
                self.assertNotEqual(other, self.room)
                self.assertEqual((await relay.get('/feed/'+self.room)).status, 404)
                self.assertEqual((await relay.get('/feed/'+other)).status, 503)
                intent = {'body': {'amount': 7}}
                with self.subTest('Keyless reader has no write authority'):
                    r = await relay.post('/submit/'+other, headers={'Origin':'http://127.0.0.1:8764'},
                                         json=dict(item=intent, key='intent', id=sha(raw(intent))))
                    self.assertEqual(r.status, 503)
                (self.archive/receipt).write_bytes(b'changed')
                self.assertEqual((await relay.get('/ipfs/'+receipt)).status, 503)

    async def test_limits(self):
        self.feed(11)
        with self.assertRaisesRegex(ValueError,'resource limit'):
            await self.copy(100)
        with self.assertRaisesRegex(ValueError,'source unavailable'):
            await self.copy(room='f'*64)
        self.assertFalse((self.archive/'head').exists())

    async def test_valid_cid_invalid_receipt(self):
        # Every CID matches, but the receipt at height 2 belongs to height 1.
        self.m['receipts'][1] = self.m['receipts'][0]
        bad = prefix(self.m, 2)
        (self.out/cid(bad)).write_bytes(bad)
        self.feed(2)
        with self.assertRaisesRegex(ValueError, 'Receipt differs'):
            await self.copy()
        self.assertFalse((self.archive/'head').exists())
        self.assertFalse(list(self.archive.glob('bafk*')))
