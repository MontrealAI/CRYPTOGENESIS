from pathlib import Path
from trial import start,access,wake,web,b64,ssl,subprocess,x509,Encoding,PublicFormat,hashlib,Ed25519PrivateKey,AsyncExitStack,async_playwright,raw,cid
import re,asyncio,os,time,json,secrets,shutil,sqlite3,traceback
import port as p
from handover import GRANT_LIMIT, SPONSOR_FLOOR, refusal_checks

def publish(n,db,i):
    data=raw(dict(seal=n.doc['seals'][i],cp=n.doc['checkpoints'][i],receipt=n.doc['receipts'][i][0]))
    assert len(data)<=1048576
    item=n.doc['seals'][i]['native_block']['body']['transactions'][0]
    tid=p.transaction_id(item)
    with db:db.execute('insert into blocks values(?,?,?,?)',(i+1,tid,cid(data),data))
    return cid(data)

def gateway(port,n,db,lock,log,directory,listeners):
    @web.middleware
    async def cursor(req,handler):
        match=re.fullmatch('/feed/test/([1-9][0-9]{0,14})',req.raw_path)
        if match and req.method=='GET':
            req=req.clone(rel_url='/feed/test')
            req['end']=int(match[1])
        return await handler(req)
    app=web.Application(client_max_size=131072,middlewares=[wake(port),cursor,access(port,'test',directory)])
    turns={}
    def writable():
        if (not n.gate.can_write() or db.execute('select 1 from pending').fetchone()
                or db.execute('select max(height) from blocks').fetchone()[0] != n.lab.current.height):
            raise web.HTTPServiceUnavailable()
    async def turn(r):
        writable()
        now=time.monotonic()
        for k in list(turns):
            if turns[k]<=now: del turns[k]
        if len(turns)>=8:raise web.HTTPServiceUnavailable()
        k=secrets.token_hex(24)
        turns[k]=now+15
        return web.Response(text=k)
    async def feed(r):
        h,k=db.execute('select height,cid from blocks order by height desc limit 1').fetchone()
        if 'end' in r:
            h=r['end']
            row=db.execute('select cid from blocks where height=?',(h,)).fetchone()
            if not row:raise web.HTTPNotFound()
            k=row[0]
        tail=[x[0] for x in db.execute('select cid from blocks where height>? and height<=? order by height',(h-8,h))]
        return web.json_response(dict(height=h,cid=k,tail=tail))
    async def obj(r):
        row=db.execute('select body from blocks where cid=?',(r.match_info['key'],)).fetchone()
        if not row:raise web.HTTPNotFound()
        return web.Response(body=row[0])
    async def submit(r):
        if turns.pop(r.headers['X-TEST-Turn'],0)<=time.monotonic():raise web.HTTPForbidden()
        value=p.loads(await r.read())
        if lock.locked():raise web.HTTPServiceUnavailable()
        async with lock:
            lab=n.lab
            writable()
            if set(value)=={'tx','proof'}:
                owners=lab.current.state['accounts']
                if (sum(k in owners for k in ('visitor','guest'))>=GRANT_LIMIT or
                        owners['sponsor']['balance']<114+SPONSOR_FLOOR):
                    raise web.HTTPForbidden()
                owner='visitor' if lab.current.height==30 else 'guest'
                if owner in lab.current.state['accounts'] or lab.current.state['accounts']['sponsor']['balance']<114:raise web.HTTPConflict()
                tx=value['tx']
                expected=lab.current.transaction('sponsor_account','sponsor',dict(account=owner,policy=tx['payload']['policy'],amount=100))
                if expected!=tx:raise web.HTTPConflict()
                item=p.ledger.envelope(tx,p.wallet.sign_message(p.c,lab.keys['sponsor'],p.ledger.tx_message(tx)),proof=value['proof'])
            elif set(value)=={'item','id'}:
                item=value['item']
                if p.transaction_id(item)!=value['id'] or item['body']['actor'] not in ('visitor','guest') or item['body']['kind']!='transfer':raise web.HTTPForbidden()
            else:raise web.HTTPBadRequest()
            tid=p.transaction_id(item)
            prior=db.execute('select height,cid from blocks where tid=?',(tid,)).fetchone()
            if prior:
                h,key=prior
                for archive in n.gate.copies:
                    height,buf=archive.lookup(tid)
                    stored=json.loads(buf)['seals']['native_block']['body']['transactions']
                    if height!=h or stored!=[item]:raise web.HTTPConflict()
                return web.json_response(dict(id=tid,cid=key,height=h,repeated=True))
            if db.execute('select count(*) from pending').fetchone()[0]:raise web.HTTPServiceUnavailable()
            p.certified_time.preview_at_head(lab.current,[item])
            with db:db.execute('insert into pending values(?)',(tid,))
            h=n.settle(item)
            n.gate.append(h)
            key=publish(n,db,h-1)
            if h==32:
                db.handle=n.gate.resume_index(db.handle,tid)
            else:
                with db:db.execute('delete from pending where tid=?',(tid,))
            log.append((port,h,tid))
            print('certified',port,h,tid,flush=True)
            if port==8891 and h==32:
                await listeners[port].stop()
                print('A listener closed before reply')
                r.transport.abort()
                await asyncio.sleep(.1)
                raise asyncio.CancelledError()
            return web.json_response(dict(id=tid,cid=key))
    app.router.add_get('/ipfs/{key}',obj)
    app.router.add_get('/feed/test',feed)
    app.router.add_get('/feed/test/{height}',feed)
    app.router.add_post('/turn/test',turn)
    app.router.add_post('/submit/test',submit)
    return app

