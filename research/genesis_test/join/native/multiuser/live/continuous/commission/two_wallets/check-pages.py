"""Run with python - < check-pages.py from a staged live/ with env.sh sourced."""
import asyncio
from pathlib import Path
import tempfile

from aiohttp.test_utils import TestClient, TestServer
from testnet import Index, gateway


async def test():
    with tempfile.TemporaryDirectory() as d:
        db = Index(Path(d))
        with db:
            db.handle.executemany('insert into blocks values (?,?,?,?)',
                                  [(i, str(i), str(i), b'') for i in range(1, 33)])
        app = gateway(8892, None, db, None, [], None, {})
        async with TestClient(TestServer(app)) as client:
            for path, code in [('', 200), ('/8', 200), ('/16', 200), ('/24', 200),
                               ('/17', 200), ('/50', 404), ('/0', 403), ('/08', 403), ('/8?x', 403)]:
                r = await client.get('/feed/test'+path, headers={
                    'Host': 'localhost:8892', 'Origin': 'https://localhost:8875'})
                assert r.status == code, (path, r.status)
                if code == 200:
                    x = await r.json()
                    h = int(path[1:] or '32')
                    assert x == dict(height=h, cid=str(h), tail=list(map(str, range(h-7, h+1))))
        db.handle.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    asyncio.run(test())
    print('PASS nine feed route checks')
