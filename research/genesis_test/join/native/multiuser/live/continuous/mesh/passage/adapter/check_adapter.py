"""Offline checks only. No listeners, production files, custody or signing."""
import asyncio
from contextlib import closing
import json
import lzma
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

from aiohttp import web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from linked_front import Index, PARTS, application, cid, raw, sha, sha256

H11 = 'b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'
H515 = '3d3d63b06c4d62342f16f5e2c730b19a24713ca9c5c1522e3664f083f8585976'


def refused(fn, *args):
    try:
        fn(*args)
    except (ValueError, sqlite3.Error):
        return
    raise AssertionError('Invalid input accepted')


def public_feed(public, pins, rows, profile, read):
    def publish(value):
        data = raw(value)
        key = cid(data)
        (public/key).write_bytes(data)
        return key

    manifest = dict(schema='join-native-history-1', profile=profile, **{k: [] for k in PARTS})
    entries = []
    for height, row in enumerate(rows, 1):
        for name in PARTS:
            manifest[name].append(row[name])
        txs = json.loads(read(row['seals']))['native_block']['body']['transactions']
        entries.append(dict(height=height, chain=pins['chain'], cid=publish(manifest),
                            ids=[sha(raw(t)) for t in txs], requests=[sha(raw(t['body'])) for t in txs]))
    assert entries[0]['cid'] == pins['cid']
    (public/'pins').write_bytes(raw(pins))
    return dict(entries=entries, beat=0, until=0, closed=True, pending=None, renewal=None, online=0)


def archive11(archive, public):
    packed = archive.read_bytes()
    assert sha(packed) == H11
    doc = json.loads(lzma.decompress(packed))

    def put(value):
        data = raw(value)
        key = cid(data)
        (public/key).write_bytes(data)
        return key

    rows = [{k: put(row[k]) for k in PARTS} for row in doc['rows']]
    return public_feed(public, doc['pins'], rows, put(doc['profile']), lambda k: (public/k).read_bytes())


def room_of(pins):
    return sha(raw(dict(pins=pins, source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                        launch='pq-only-valueless-v1', rounds='standard-dual-pq-rounds-v2',
                        providers=['https://localhost:8765'], relays=['https://localhost:8765'],
                        direct=False, ice=[], purpose='continuous-test')))


