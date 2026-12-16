"""HTTPS loopback transport. The only write route still checks the enrolled website origin."""
import sys, json
from pathlib import Path
from aiohttp import web
from gateway import gateway,check_origin
from ingress import configure
client,spool,tls=map(Path,sys.argv[1:4])
site,origin,room=sys.argv[4:]
check_origin(site)
check_origin(origin)
app=gateway(client,spool,origin,expected_room=room)
@web.middleware
async def website(req,handler):
    if req.host!=origin.split('//')[1]: raise web.HTTPForbidden()
    if req.headers.get('Origin')!=site:
        if req.method not in ('GET','HEAD'): raise web.HTTPForbidden()
        return await handler(req)
    if req.method=='OPTIONS':
        if req.path!='/submit/'+room: raise web.HTTPForbidden()
        response=web.Response(status=204)
    else:
        trusted=req.clone(headers={**req.headers,'Origin':origin})
        response=await handler(trusted)
    response.headers.update({'Access-Control-Allow-Origin':site,'Vary':'Origin',
        'Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET, POST',
        'Cache-Control':'no-store'})
    return response
app.middlewares.insert(0,website)
web.run_app(app,host='127.0.0.1',port=8765,access_log=None,
            ssl_context=configure(tls/'test.pem',tls/'test.key'))
