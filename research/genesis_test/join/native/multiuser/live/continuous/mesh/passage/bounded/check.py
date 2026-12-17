"""Read-only regression against the archived h516 graph. No listeners or signing roles."""
import asyncio
from contextlib import closing
import gzip
from hashlib import file_digest
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bridge import Bridge, application, encode
from source import Manifest, WINDOW, closed, edge_rows, opened
from linked_front import PARTS, cid, raw, sha

ARCHIVE = 'a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
ROOM = '090da1d6961f058fa615f596a95cbf297dbaa6cafdf734a379df0eb15a6fdabe'
PIN = '43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c'
CAP = 16 << 20


def refuse(fn, *args):
    try:
        fn(*args)
    except (ValueError, OSError):
        return
    raise AssertionError('Unexpected acceptance')


def extract(z, out):
    # Reconstruct exactly the pinned Exchange.project row shape from original object bytes.
    pins = z.read('pins.json')
    assert sha(pins) == PIN
    (out/'pins').write_bytes(pins)
    t = json.loads(z.read('target-516.json'))
    stack, key = [], t['root']
    while key:
        chunk = json.loads(z.read(key))
        assert cid(raw(chunk)) == key
        stack.append((key, chunk))
        key = chunk['previous']
    assert len(stack) == t['height'] == 516
    entries, headers = [], []
    m = dict(schema='join-native-history-1', profile=chunk['profile'], **{k:[] for k in PARTS})
    (out/m['profile']).write_bytes(z.read(m['profile']))
    for h, (k, chunk) in enumerate(reversed(stack), 1):
        headers.append(k)
        assert chunk['height'] == h and chunk['profile'] == m['profile']
        for name in PARTS:
            ref = chunk[name]
            m[name].append(ref)
            b = z.read(ref)
            assert cid(b) == ref
            (out/ref).write_bytes(b)
        tx, = json.loads(z.read(chunk['seals']))['native_block']['body']['transactions']
        buf = raw(m)
        root = cid(buf)
        if root in z.namelist():
            assert z.read(root) == buf
        (out/root).write_bytes(buf)
        entries.append(dict(height=h, chain=t['chain'], cid=root,
                            ids=[sha(raw(tx))], requests=[sha(raw(tx['body']))]))
    assert entries[0]['cid'] == t['first']
    return t, entries, headers, m


def framing(scratch, rows, manifest, pins):
    # Size-only input. No fictitious certificates or advertised target. Parser tests only.
    path = scratch/'layout'
    n = 6144
    full = dict(manifest, **{k:(manifest[k]*12)[:n] for k in PARTS})
    buf = raw(full)
    assert len(buf) > 1 << 20
    path.write_bytes(buf)
    with opened(path) as (fd, size):
        m = Manifest(fd, size, n)
        assert m.prefix(n) == cid(buf) and m.prefix(516) == rows[-1]['cid']
        for start in range(0, n, 128):
            for i, proof in enumerate(m.page(start, start+128), start):
                assert all(proof[k] == full[k][i] for k in PARTS)
    frame = raw(dict(closed(), entries=[dict(rows[i % len(rows)], height=i+1) for i in range(n)]))
    path.write_bytes(frame)
    assert len(frame) > 1 << 20 and edge_rows(path, pins)[1]['height'] == n
    path.write_bytes(frame[:-3])
    refuse(edge_rows, path, pins)
    print('Layout only, feed and manifest bytes', len(frame), len(buf), 'maximum read', WINDOW)


def controls(args, rows, headers, target):
    out = args[0]
    feed = out/'feed'

    def set_rows(n, **meta):
        feed.write_bytes(raw(dict(closed(), entries=rows[:n], **meta)))

    set_rows(2)
    reader = Bridge(*args)
    assert reader.target()['root'] == headers[1]
    set_rows(515)
    pages = []

    def cut(h):
        pages.append(h)
        if h >= 256:
            raise InterruptedError()

    try:
        reader.head(cut)
        raise AssertionError('Interruption missed')
    except InterruptedError:
        pass
    assert pages == [130,258]
    refuse(reader.fetch, headers[257])
    assert reader.fetch(headers[1])
    with closing(reader.db()) as db:
        assert json.loads(db.execute('SELECT entry FROM head').fetchone()[0])['height'] == 2
    set_rows(516)
    reader = Bridge(*args)
    resumed = []
    hint = reader.head(resumed.append)
    assert resumed == [386,514,516] and reader.target() == target and hint['closed']
    for key in headers:
        assert cid(reader.fetch(key)) == key
    assert cid(reader.fetch(rows[1]['cid'])) == rows[1]['cid']
    print('Committed 2, target 515, interrupted after', pages, 'resumed toward 516 at pages', resumed,
          'all', len(headers), 'NODE headers identical')
    print('Closed feed bytes', feed.stat().st_size, 'compact',len(raw(hint)))
    set_rows(515)
    refuse(reader.head)
    (out/'certified').write_bytes(raw(dict(closed(), entries=rows)))
    assert reader.head() == hint
    (out/'certified').unlink()
    bad = dict(rows[-1], ids=['0'*64])
    feed.write_bytes(raw(dict(closed(), entries=rows[:-1]+[bad])))
    refuse(reader.head)
    set_rows(516)
    # An unlocked or absent publisher can never confer an active lease.
    import time
    now = time.time_ns()//1_000_000
    feed.write_bytes(raw(dict(entries=rows, publisher='c'*32, closed=False, online=3,
                              pending=None, beat=now, until=now+30000, renewal=rows[0]['cid'])))
    assert reader.head() == hint
    set_rows(516)
    with closing(reader.db()) as db, db:
        db.execute('UPDATE chunks SET payload=? WHERE height=2', (b'{}',))
    refuse(reader.fetch, headers[1])
    print('PASS unpublished partial rows, regression, bad IDs, missing publisher, damaged cache, certified advance')


