"""Private TEST relay. Serve the public projection only, never the signer tree."""
import argparse
import json
import os
from pathlib import Path
import re
import time
from aiohttp import web
from exercise import raw, sha, cid

RAW=re.compile(r'bafkrei[a-z2-7]{52}')
HEX=re.compile(r'[a-f0-9]{64}')


def gateway(client, spool, origin, seconds=120):
    out=spool/'out'
    inbox=spool/'in'
    if not 5<=seconds<=900 or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+',origin):
        raise ValueError('Private TEST only')
    pins=json.loads((out/'pins').read_bytes())
    session=raw(dict(pins=pins,source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                     launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',
                     providers=[origin],relays=[origin],direct=False,ice=[],purpose='continuous-test'))
    room=sha(session)
    def feed():
        data=json.loads((out/'feed').read_bytes())
        now=int(time.time()*1000)
        data['until']=min(data['until'],now+seconds*1000)
        if data['entries'][0]['cid']!=pins['cid'] or data['entries'][0]['chain']!=pins['chain']:
            raise web.HTTPConflict()
        if data['online']!=3 or abs(now-data['beat'])>45000 or now>=data['until']:
            data.update(closed=True,pending=None)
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
