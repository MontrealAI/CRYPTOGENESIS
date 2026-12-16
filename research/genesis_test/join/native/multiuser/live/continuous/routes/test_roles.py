"""Keyless HTTP role isolation and alternate transport checks on real TEST evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import lzma
import socket
import ssl
import subprocess
import unittest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from exercise import cid, raw, sha
from gateway import descriptor
from ingress import configure
from proof_mirror import audit, pull
from routes.node import node

HERE=Path(__file__).resolve().parent


class Roles(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path=Path(work.name)
        self.origin='https://test.invalid'
        self.data=json.loads(lzma.decompress((HERE/'evidence/room7.json.xz').read_bytes()))
        self.pins=self.data['pins']
        self.room=sha(descriptor(self.pins,self.origin))

    async def test_opt_in(self):
        with self.assertRaises(ValueError):
            node(self.origin,self.room)
        directory=self.path/'routes.json'
        directory.write_text('{}')
        async with TestClient(TestServer(node(self.origin,self.room,directory=directory))) as c:
            self.assertEqual((await c.get('/routes.json')).status,200)
            self.assertEqual((await c.get('/routes.json',headers={'Origin':'https://other.invalid'})).status,403)
            for url in ('/mesh','/feed/'+self.room,'/session/'+self.room,'/ipfs/'+self.pins['cid'],'/'):
                self.assertEqual((await c.get(url)).status,404)
            self.assertEqual((await c.post('/submit/'+self.room)).status,404)

    async def test_mirror_only(self):
        key=self.pins['cid']
        (self.path/key).write_text(self.data['blocks'][key])
        async with TestClient(TestServer(node(self.origin,self.room,mirror=self.path))) as c:
            self.assertEqual(cid(await (await c.get('/ipfs/'+key)).read()),key)
            for url in ('/mesh','/feed/'+self.room,'/session/'+self.room,'/routes.json','/ipfs/head'):
                self.assertEqual((await c.get(url)).status,404)
            self.assertEqual((await c.post('/submit/'+self.room)).status,404)

    async def test_alternate_https(self):
        out=self.path/'out'
        out.mkdir()
        (out/'pins').write_bytes(raw(self.pins))
        for key,buf in self.data['blocks'].items():
            (out/key).write_text(buf)
        entries=[]
        for key,buf in self.data['blocks'].items():
            if '"schema":"join-native-history-1"' in buf:
                entries.append(dict(cid=key,height=len(json.loads(buf)['seals']),chain=self.pins['chain']))
        entries.sort(key=lambda row:row['height'])
        (out/'feed').write_bytes(raw(dict(entries=entries,closed=True,until=0,beat=0,online=0)))
        cert,key=self.path/'cert',self.path/'key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=localhost',
                        '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',key,'-out',cert],
                       check=True,stderr=subprocess.DEVNULL)
        sock=socket.socket()
        sock.bind(('127.0.0.1',0))
        target='https://localhost:'+str(sock.getsockname()[1])
        app=web.AppRunner(node(self.origin,self.room,spool=self.path),access_log=None)
        await app.setup()
        await web.SockSite(app,sock,ssl_context=configure(cert,key)).start()
        cold=self.path/'cold'
        try:
            result=await pull(cold,self.origin,self.room,8<<20,transport=target,
                              context=ssl.create_default_context(cafile=cert))
        finally:
            await app.cleanup()
        self.assertEqual(result['objects'],29)
        self.assertEqual(audit(cold,self.pins,self.data['root'])['height'],7)
        (cold/entries[1]['cid']).unlink()
        with self.assertRaisesRegex(ValueError,'Missing archived object'):
            audit(cold,self.pins,self.data['root'])
