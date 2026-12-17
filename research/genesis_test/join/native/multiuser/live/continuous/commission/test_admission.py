"""Request-level contract tests. No socket, signing, native commit or simulated receipt."""
import asyncio
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from aiohttp.test_utils import make_mocked_request
from aiohttp import web
from admission import application, exclusive, TOKEN


async def run(base, d):
    live = base/'research/genesis_test/join/native/multiuser/live'
    sys.path[:0] = [str(live),str(live/'continuous')]
    from gateway import sha, descriptor
    from exercise import raw
    site = 'https://participant.invalid'
    native = 'https://native.invalid'
    pins = json.loads((base/'h13.json').read_bytes())['pins']
    room = sha(descriptor(pins,site))
    out = d/'out'
    inbox = d/'in'
    out.mkdir()
    inbox.mkdir()
    lock = exclusive(d)
    try:
        exclusive(d)
        raise AssertionError('Duplicate owner')
    except BlockingIOError:
        pass
    for name, value in [('site',site),('origin',native),('room',sha(descriptor(pins,native)))]:
        (d/name).write_text(value)
    (out/'pins').write_bytes(raw(pins))
    app = application(base,d,room)
    app.freeze()
    with (out/'publisher').open('wb') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(b'a'*32)
        f.flush()
        feed = dict(publisher='a'*32,beat=int(time.time()*1000),until=int(time.time()*1000)+80000,
                    online=3,closed=False,renewal=pins['cid'],pending=None,
                    entries=[dict(chain=pins['chain'],cid=pins['cid'],ids=[],requests=[])])
        def save():
            (out/'feed').write_bytes(raw(feed))
        save()

        async def request(path, token=None, record=None, method='POST', origin=site):
            headers = {'Host':'participant.invalid', 'Origin':origin,'Content-Type':'application/json'}
            if token:
                headers[TOKEN] = token
            req = make_mocked_request(method,'/'+path+'/'+room,headers=headers,app=app)
            req._read_bytes = raw(record) if record else b''
            try:
                return await app._handle(req)
            except web.HTTPException as exc:
                return exc

        assert (await request('session',method='GET')).body == descriptor(pins,site)
        assert (await request('turn',method='OPTIONS')).status == 204
        assert (await request('turn',origin=native)).status == 403
        first = await asyncio.gather(*(request('turn') for _ in range(3)))
        assert sorted(x.status for x in first) == [200,429,429]
        token = json.loads(next(x for x in first if x.status==200).body)['turn']
        assert (await request('submit','b'*48,{})).status in (400,409)
        assert (await request('submit',token,{'item':{'body':{'kind':'compute','chain_id':pins['chain'],'payload':{}}},'key':'intent'})).status==403
        # Archived sponsor bodies exercise idempotent queueing only. No private credentials.
        get = lambda k: json.loads((base/'h13'/k).read_bytes())
        seals = get(json.loads((base/'h13.json').read_bytes())['root'])['seals']
        ids = []
        for i in range(3):
            if i:
                token = json.loads((await request('turn')).body)['turn']
            body = get(seals[i+1])['native_block']['body']['transactions'][0]['body']
            packet = dict(item={'body':body},id=sha(raw(body)),key='request')
            queued = await request('submit',token,packet)
            assert queued.status==200 and json.loads(queued.body)=={'queued':packet['id']}
            assert (inbox/'offer').read_bytes()==raw(packet)
            assert (await request('turn')).status==429
            assert (await request('submit',token,packet)).status==409
            ids.append(packet['id'])
            # Remove only our test's scratch offer. No blockchain or controller exists.
            (inbox/'offer').unlink()
            feed['entries'][0]['requests'].append(packet['id'])
            save()
        assert len(set(ids))==3
        t = json.loads((await request('turn')).body)['turn']
        assert json.loads((await request('submit',t,packet)).body)=={'known':packet['id']}
        assert not (inbox/'offer').exists()
        t = json.loads((await request('turn')).body)['turn']
        feed['entries'].append(dict(cid=seals[-1]))
        save()
        assert (await request('submit',t,packet)).status==409
        await request('turn',t)
        feed['online']=2
        save()
        assert (await request('turn')).status==503
        feed['online']=3
        save()
    assert (await request('turn')).status==503
    os.close(lock)
    print(json.dumps(dict(scope='In-memory HTTP contract only', contenders=3, initial=[200,429,429],
      distinctQueued=len(set(ids)),duplicate='known',secondAllocator='blocked',headChange=409,
      quorumLoss=503,publisherLoss=503,certifiedGrants=0),sort_keys=True))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(Path(sys.argv[1]).resolve(),Path(d)))
