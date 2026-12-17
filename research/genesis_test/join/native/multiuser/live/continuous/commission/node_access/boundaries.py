"""Assertions against the NEW loopback rehearsal only, before wallets exist."""
import socket
import ssl
from aiohttp import ClientSession, ClientTimeout, TCPConnector, DummyCookieJar


async def check_routes(root, room):
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.load_verify_locations(cafile=root/'server.pem')
    conn = TCPConnector(ssl=tls, family=socket.AF_INET)
    origin = 'https://localhost:8873'
    turn = '/turn/'+room
    submit = '/submit/'+room
    async with ClientSession(connector=conn, cookie_jar=DummyCookieJar(), trust_env=False,
                             timeout=ClientTimeout(total=5)) as session:
        async def request(port, path, code, method='POST', **headers):
            # AI_ADDRCONFIG can refuse even localhost with only lo available.
            # Dial the fixture's exact bind address, preserving TLS name and Host.
            async with session.request(method, 'https://127.0.0.1:'+str(port)+path,
                                       server_hostname='localhost', allow_redirects=False,
                                       headers={'Host': 'localhost:'+str(port),
                                                'Origin':origin, **headers}) as r:
                if r.status != code or 'Access-Control-Allow-Credentials' in r.headers:
                    raise ValueError('Unexpected access boundary')
                actual = r.headers.get('Access-Control-Allow-Origin')
                if actual != (None if code == 403 else origin):
                    raise ValueError('Unexpected origin response')
                if code == 200:
                    return (await r.json())['turn']

        await request(8873, turn, 403)
        await request(8874, turn, 403)
        await request(8874, '/feed/'+room, 403, 'GET')
        for node, other in ((8871, 8872), (8872, 8871)):
            await request(node, '/', 403, 'GET')
            await request(node, turn, 403, Origin='https://localhost:8874')
            await request(node, turn, 403, Cookie='test=unused')
            await request(node, submit, 403)
            await request(node, submit, 403, 'OPTIONS', **{
                'Access-Control-Request-Method':'POST', 'Access-Control-Request-Headers':'Authorization'})
            await request(node, submit, 204, 'OPTIONS', **{
                'Access-Control-Request-Method':'POST',
                'Access-Control-Request-Headers':'content-type, x-test-turn'})
            token = await request(node, turn, 200)
            await request(other, turn, 429)
            await request(node, turn, 204, **{'X-TEST-Turn':token})
