"""Optional local Helia sidecar for the TEST relay. Only raw CID reads can fail over."""
import argparse
import asyncio
from pathlib import Path
import aiohttp
from aiohttp import web
from gateway import RAW, cid, gateway


def add_replica(app, port):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Local port required')
    base=f'http://127.0.0.1:{port}/ipfs/'

    @web.middleware
    async def read_through(request,handler):
        key=request.match_info.get('key','')
        if request.method!='GET' or not RAW.fullmatch(key) or request.path!='/ipfs/'+key:
            return await handler(request)
        try:
            return await handler(request)
        except (web.HTTPNotFound,web.HTTPConflict,OSError):
            pass
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8),
                                             auto_decompress=False,trust_env=False) as session:
                async with session.get(base+key+'?format=raw',allow_redirects=False) as r:
                    if r.status!=200:
                        raise web.HTTPServiceUnavailable()
                    data=bytearray()
                    async for chunk in r.content.iter_chunked(65536):
                        if len(data)+len(chunk)>1048576:
                            raise web.HTTPConflict()
                        data.extend(chunk)
        except (aiohttp.ClientError,asyncio.TimeoutError):
            raise web.HTTPServiceUnavailable() from None
        if cid(data)!=key:
            raise web.HTTPConflict()
        return web.Response(body=bytes(data),content_type='application/octet-stream',
                            headers={'X-Test-Source':'replica'})

    app.middlewares.append(read_through)
    return app


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('client',type=Path)
    p.add_argument('spool',type=Path)
    p.add_argument('helia',type=int)
    p.add_argument('--port',type=int,default=8764)
    a=p.parse_args()
    if a.helia==a.port:
        p.error('Use separate ports')
    app=add_replica(gateway(a.client,a.spool,f'http://127.0.0.1:{a.port}'),a.helia)
    web.run_app(app,host='127.0.0.1',port=a.port,access_log=None)