async def http(out, cache, fronts, client, z, rows, headers, target):
    app = application(fronts, 8871, ROOM, None, client, out, cache, PIN, CAP)
    # Exercise actual aiohttp routing + both middlewares without starting any transport.
    # In particular the original relay's ClientSession is absent.
    app.freeze()

    async def get(path, accept='gzip', host='localhost:8871'):
        req = make_mocked_request('GET', path, headers={'Host':host,'Accept-Encoding':accept},app=app)
        response = await app._handle(req)
        assert response.status == 200 and response.headers['Cache-Control'] == 'no-store'
        b = bytes(response.body)
        if 'Content-Encoding' in response.headers:
            assert response.headers['Content-Encoding'] == 'gzip'
            return gzip.decompress(b), len(b)
        return b, len(b)

    f = json.loads((await get('/feed/'+ROOM))[0])
    assert f['closed'] and f['entries'][0]['cid'] == target['root']
    try:
        await get('/feed/'+ROOM, host='wrong.invalid')
        raise AssertionError('Host check absent')
    except web.HTTPForbidden:
        pass
    # Both original v1 and linked receipt URLs still resolve to their original proof bytes.
    for key in (rows[1]['cid'], headers[1]):
        for accept in ('gzip;q=0, br', 'identity', '*', 'gzip;q=0.7'):
            result, size = await get('/ipfs/'+key+'?format=raw', accept)
            assert result == z.read(key)
            assert (size < len(result)) == (accept == 'gzip;q=0.7')
        result, size = await get('/ipfs/'+key)
        assert size == len(result) and result == z.read(key)
    print('PASS bare native CID URL preserved identity encoding despite gzip advertisement')
    for accept in ('gzip;q=0, gzip', 'x-gzip2', 'gzip;q=0.0', 'br, gzip;q=2'):
        assert not encode(result,accept)[1]
    # Measure exactly the prior native replay set, excluding the six extra v1 manifests.
    keys = [target['first'], json.loads(z.read(headers[0]))['profile']]
    for head in headers:
        chunk = json.loads(z.read(head))
        keys.extend([head, *(chunk[k] for k in PARTS)])
    assert len(keys) == len(set(keys)) == 2066
    raw_bytes = wire = peak = 0
    for key in keys:
        b, size = await get('/ipfs/'+key+'?format=raw')
        assert cid(b) == key and b == z.read(key)
        raw_bytes += len(b)
        wire += size
        peak = max(peak,len(b))
    assert raw_bytes == 285468728 and wire < raw_bytes
    print('Archive proof bodies', len(keys), 'identity', raw_bytes, 'negotiated', wire,
          'saved %.2f%%' % (100*(raw_bytes-wire)/raw_bytes), 'largest decoded object',peak)
    print('PASS original receipt roots, public proof byte identity, origin host restriction, gzip negotiation')
    bad = out/keys[-1]
    bad.write_bytes(b'{}')
    try:
        await get('/ipfs/'+keys[-1])
        raise AssertionError('Changed bytes accepted')
    except web.HTTPServiceUnavailable:
        pass
    print('PASS changed public CID refused. No upstream HTTP, network, native re-execution or field result.')


def run(archive, fronts, client):
    with archive.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ARCHIVE
    with TemporaryDirectory() as d, ZipFile(archive) as z:
        scratch = Path(d).resolve()
        out, cache, second = (scratch/name for name in ('public','cache','front'))
        for folder in (out, cache, second):
            folder.mkdir(mode=0o700)
        target, rows, headers, manifest = extract(z, out)
        framing(scratch, rows, manifest, json.loads(z.read('pins.json')))
        controls((out, cache, PIN, ROOM, CAP), rows, headers, target)
        asyncio.run(http(out,second,fronts,client,z,rows,headers,target))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    run(*(Path(a).resolve(strict=True) for a in sys.argv[1:]))
