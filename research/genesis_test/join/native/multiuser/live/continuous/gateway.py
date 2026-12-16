"""Private TEST relay. Serve the public projection only, never the signer tree."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import time
from aiohttp import web
from exercise import raw, sha, cid

RAW=re.compile(r'bafkrei[a-z2-7]{52}')
HEX=re.compile(r'[a-f0-9]{64}')


def publisher_present(out, generation):
    """Local filesystem only. A controller exit drops its lock even on SIGKILL."""
    if not isinstance(generation,str) or not re.fullmatch('[a-f0-9]{32}',generation):
        return False
    try:
        with (out/'publisher').open('rb') as stream:
            try:
                fcntl.flock(stream,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:
                return stream.read(33)==generation.encode()
    except OSError:
        pass
    return False


def check_origin(origin):
    # Canonical browser origin, no path, credentials, query or fragment.
    match=re.fullmatch(r'https://([a-z0-9.-]{1,253})(?::([1-9][0-9]{0,4}))?',origin)
    if not match:
        raise ValueError('Invalid HTTPS origin')
    host,port=match.groups()
    labels=host.split('.')
    if (not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in labels)
            or (host!='localhost' and (len(labels)<2 or not labels[-1].isalpha()))
            or (port and (int(port)>65535 or port=='443'))):
        raise ValueError('Noncanonical HTTPS origin')
    return int(port or 443)


def descriptor(pins,origin):
    return raw(dict(pins=pins,source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                     launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',
                     providers=[origin],relays=[origin],direct=False,ice=[],purpose='continuous-test'))


def gateway(client, spool, origin, seconds=120, *, expected_room=None):
    out=spool/'out'
    inbox=spool/'in'
    local=re.fullmatch(r'http://127\.0\.0\.1:[0-9]+',origin)
    if not 5<=seconds<=900 or (not local and expected_room is None):
        raise ValueError('Private TEST only')
    if not local:
        check_origin(origin)
    pins=json.loads((out/'pins').read_bytes())
    session=descriptor(pins,origin)
    room=sha(session)
    if expected_room is not None and room!=expected_room:
        raise ValueError('Unexpected TEST chain or origin')

    def feed():
        try:
            data=json.loads((out/'feed').read_bytes())
        except (OSError,ValueError):
            raise web.HTTPServiceUnavailable() from None
        now=int(time.time()*1000)
        data['until']=min(data['until'],now+seconds*1000)
        if data['entries'][0]['cid']!=pins['cid'] or data['entries'][0]['chain']!=pins['chain']:
            raise web.HTTPConflict()
        generation=data.pop('publisher',None)
        if not data['closed'] and not publisher_present(out,generation):
            data.update(online=0,closed=True,pending=None,until=0,renewal=None)
        if data['online']!=3 or abs(now-data['beat'])>45000 or now>=data['until']:
            data.update(closed=True,pending=None)
        if data['closed'] and (out/'certified').is_file():
            candidate=json.loads((out/'certified').read_bytes())
            old=data['entries']
            rows=candidate['entries']
            if len(rows)>len(old) and rows[:len(old)]==old:
                # A projection can extend read access only. Never trust its liveness.
                data.update(entries=rows,online=0,closed=True,pending=None,until=0,renewal=None)
        return data

    @web.middleware
    async def restrict(req,handler):
        if req.host!=origin.split('//')[1]:
            raise web.HTTPForbidden()
        response=await handler(req)
        response.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
                                 'X-Content-Type-Options':'nosniff'})
        return response
    app=web.Application(middlewares=[restrict],client_max_size=128001)

    async def current(req):
        return web.json_response(dict(room=room))

    async def read(req):
        if req.match_info['room']!=room:
            raise web.HTTPNotFound()
        if req.path.startswith('/session/'):
            return web.Response(body=session,content_type='application/json')
        return web.json_response(feed())

    async def block(req):
        key=req.match_info['key']
        if not RAW.fullmatch(key) or not (out/key).is_file():
            raise web.HTTPNotFound()
        b=(out/key).read_bytes()
        if cid(b)!=key or len(b)>1048576:
            raise web.HTTPConflict()
        return web.Response(body=b,content_type='application/octet-stream')

    async def submit(req):
        if req.match_info['room']!=room or req.headers.get('Origin')!=origin or req.content_type!='application/json':
            raise web.HTTPForbidden()
        try:
            rec=await req.json()
            if not isinstance(rec,dict) or set(rec)!={'id','key','item'}:
                raise ValueError()
            item=rec['item']
            if rec['key'] not in ('request','intent') or not HEX.fullmatch(rec['id']):
                raise ValueError()
            if rec['id']!=sha(raw(item['body'] if rec['key']=='request' else item)):
                raise ValueError()
            payload=raw(rec)
            if len(payload)>128000 or not isinstance(item.get('body'),dict):
                raise ValueError()
        except (AttributeError,TypeError,KeyError,ValueError,RecursionError):
            raise web.HTTPBadRequest()
        data=feed()
        if data['closed']:
            raise web.HTTPServiceUnavailable()
        if any(rec['id'] in e['ids']+e['requests'] for e in data['entries']):
            return web.json_response(dict(known=rec['id']))
        stage=inbox/('.stage-'+os.urandom(12).hex())
        try:
            with stage.open('xb') as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            stage.chmod(0o640)
            os.link(stage,inbox/'offer')
        except FileExistsError:
            raise web.HTTPTooManyRequests()
        finally:
            stage.unlink(missing_ok=True)
        return web.json_response(dict(queued=rec['id']))

    async def home(req):
        return web.FileResponse(client/'index.html')

    app.router.add_get('/current',current)
    for name in ('feed','session'):
        app.router.add_get('/'+name+'/{room}',read)
    app.router.add_get('/ipfs/{key}',block)
    app.router.add_post('/submit/{room}',submit)
    app.router.add_get('/',home)
    app.router.add_static('/',client)
    return app


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('client',type=Path)
    parser.add_argument('spool',type=Path)
    parser.add_argument('--port',type=int,default=8764)
    parser.add_argument('--lease',type=int,default=120)
    args=parser.parse_args()
    web.run_app(gateway(args.client,args.spool,f'http://127.0.0.1:{args.port}',args.lease),
                host='127.0.0.1',port=args.port,access_log=None)
