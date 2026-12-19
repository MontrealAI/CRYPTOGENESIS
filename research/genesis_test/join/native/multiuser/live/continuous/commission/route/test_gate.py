"""No operational route. Disposable loopback TLS and a recording front."""
import asyncio
import base64
from hashlib import sha256
import json
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import unittest

from aiohttp import ClientSession, web
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate import Gate, SITE, guard, raw

HOST = 'participant.invalid'
ROOT = 'bafkrei'+'a'*52
SESSION = dict(purpose='continuous-test', launch='pq-only-valueless-v1',
               pins=dict(height=1, chain='fixture', cid=ROOT))
ROOM = sha256(raw(SESSION)).hexdigest()
SUBMIT, TURN, FEED = ('/'+k+'/'+ROOM for k in ('submit', 'turn', 'feed'))
TOKEN = {'X-TEST-Turn': 'c'*48, 'Content-Type': 'application/json'}


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        self.key = Ed25519PrivateKey.generate()
        self.g = self.reopen()

    def reopen(self):
        return Gate(self.tmp/'state', HOST, SESSION, ROOM, self.key)

    def test_renew(self):
        self.g.initialize(100, 1000000)
        self.g.mode('read')
        def get(now):
            return self.reopen().reserve(now, 16384, False, True)[1]
        for now, expected in [(1, 1), (30000, 1), (30001, 2)]:
            e = json.loads(get(now))
            b = e['body']
            self.key.public_key().verify(base64.b64decode(e['signature']), raw(b))
            self.assertEqual(b['gateways'], ['https://'+HOST])
            self.assertEqual(b['version'], expected)
            self.assertEqual(b['expires']-b['issued'], 120000)
            self.assertEqual(b['room'], ROOM)
        with self.assertRaises(ValueError):
            get(30000)
        with self.assertRaises(FileExistsError):
            self.g.initialize(100, 1000000)

    def test_requests(self):
        with self.assertRaises(ValueError):
            self.g.mode('payments')
        self.g.initialize(1, 1000000)
        self.g.mode('read')
        self.g.reserve(1, 10, False, False)
        with self.assertRaises(ValueError):
            self.reopen().reserve(10000, 10, False, False)

    def test_roles(self):
        def create(extra):
            return Gate(self.tmp/'state', HOST, SESSION, ROOM, self.key,
                        gateways=('alternate.invalid',), mirrors=extra)
        for invalid in [(HOST,), ('alternate.invalid',), ('duplicate.invalid',)*2,
                        ('observer.local',), tuple(f'p{i}.invalid' for i in range(5))]:
            with self.assertRaises(ValueError):
                create(invalid)
        g = create(('observer.invalid',))
        g.initialize(2, 20000)
        g.mode('read')
        body = json.loads(g.reserve(1, 16384, False, True)[1])['body']
        self.assertEqual(body['gateways'], ['https://'+HOST, 'https://alternate.invalid'])
        self.assertEqual(body['proofs'], body['gateways']+['https://observer.invalid'])
        self.assertEqual(json.loads(g.trust)['bootstrap'], body['proofs'])
        swapped = Gate(self.tmp/'state', HOST, SESSION, ROOM, self.key,
                       mirrors=('alternate.invalid', 'observer.invalid'))
        self.assertEqual(swapped.pin, g.pin)
        with self.assertRaises(ValueError):
            swapped.reserve(2, 1, False, True)
        with self.assertRaises(ValueError):
            swapped.mode('payments')
        guard(g, 8872, authority='alternate.invalid')
        with self.assertRaises(ValueError):
            guard(g, 8872, authority='observer.invalid')

    def test_rate(self):
        self.g.initialize(100, 1000000)
        self.g.mode('payments')
        for _ in range(8):
            self.g.reserve(2000, 4096, True, False)
        with self.assertRaises(web.HTTPTooManyRequests):
            self.reopen().reserve(2999, 4096, True, False)
        self.g.reserve(3000, 4096, True, False)

    async def test_storage(self):
        self.g.initialize(8, 11)
        self.g.mode('payments')
        async def attempt():
            try:
                await asyncio.to_thread(self.reopen().reserve, 1, 4, True, False)
                return True
            except ValueError:
                return False
        self.assertEqual(sum(await asyncio.gather(*(attempt() for _ in range(6)))), 2)
        with self.assertRaises(ValueError):
            self.reopen().reserve(2, 4, True, False)
        other = Gate(self.g.path, HOST, SESSION, ROOM, Ed25519PrivateKey.generate())
        with self.assertRaises(ValueError):
            other.reserve(2, 1, False, False)

    async def test_tls(self):
        cert, key = self.tmp/'cert', self.tmp/'key'
        subprocess.run(['openssl', 'req', '-new', '-x509', '-newkey', 'ed25519', '-nodes',
                        '-days', '1', '-subj', '/CN='+HOST, '-addext', 'subjectAltName=DNS:'+HOST,
                        '-keyout', key, '-out', cert], check=True, stderr=subprocess.PIPE)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        trust = ssl.create_default_context(cafile=cert)
        self.g.initialize(100, 4000000)
        calls = []

        async def front(req):
            calls.append((req.path, req.headers.get('Host'), req.headers.get('Origin'), await req.read()))
            if req.path == FEED:
                return web.json_response(dict(closed=False, online=3, until=1000))
            if req.path == SUBMIT:
                return web.Response(status=503)
            return web.Response(body=b'{}')

        app = web.Application(middlewares=[guard(self.g, 8871)])
        app.router.add_route('*', '/{rest:.*}', front)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        site = web.TCPSite(runner, '127.0.0.1', 0, ssl_context=ctx)
        await site.start()
        url = 'https://127.0.0.1:'+str(runner.addresses[0][1])
        async with ClientSession(trust_env=False) as client:
            async def send(path, expected, method='GET', payload=None, **extra):
                headers = {'Origin': SITE, 'Host': HOST, **extra}
                async with client.request(method, url+path, headers=headers, data=payload,
                                          ssl=trust, server_hostname=HOST, allow_redirects=False) as r:
                    self.assertEqual(r.status, expected, path)
                    if expected in (200, 204):
                        self.assertEqual(r.headers['Access-Control-Allow-Origin'], SITE)
                        self.assertEqual(r.headers['Cache-Control'], 'no-store')
                    return await r.read()

            await send('/routes.json', 503)
            self.g.mode('read')
            await send('/routes.json', 200)
            await send(TURN, 503, 'POST')
            await send('/', 403)
            await send('/trust.json', 403)
            await send(FEED+'?format=v1', 403)
            await send(FEED, 403, Origin='https://other.invalid')
            await send(FEED, 403, Cookie='unused')
            self.assertEqual(calls, [])
            self.assertTrue(json.loads(await send(FEED, 200))['closed'])
            await send('/ipfs/'+ROOT+'?format=raw', 200)
            self.g.mode('payments')
            await send(SUBMIT, 204, 'OPTIONS', **{'Access-Control-Request-Method': 'POST',
                       'Access-Control-Request-Headers': 'content-type,x-test-turn'})
            await send(SUBMIT, 403, 'POST', b'{}')
            await send(SUBMIT, 413, 'POST', b'x'*128001, **TOKEN)
            await send(TURN, 200, 'POST')
            await send(SUBMIT, 503, 'POST', b'{}', **TOKEN)
            self.assertEqual(calls[-1], (SUBMIT, 'localhost:8871', 'https://localhost:8871', b'{}'))
            self.assertEqual(len(calls), 4)
            self.reopen().mode('off')
            await send(TURN, 503, 'POST')
            await send(FEED, 503)
            self.assertEqual(len(calls), 4)


if __name__ == '__main__':
    unittest.main()