async def check_small(fronts, client, client_pin, archive, public, cache):
    f = archive11(archive, public)
    p = (public/'pins').read_bytes()
    room = room_of(json.loads(p))
    assert room == 'cfd58ca209962a9e7223cfda27d0a2f9ac58771cca7a12871d4b0ad5ec42633d'
    args = (public, cache, sha(p), room, 1 << 20)
    refused(Index, public, cache, '0'*64, room, 1 << 20)
    refused(Index, public, cache, sha(p), '0'*64, 1 << 20)
    refused(Index, public, cache, sha(p), room, 1)
    print('PASS wrong pins, wrong room and insufficient quota refused')
    index = Index(*args)
    prefix = raw(dict(f, entries=f['entries'][:7]))
    refused(index.project, raw(dict(f, pending={'unexpected': 'data'})))
    key = json.loads(index.project(prefix))['entries'][0]['cid']
    assert key == 'bafkreihectutvlzl6lkbrhjmq3p7xz6tq3n6bk2foeaoajyy5ixrbxgrxe'
    pulse = dict(json.loads(prefix), online=2, pending='1'*64, until=1000, beat=900)
    compact = json.loads(index.project(raw(pulse)))
    assert all(compact[k] == pulse[k] for k in ('online','pending','until','closed','beat','renewal'))
    print('PASS malformed metadata refused and below-quorum metadata preserved without a lease extension')
    bad = json.loads(raw(f))
    bad['entries'][-1]['ids'] = ['0'*64]
    refused(index.project, raw(bad))
    assert json.loads(index.project(prefix))['entries'][0]['cid'] == key
    bad = json.loads(raw(f))
    m = json.loads((public/bad['entries'][-1]['cid']).read_bytes())
    m['seals'][1] = m['seals'][3]
    forged = raw(m)
    (public/cid(forged)).write_bytes(forged)
    bad['entries'][-1]['cid'] = cid(forged)
    refused(index.project, raw(bad))
    full = raw(f)
    header = json.loads(Index(*args).project(full))['entries'][0]['cid']
    assert header == 'bafkreidwtxw52bkphtexriq2qxxnq2atii7nalv3hrtsbquhhj2yfsw5om'
    refused(index.project, prefix)
    print('PASS block 7 to 11 after restart with exact NODE roots, changed prefix, bad IDs and rollback refused')
    original = web.Response(body=full, content_type='application/json')

    async def upstream(_):
        return original

    def request(path, method='GET', query=''):
        return SimpleNamespace(path=path, method=method, query_string=query)

    feed = '/feed/'+room
    for port in (8871, 8872):
        app = application(fronts, port, room, None, client, client_pin, *args[:3], args[-1])
        assert len(app.middlewares) == 2
        bridge = app.middlewares[-1]
        reply = await bridge(request(feed), upstream)
        projected = json.loads(reply.body)
        assert projected['closed'] and not projected['online'] and projected['until'] == 0
        assert projected['entries'][0]['cid'] == header and len(projected['entries']) == 1
        assert await bridge(request(feed, query='format=v1'), upstream) is original
        assert await bridge(request('/submit/'+room, 'POST'), upstream) is original
        assert await bridge(request('/turn/'+room, 'POST'), upstream) is original
        assert await bridge(request('/ipfs/'+f['entries'][1]['cid']), upstream) is original
        assert cid((await bridge(request('/ipfs/'+key), upstream)).body) == key
    print('PASS two front factories offline, closed state retained, legacy and POST passed through')
    refused(application, fronts, 8871, room, None, client, '0'*64, *args[:3], args[-1])
    with closing(index.db()) as db, db:
        db.execute('UPDATE chunks SET payload=? WHERE key=?', (b'corrupt', header))
    refused(index.get, header)
    refused(index.project, full)
    try:
        await bridge(request('/ipfs/'+header), upstream)
    except web.HTTPServiceUnavailable:
        pass
    else:
        raise AssertionError('Corrupt chunk accepted')
    print('PASS wrong browser inventory and damaged cached head refused')


def check_long(archive, public, cache):
    with archive.open('rb') as stream:
        h = sha256()
        while part := stream.read(262144):
            h.update(part)
        assert h.hexdigest() == H515
    with ZipFile(archive) as z:
        pins = json.loads(z.read('pins.json'))
        target = json.loads(z.read('target-515.json'))
        key = target['root']
        backwards = []
        while key is not None:
            data = z.read(key)
            assert cid(data) == key
            chunk = json.loads(data)
            backwards.append(chunk)
            key = chunk['previous']
        assert len(backwards) == 515
        f = public_feed(public, pins, reversed(backwards), chunk['profile'], z.read)
        args = (public, cache, sha(raw(pins)), room_of(pins), 1 << 20)
        for height in (512, 513, 515):
            for part in PARTS:
                key = backwards[-height][part]
                (public/key).write_bytes(z.read(key))
            index = Index(*args)
            legacy = raw(dict(f, entries=f['entries'][:height]))
            compact = index.project(legacy)
            result = json.loads(compact)
            assert result['schema'] == 'node-native-feed-2' and len(result['entries']) == 1
            last = result['entries'][0]
            expected = json.loads(z.read('target-%d.json' % height))
            assert last['cid'] == expected['root'] and last['tip'] == expected['tip']
            print('PASS height', height, 'v1 bytes', len(legacy), 'compact bytes', len(compact), last['cid'])
        key = last['cid']
        for height in range(515, 0, -1):
            assert index.get(key) == z.read(key)
            key = backwards[-height]['previous']
        assert key is None
        print('PASS 515/515 immutable routing headers byte-identical to archived NODE chunks')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    fronts, client, client_pin, h11, h515 = sys.argv[1:]
    print('Offline routing checks only, browser inventory SHA-256', client_pin)
    with TemporaryDirectory() as tmp:
        for n in (11, 515):
            public, cache = (Path(tmp).resolve()/(role+str(n)) for role in ('public', 'private'))
            public.mkdir(mode=0o700)
            cache.mkdir(mode=0o700)
            if n == 11:
                asyncio.run(check_small(Path(fronts), Path(client), client_pin, Path(h11), public, cache))
            else:
                check_long(Path(h515), public, cache)
