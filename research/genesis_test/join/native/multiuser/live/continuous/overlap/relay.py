"""Single-process admission for the private loopback payment trial only."""
from pathlib import Path
import asyncio, hashlib, json, secrets, sys, time

from aiohttp import web

HERE=Path(__file__).resolve().parent
ORIGIN='https://localhost:8765'


def overlay(client):
    def load(name, digest):
        data=(client/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Unexpected website '+name)
        return data.decode()
    phone=load('phone.js','86ecdd84571d6f2317ab2ca20373dae381b3f6529de5fc6cc11388462306c352')
    network=load('network.js','35548eeb5b60ad939dffa75a1097efcdacc6c491a061bc12f62024a9a3a5f395')
    watch=load('watch.js','bf4912e43773e9d31dba0cf4ff8b7696e8b7c18754adb593b0642a507ca4d2fc')
    def edit(src, old, new):
        if src.count(old)!=1: raise ValueError('Patch mismatch '+old)
        return src.replace(old,new)
    phone=edit(phone,"t(source)+' · #'+view.height",
               "t(source)+tr(' · Last verified block #',' · Dernier bloc vérifié nº ')+view.height")
    phone=edit(phone,"$('jobs').hidden=!view.enabled||!view.known","$('jobs').hidden=true")
    phone=edit(phone,"say('start');await sync();if(view.known||pending)return",
               "if(view.known||pending)return;await reserve();await sync();if(view.known||pending)return")
    phone=edit(phone,"say('start');await sync()\n if(pending||nonce",
               "await reserve();await sync()\n if(pending||nonce")
    phone=edit(phone,"finally{busy=false;draw()}\n}\nasync function open","finally{await releaseTurn();busy=false;draw()}\n}\nasync function open")
    phone=edit(phone,"$('pay').disabled=busy||!!pending","$('pay').disabled=busy||msg==='closed'||!!pending")
    phone=edit(phone,"$('get').disabled=busy||view.known","$('get').disabled=busy||msg==='closed'||view.known")
    phone=edit(phone,"}catch{say('closed')}","}catch{say('closed');draw()}")
    network=edit(network,"headers:{'Content-Type':'application/json'}",
                 "headers:{'Content-Type':'application/json','X-TEST-Turn':turn}")
    watch=edit(watch,"'Join with a wallet','Participer avec un portefeuille'","'Join TEST','Rejoindre TEST'")
    watch=edit(watch,"verify:['Verify','Vérifier']","verify:['Verify a receipt','Vérifier un reçu']")
    # Keep the last completely checked stream only across a feed read failure.
    # Invalid proofs, inconsistent prefixes and failed renewals still discard it.
    watch=edit(watch," for(;;){\n  try{\n   document.documentElement.dataset.joinCheck='feed'",
               " for(;;){\n  let readingFeed=true\n  try{\n   document.documentElement.dataset.joinCheck='feed'")
    watch=edit(watch,"   requireStream(f.entries.length>0,'Wrong standing chain')",
               "   readingFeed=false\n   requireStream(f.entries.length>0,'Wrong standing chain')")
    watch=edit(watch,"   release();waiting=true;lease=null;disable();el('pending').hidden=true;status(paused)",
               """   if(!readingFeed||!verifiedTip||!latest||state?.height!==latest.roots.length)release()
   renewed=null;waiting=true;lease=null;disable();el('pending').hidden=true;status(paused)""")
    return {'/phone.js':phone+'\n'+(HERE/'turn.js').read_text(),'/network.js':network,'/watch.js':watch}


class Turn:
    """No custody or ledger authority. Serializes requests before the wallet signs."""
    def __init__(self):
        self.token=None
        self.until=0
        self.lock=asyncio.Lock()

    def matches(self, token):
        return bool(token and token.isascii() and self.token and time.monotonic()<self.until and
                    secrets.compare_digest(token,self.token))

    def reserve(self):
        if self.token and time.monotonic()<self.until:
            raise web.HTTPTooManyRequests()
        self.token=secrets.token_hex(24)
        self.until=time.monotonic()+75
        return self.token


def install(app,spool,room,scripts):
    turn=Turn()
    from gateway import publisher_present
    def ready():
        # A released offer can precede a fresh renewal. Wait for that projection.
        out=spool/'out'
        feed=json.loads((out/'feed').read_bytes())
        if (not publisher_present(out,feed.get('publisher')) or feed['closed'] or feed['online']!=3 or not feed['renewal'] or
                abs(time.time()*1000-feed['beat'])>45000 or time.time()*1000>=feed['until']):
            raise web.HTTPServiceUnavailable()
        if (spool/'in/offer').exists():raise web.HTTPTooManyRequests()
        if (out/'certified').exists():
            latest=json.loads((out/'certified').read_bytes())['entries']
            if len(latest)>len(feed['entries']):raise web.HTTPTooManyRequests()
            if latest!=feed['entries'][:len(latest)]:raise web.HTTPServiceUnavailable()
    @web.middleware
    async def gate(req,handler):
        if req.path in scripts and req.method=='GET':
            return web.Response(text=scripts[req.path],content_type='application/javascript')
        if req.method!='POST':return await handler(req)
        if req.headers.get('Origin')!=ORIGIN:raise web.HTTPForbidden()
        key=req.headers.get('X-TEST-Turn','')
        async with turn.lock:
            if req.path=='/turn/'+room:
                if key:
                    if turn.matches(key):turn.token=None
                    return web.Response(status=204)
                ready()
                return web.json_response({'turn':turn.reserve()})
            if req.path!='/submit/'+room:raise web.HTTPForbidden()
            ready()
            try:
                rec=await asyncio.wait_for(req.json(),5)
                pair=rec['key'],rec['item']['body']['kind']
            except (KeyError,TypeError,ValueError,TimeoutError,RecursionError):
                raise web.HTTPBadRequest() from None
            if pair not in [('request','sponsor_account'),('intent','transfer')]:
                raise web.HTTPForbidden()
            if not turn.matches(key):raise web.HTTPConflict()
            response=await handler(req)
            turn.token=None
            return response
    app.middlewares.append(gate)
    app.router.add_post('/turn/'+room,unreachable)

async def unreachable(req):
    raise web.HTTPForbidden()


def serve(kit,spool):
    live=kit/'repo/research/genesis_test/join/native/multiuser/live'
    sys.path[:0]=[str(live),str(live/'continuous'),str(kit/'repo')]
    from gateway import gateway
    from ingress import configure
    room=(spool/'room').read_text().strip()
    client=kit/'client'
    app=gateway(client,spool,ORIGIN,expected_room=room)
    install(app,spool,room,overlay(client))
    web.run_app(app,host='127.0.0.1',port=8765,access_log=None,
                ssl_context=configure(spool/'tls/test.pem',spool/'tls/test.key'))

if __name__=='__main__':serve(*map(Path,sys.argv[1:]))