class Index:
    def __init__(self, tmp):
        self.handle=sqlite3.connect(tmp/'index.db')
        self.handle.executescript('create table blocks(height integer primary key,tid text unique,cid text unique,body blob);create table pending(tid text primary key);')
    def __enter__(self):return self.handle.__enter__()
    def __exit__(self,*exc):return self.handle.__exit__(*exc)
    def execute(self,*args):return self.handle.execute(*args)


async def exercise(n,base,tmp,db,roots):
    crt,key=tmp/'test.crt',tmp/'test.key'
    subprocess.run(['openssl','req','-x509','-nodes','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',key,'-out',crt],check=True,stderr=subprocess.DEVNULL)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt,key)
    cert=x509.load_pem_x509_certificate(crt.read_bytes())
    pin=b64(hashlib.sha256(cert.public_key().public_bytes(Encoding.DER,PublicFormat.SubjectPublicKeyInfo)).digest())
    peers=['https://localhost:8891','https://localhost:8892']
    signer=Ed25519PrivateKey.generate()
    profile={k:n.doc[k] for k in ['chain','pin','policy','genesis']}
    cfg=dict(start=dict(chain=n.doc['chain']),profile=profile,seeds=peers,pub=b64(signer.public_key().public_bytes_raw()),roots=roots)
    body=json.dumps(dict(chain=n.doc['chain'],version=1,exp=int(time.time()*1000)+540000,peers=peers))
    directory=raw(dict(body=body,sig=b64(signer.sign(body.encode()))))
    log=[]
    lock=asyncio.Lock()
    async with AsyncExitStack() as stack:
        first=await stack.enter_async_context(AsyncExitStack())
        site=await stack.enter_async_context(AsyncExitStack())
        listeners={}
        for port,s in [(8891,first),(8892,stack)]:
            runner=web.AppRunner(gateway(port,n,db,lock,log,directory,listeners),access_log=None,shutdown_timeout=1)
            await runner.setup()
            s.push_async_callback(runner.cleanup)
            listeners[port]=web.TCPSite(runner,'127.0.0.1',port,ssl_context=ctx)
            await listeners[port].start()
        html='<meta charset=utf-8><title>TEST</title>Private TEST · Essai privé<script>const config='+json.dumps(cfg)+'</script><script src="/pq.js"></script><script src="/py/pyodide.js"></script><script src="/client.js"></script>'
        # Freeze public delivery bytes before the original site stops.
        paths=['client.js','pq.js','wallet.py','core.zip']
        py=base/'node_modules/pyodide'
        data={'/'+name:(base/name).read_bytes() for name in paths}
        for name in ['pyodide.js','pyodide.asm.mjs','pyodide.asm.wasm','python_stdlib.zip','pyodide-lock.json']:
            data['/py/'+name]=(py/name).read_bytes()
        data['/CRYPTOGENESIS/']=html.encode()
        from mimetypes import guess_type
        def app(files):
            async def get(req):
                if req.path not in files:raise web.HTTPNotFound()
                mime='text/html' if req.path=='/CRYPTOGENESIS/' else guess_type(req.path)[0] or 'application/octet-stream'
                return web.Response(body=files[req.path],content_type=mime,headers={'Cache-Control':'no-store'})
            ui=web.Application()
            ui.router.add_get('/{tail:.*}',get)
            return ui
        replica={k:bytes(bytearray(v)) for k,v in data.items()}
        hashes={k:hashlib.sha256(v).hexdigest() for k,v in data.items()}
        await start(app(data),8873,ctx,site)
        await start(app(replica),8875,ctx,stack)
        pw=await stack.enter_async_context(async_playwright())
        browser=await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking','--no-proxy-server'])
        stack.push_async_callback(browser.close)
        print('Chromium',browser.version)
        page=await browser.new_page(service_workers='block')
        page.on('pageerror',lambda e:print('JS',str(e)[:400]))
        await page.goto('https://localhost:8873/CRYPTOGENESIS/')
        run=page.evaluate
        assert await run('init()')==peers
        await site.aclose()
        data.clear()
        print('Original application stopped and source map cleared')
        for i in range(30):
            row=await run("async i=>call('checkblock(v)',await block(config.roots[i]))",i)
            assert row['height']==i+1 and row['tip']==n.doc['checkpoints'][i]['statement']['block_id']
            if i in (0,11,12,29):print('browser verified',row)
        await run("commit(call('grant()'))")
        grant=await run('recover()')
        assert grant['balance']==100 and grant['height']==31
        print('browser grant',grant)
        errors=[]
        page.on('response',lambda r:print('submit HTTP',r.url,r.status) if '/submit/' in r.url else None)
        page.on('requestfailed',lambda r:errors.append((r.url,r.failure)))
        lost=await run("""async()=>{try{window.signedOriginal=call('pay(7)');await commit(window.signedOriginal);return null}catch(e){return [e.name,e.message,localStorage.pending]}}""")
        print("lost ack observation",lost,errors)
        assert lost and lost[2]==log[1][2] and n.lab.current.height==32
        failed=list(errors)
        await first.aclose()
        print('A stopped, no acknowledgement')
        for port in [8873,8891]:
            try:
                reader,writer=await asyncio.open_connection('127.0.0.1',port)
            except ConnectionRefusedError:
                print('Confirmed closed',port)
            else:
                writer.close()
                raise AssertionError('Original service still available')
        assert hashes=={k:hashlib.sha256(v).hexdigest() for k,v in replica.items()}
        guest=await browser.new_page(service_workers='block',locale='fr-CA')
        requests=[]
        guest.on('request',lambda req:requests.append(req.url))
        await guest.goto('https://localhost:8875/CRYPTOGENESIS/')
        visit=guest.evaluate
        assert await visit('localStorage.length')==0
        assert await visit("config.owner='guest';init()")==peers
        history=await visit('catchUp()')
        assert history['last']['id']==log[1][2] and history['last']['height']==32
        assert [u.rsplit('/',1)[1] for u in requests if '/feed/test/' in u]==['8','16','24']
        print('Cold browser verified the interrupted payment',history)
        await visit("commit(call('grant()'))")
        awarded=(await visit('catchUp()'))['last']
        assert awarded['balance']==100 and awarded['height']==33
        print('New guest grant',awarded)
        assert await visit('''async()=>{
          const base=selected[0]
          const turn=await fetch(base+'/turn/test',{method:'POST'})
          const r=await fetch(base+'/submit/test',{method:'POST',headers:{'Content-Type':'application/json','X-TEST-Turn':await turn.text()},body:'{"tx":{},"proof":{}}'})
          return r.status
        }''')==403
        print('Grant quota exhausted, trying ordinary payment')
        await visit("commit(call('pay(3)'))")
        paid=(await visit('catchUp()'))['found']
        assert paid['height']==34 and paid['balance']==88
        assert not any('localhost:8873' in url for url in requests)
        print('New guest paid via B',paid)
        assert await run('localStorage.pending')==lost[2]
        # Interrupt after the pending block has been verified but before tip.
        refused=await run('''async()=>{
          const original=block
          let calls=0
          try{
            block=async k=>{if(++calls===2)throw Error("interrupted");return original(k)}
            await catchUp()
            return false
          }catch(e){return e.message==="interrupted"&&!!localStorage.pending}
          finally{block=original}
        }''')
        assert refused
        recovered=await run('catchUp()')
        a=recovered['found']
        assert a['id']==lost[2] and a['height']==32 and a['balance']==84
        assert recovered['last']['height']==34 and not await run('localStorage.pending')
        print('Interrupted catch-up resumed on B',recovered)
        assert n.gate.handled==[a['id']]
        repeated=await run('''async()=>{
          const base=selected[0]
          const turn=await fetch(base+'/turn/test',{method:'POST'})
          const r=await fetch(base+'/submit/test',{method:'POST',headers:{'Content-Type':'application/json','X-TEST-Turn':await turn.text()},body:JSON.stringify(window.signedOriginal)})
          return r.json()
        }''')
        assert repeated==dict(height=32,id=a['id'],cid=a['cid'],repeated=True) and n.lab.current.height==34
        print('Exact repeat returned original receipt at 32 with tip 34')
        await refusal_checks(n,page,a)
        await run("commit(call('pay(5)'))")
        b=(await run('catchUp()'))['found']
        assert b['height']==35 and b['balance']==70
        assert await run("async a=>call('verify_old(*v)',[await block(a.cid),a.id])",a)
        assert await run("async a=>{let o=await block(a.cid);o.receipt={};try{call('verify_old(*v)',[o,a.id]);return false}catch{return true}}",a)
        await run("commit(call('pay(1)'))")
        c=(await run('catchUp()'))['found']
        assert c['height']==36 and c['balance']==60
        assert (await visit('catchUp()'))['last']['tip']==c['tip']
        assert [x[:2] for x in log]==[(8891,31),(8891,32)]+[(8892,h) for h in range(33,37)]
        assert db.execute('select count(*) from pending').fetchone()==(0,)
        assert db.execute('select count(distinct tid) from blocks').fetchone()==(36,)
        evidence=dict(profile=profile,rows=[grant,a,awarded,paid,b,c],submits=log,assets=hashes,boundary=n.gate.boundary,repeated=repeated,final=n.gate.copies[1].floor())
        (base/'result.json').write_bytes(raw(evidence))
        (base/'history.json').write_bytes(raw(n.doc))
        print('Both wallets verified through 36',c)
        replay=p.replay(n.doc,False)
        balances=replay['rows'][-1]['accounts']
        assert replay['tip']==c['tip'] and balances['visitor']==[60,3] and balances['guest']==[88,1]
        assert sum(v[0] for v in balances.values())==10000
        assert sum(a['id'] in r['ids'] for r in replay['rows'])==1
        assert any(url==peers[0]+'/submit/test' for url,err in failed)
        print('PASS cold native replay',balances)
