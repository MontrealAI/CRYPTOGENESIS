"""One private loopback-only TEST room. No deployment, service or public routing."""
import asyncio
from contextlib import AsyncExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import time

from aiohttp import web

HERE = Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'node_access'),str(HERE.parent/'single_host')]
import trial as transport
from access import access, direct_gateway
from browser import check, read, gateway, relay
from build import linked, CLIENT
from mirror import Mirror
from edge import policy, admission, raw, digest
from private_service import enroll, Binding


class Routes:
    """Persist the directory version before serving any newly signed projection."""
    def __init__(self, root, session, room, pin):
        self.binding = Binding(root,root/'spool',pin)
        self.local = self.binding.open(session)
        trust = json.loads(self.local.trust)
        trust['bootstrap'].append(transport.PROOF)
        self.trust = raw(trust)
        self.pin = digest(self.trust)
        check(self.local.room==room, 'Enrollment changed')

    def signed(self):
        data = json.loads(self.local.routes(time.time_ns()//1000000))
        data['body']['proofs'].insert(0,transport.PROOF)
        data['signature'] = self.local.b64(self.local.key.sign(raw(data['body'])))
        return raw(data)

    @web.middleware
    async def refresh(self, req, handler):
        result = await handler(req)
        # Apply the normal host, method and browser origin checks first.
        if req.path=='/routes.json' and result.status==200:
            result.body = self.signed()
        return result


def limits(out, room):
    """Bound this disposable preview to three grants (342 TEST including fees)."""
    from proof_mirror import local
    seen = set()
    prefix = []

    def grants(rows):
        check(len(rows)>=len(prefix) and [r['cid'] for r in rows[:len(prefix)]]==prefix,
              'Admission prefix changed')
        for row in rows[len(prefix):]:
            manifest = json.loads(local(out,row['cid']))
            check(len(manifest['seals'])==len(prefix)+1==row['height'], 'Height')
            seal = json.loads(local(out,manifest['seals'][-1]))
            tx, = seal['native_block']['body']['transactions']
            if tx['body']['kind']=='sponsor_account':
                check(tx['body']['payload']['amount']==100 and tx['body']['payload']['fee']==14,
                      'Unexpected grant')
                seen.add(digest(raw(tx['body'])))
            prefix.append(row['cid'])
        return seen

    @web.middleware
    async def protect(req,handler):
        if req.method=='POST' and not (req.path=='/turn/'+room and req.headers.get('X-TEST-Turn')):
            try:
                f = read(out/'feed')
                if f['online']!=3 or f['closed']:
                    raise web.HTTPServiceUnavailable()
                if req.path=='/submit/'+room:
                    body = await asyncio.wait_for(req.json(),5)
                    if body['key']=='request':
                        granted = grants(f['entries'])
                        key = digest(raw(body['item']['body']))
                        if len(granted)>=3 and key not in granted:
                            raise web.HTTPForbidden()
            except (OSError,KeyError,TypeError,ValueError,IndexError,TimeoutError,RecursionError):
                raise web.HTTPServiceUnavailable() from None
        return await handler(req)
    return protect


async def wait_head(node, height, process):
    async with asyncio.timeout(65):
        while True:
            p = node/'verified/beacon.json'
            if p.exists():
                t = read(p)['target']
                if t['height']>=height:
                    return t
            check(process.poll() is None,'Observer exited')
            await asyncio.sleep(.1)


class Room:
    def __init__(self, root, fronts, webroot, app, room, end):
        self.root, self.fronts, self.web, self.app = root, fronts, webroot, app
        self.room, self.end = room, end
        self.out = root/'spool/out'
        self.node = root/'node'
        self.node.mkdir(mode=0o700)
        for name in ('verified','helia'):
            (self.node/name).mkdir(mode=0o700)
        self.session = json.loads(gateway.descriptor(read(self.out/'pins'),relay.ORIGIN))
        self.binding = enroll(root,self.session,room,12)
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.load_cert_chain(root/'server.pem',root/'server.key')
        self.versions = []
        self.pin = None

    async def begin(self, stack):
        self.log = stack.enter_context((self.root/'network.jsonl').open('xb'))
        anchor = digest((self.out/'pins').read_bytes())
        self.process = subprocess.Popen([sys.executable,'-I','-B',HERE/'observer.py',self.app,
            self.root/'verified',self.node/'verified',anchor,str(self.end)],stdout=self.log)
        stack.push_async_callback(self.stop_observer)
        await wait_head(self.node,1,self.process)
        self.mirror = await Mirror.open(self.node,self.app,self.session['pins']['cid'])
        stack.push_async_callback(self.mirror.close)
        await self.sync(1)
        await self.open(stack,True)

    async def stop_observer(self):
        (self.node/'stop').touch()
        check(await asyncio.to_thread(self.process.wait,75)==0,'Observer failure')

    async def sync(self,h):
        t = await wait_head(self.node,h,self.process)
        check(t['height']==h and t==read(self.root/'target.json') and
              await self.mirror.read('audit')==t,'Independent head mismatch')
        return t

    async def open(self, stack, primary):
        root, room, out, tls = self.root,self.room,self.out,self.tls
        self.services = services = await stack.enter_async_context(AsyncExitStack())
        routes = Routes(root,self.session,room,self.binding)
        if self.pin:
            check(self.pin==routes.pin and routes.local.version>self.versions[-1],
                  'Route identity or version regression')
        else:
            (root/'trust.json').write_bytes(routes.trust)
            self.pin = routes.pin
        self.routes = routes
        self.versions.append(routes.local.version)
        lock = admission.exclusive(root/'spool')
        services.callback(os.close,lock)
        check(not os.listdir(lock),'Unresolved queue')
        base = gateway.gateway(self.web,root/'spool',relay.ORIGIN,expected_room=room)
        relay.install(base,root/'spool',room,{})
        base.middlewares.insert(1,limits(out,room))
        base.middlewares.insert(2,policy(routes.local,out,routes.binding.ceiling,managed=True))
        control = digest((out/'pins').read_bytes())
        signed = routes.signed()
        idx = linked.Index(out,root/'first',control,room,8<<20)
        direct_gateway(base,8871,room,signed,linked.middleware(idx))
        base.middlewares.insert(0,routes.refresh)
        self.direct,self.internal = await transport.listen(services,base,8871,tls,with_relay=True)
        if not primary:
            await self.direct.stop()
        front = linked.application(self.fronts,8872,room,root/'server.pem',self.web,
                                   CLIENT,out,root/'second',control,8<<20)
        front.middlewares.insert(1,access(8872,room,signed))
        front.middlewares.insert(0,routes.refresh)
        self.relay = await transport.listen(services,front,8872,tls)
        proof = web.Application(middlewares=[routes.refresh,access(8874,room,signed,mirror=self.mirror)])
        self.proof = await transport.listen(services,proof,8874,tls)
        if primary:
            self.site = await transport.listen(services,transport.static(root,8873),8873,tls)
        await transport.listen(services,transport.static(root,8875),8875,tls)

    async def failover(self,stack,h):
        await self.sync(h)
        self.versions.append(self.routes.local.version)
        await self.services.aclose()
        await self.open(stack,False)
        print('Reopened alternate entry and relay, same trust',self.versions,flush=True)

    async def historical(self,h):
        target = await self.sync(h)
        await self.relay.stop()
        await self.internal.stop()
        await self.proof.stop()
        await self.mirror.cold_restart(target)
        await self.proof.start()
