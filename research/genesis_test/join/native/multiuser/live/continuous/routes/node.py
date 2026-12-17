"""Opt-in loopback transport roles. No signer mounts. TLS terminates at the approved edge."""
import argparse
import asyncio
import json
from pathlib import Path
from aiohttp import web, WSMsgType
from gateway import gateway, check_origin, RAW
from proof_mirror import local


def node(origin, room, *, spool=None, mirror=None, directory=None, signal=False):
    if not any((spool,mirror,directory,signal)):
        raise ValueError('Select an explicit role')
    if not origin.startswith('http://127.0.0.1:'):
        check_origin(origin)
    peers=set()

    @web.middleware
    async def api(req,handler):
        if req.headers.get('Origin',origin)!=origin:
            raise web.HTTPForbidden()
        if req.method=='OPTIONS' and spool and req.path=='/submit/'+room:
            result=web.Response(headers={'Access-Control-Allow-Methods':'POST',
                                         'Access-Control-Allow-Headers':'Content-Type'})
        elif req.path=='/routes.json' and directory and req.method=='GET':
            data=directory.read_bytes()
            if len(data)>16384:
                raise web.HTTPServiceUnavailable()
            result=web.Response(body=data,content_type='application/json')
        elif req.path=='/mesh' and signal and req.method=='GET':
            if len(peers)>=16 or req.headers.get('Origin')!=origin:
                raise web.HTTPForbidden()
            ws=web.WebSocketResponse(max_msg_size=40000,heartbeat=20,compress=False)
            await ws.prepare(req)
            peers.add(ws)
            try:
                await ws.send_json(['ready',None])
                count=0
                start=asyncio.get_running_loop().time()
                async for msg in ws:
                    now=asyncio.get_running_loop().time()
                    if now-start>=10:
                        start,count=now,0
                    count+=1
                    if count>32 or msg.type!=WSMsgType.TEXT:
                        break
                    topic,value=json.loads(msg.data)
                    if topic=='listen':
                        continue
                    if not isinstance(topic,str) or not topic.endswith('/signal') or len(topic)>256:
                        break
                    async with asyncio.timeout(2):
                        await asyncio.gather(*(p.send_str(msg.data) for p in tuple(peers) if p!=ws),
                                             return_exceptions=True)
            except (TimeoutError,ValueError,TypeError):
                pass
            finally:
                peers.discard(ws)
                await ws.close()
            return ws
        elif mirror and req.method=='GET' and req.path.startswith('/ipfs/'):
            try:
                data=local(mirror,req.path[6:])
            except (ValueError,OSError):
                raise web.HTTPNotFound() from None
            result=web.Response(body=data,content_type='application/octet-stream')
        elif spool and ((req.method=='GET' and (req.path in ('/feed/'+room,'/session/'+room) or
                                                (req.path.startswith('/ipfs/') and RAW.fullmatch(req.path[6:]))))
                        or (req.method=='POST' and req.path=='/submit/'+room)):
            # Keep the immutable session's canonical origin. Only API paths can
            # reach the original loopback gateway. Never serve the spool tree.
            headers=req.headers.copy()
            headers['Host']=origin.split('//')[1]
            result=await handler(req.clone(headers=headers))
        else:
            raise web.HTTPNotFound()
        result.headers.update({'Access-Control-Allow-Origin':origin,'Cache-Control':'no-store',
                               'X-Content-Type-Options':'nosniff','Vary':'Origin'})
        return result

    if spool:
        app=gateway(Path(__file__).parent,spool,origin,expected_room=room)
    else:
        app=web.Application()
    app.middlewares.insert(0,api)
    return app


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('origin')
    p.add_argument('room')
    p.add_argument('port',type=int)
    p.add_argument('--gateway',type=Path,metavar='PUBLIC_SPOOL')
    p.add_argument('--mirror',type=Path)
    p.add_argument('--directory',type=Path)
    p.add_argument('--signal',action='store_true')
    a=p.parse_args()
    web.run_app(node(a.origin,a.room,spool=a.gateway,mirror=a.mirror,directory=a.directory,
                     signal=a.signal),host='127.0.0.1',port=a.port,access_log=None)
