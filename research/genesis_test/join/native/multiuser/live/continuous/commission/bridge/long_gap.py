"""Exercise only in the isolated packaged trial. Never use an installed path."""
import asyncio
from contextlib import AsyncExitStack
import json
import secrets
import time
from unittest.mock import patch

from aiohttp import web
from package_recovery import PIN, package
import edge
from edge import require, digest, entrance
from indexed import Replica
from private_service import Binding
from proofs import Archive
from wallets import balance, quote


async def exercise(browser,room,pin,run,pair,services,stack,kit,fronts,client,successor,create,transfer,rows):
    await services.aclose()
    root=package(client,run/'package')
    replica=Replica(pair.b)
    lost=asyncio.Event()
    broken=asyncio.Event()
    started=time.monotonic()
    armed=False
    interrupt=False
    seen=[]
    replies=[]
    submitted=[]
    def event(name,*args):
        print('RECOVERY',round(time.monotonic()-started,3),name,*args,flush=True)
    async def restart(ports):
        nonlocal services
        await services.aclose()
        services=await stack.enter_async_context(AsyncExitStack())
        async def listen(context,app,port,tls):
            if port!=8765 and port not in ports:
                return
            runner=web.AppRunner(app,access_log=None,handler_cancellation=False)
            @web.middleware
            async def observe(req,handler):
                nonlocal armed
                if interrupt and req.path.startswith('/ipfs/'):
                    broken.set()
                    raise web.HTTPServiceUnavailable()
                if req.method=='POST' and req.path.startswith('/submit/'):
                    packet=await req.json()
                    seen.append((port,packet['id']))
                    event('POST',port,packet['id'])
                    response=await handler(req)
                    disposition=json.loads(response.body) if response.status==200 else {}
                    replies.append((packet['id'],response.status,disposition))
                    if armed and port==8871 and response.status==200:
                        submitted.append(await req.text())
                        armed=False
                        await site.stop()
                        if req.transport:
                            req.transport.abort()
                        lost.set()
                        event('ACK-LOST',port,packet['id'])
                    return response
                return await handler(req)
            if port!=8765:
                app.middlewares.insert(1,observe)
                app.middlewares.insert(2,replica.middleware())
            await runner.setup()
            context.push_async_callback(runner.cleanup)
            site=web.TCPSite(runner,'127.0.0.1',port,ssl_context=tls)
            await site.start()
        with patch('edge.policy',successor), patch('edge.listen',listen), patch('edge.BROWSER',PIN):
            directory=await entrance(services,kit,fronts,root/'web',run,
                                     installed=Binding(run,run/'spool',pin))
        require(digest(directory.trust)==pin,'Changed trust')
        event('RESTART',ports,directory.version)
    async def original():
        ctx=await browser.browser_type.launch_persistent_context(str(run/'owner-profile'),
            executable_path=str(kit/'chromium'),service_workers='block',
            args=['--disable-gpu','--disable-background-networking','--no-proxy-server',
                  '--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            page=await ctx.new_page()
            page.set_default_timeout(300000)
            await page.goto('https://localhost:8871/?en&net='+pin)
            await page.click('#join[href]')
            return page
        except BaseException:
            await ctx.close()
            raise
    await restart([8871])
    p=await original()
    try:
        await p.click('#create')
        await p.click('#get:enabled')
        await balance(p,100)
        require(len(rows())==31,'Grant height')
        address=await p.text_content('#account')
        await quote(p,7)
        armed=True
        await p.click('#send')
        await asyncio.wait_for(lost.wait(),90)
        tx=seen[-1][1]
        await p.wait_for_selector('#resume:visible',timeout=150000)
        require(tx in await p.text_content('#pendingid'),'Pending ID missing')
        password=secrets.token_urlsafe(32)
        await p.locator('#recovery summary').click()
        await p.fill('#savePass',password)
        async with p.expect_download(timeout=30000) as download:
            await p.click('#backup')
        file=await download.value
        encrypted=(await file.path()).read_bytes()
        await file.delete()
    finally:
        await p.context.close()
    event('OWNER-CLOSED')
    # A browser transport can replay a POST over an existing pooled connection
    # when the socket disappears. Check new admissions separately from requests.
    attempts=sum(x==tx for _,x in seen)
    outcomes=[(status,msg) for tid,status,msg in replies if tid==tx]
    require(attempts==len(outcomes) and outcomes.count((200,{'queued':tx}))==1 and
            all(status in (409,429,503) or (status==200 and msg in ({'queued':tx},{'known':tx}))
                for status,msg in outcomes),'Unexpected admission after disconnect')
    event('DELIVERIES',tx,attempts,'QUEUED',1)
    for _ in range(480):
        if len(rows())==32 and rows()[-1]['ids']==[tx]:
            break
        await asyncio.sleep(.5)
    else:
        raise ValueError('Unresolved payment')
    pair.update()
    replica.advance()
    def account(balance,nonce):
        row=pair.b.chain.state['accounts'][address]
        require((row['balance'],row['nonce'])==(balance,nonce),'Unexpected debit or nonce')
        event('ACCOUNT',pair.b.chain.height,address,balance,nonce)
    account(84,1)
    body=json.loads(submitted[0])['item']['body']
    require(body['nonce']==0 and body['payload']['amount']==7 and body['payload']['fee']==9,'Wrong signed charge')
    await restart([8872])
    try:
        _,writer=await asyncio.open_connection('127.0.0.1',8871)
    except ConnectionRefusedError:
        event('A-OFF')
    else:
        writer.close()
        raise ValueError('Original still reachable')
    guest=await create('fr',8872)
    try:
        for n in range(1,10):
            await transfer(guest,1,100-10*n)
            event('GUEST',len(rows()),100-10*n)
    finally:
        await guest.context.close()
    require(len(rows())==42,'Gap')
    await services.aclose()
    pair.update()
    account(84,1)
    floor=pair.b.floor()
    pair.a.close()
    pair.a.path.rename(run/'retired-index')
    # Only the surviving, revalidated index supplies the lost payment.
    pair.b.close()
    pair.b=Archive(pair.b.path,pair.profile,pair.pins,floor,budget=256<<20)
    replica=Replica(pair.b)
    require(replica.locate(tx)['height']==32,'Lookup')
    event('REPLICA-ONLY',floor['height'])
    pair.a=Archive(run/'proofs/replacement',pair.profile,pair.pins,None,budget=256<<20)
    for h in range(1,43):
        objects=pair.b.objects(h)
        pair.a.receive(next(iter(objects)),objects.__getitem__)
    pair.guard.refresh(pair.a,pair.b)
    await restart([8872])
    guest,url=await __import__('wallets').new(browser,'fr',pin)
    try:
        await guest.goto(url.replace(':8871',':8872'))
        await guest.click('#join[href]')
        await guest.click('#restore')
        await guest.set_input_files('#file',dict(name='backup.json',mimeType='application/json',buffer=encrypted))
        await guest.fill('#pass',password)
        interrupt=True
        await guest.click('#importNow')
        await asyncio.wait_for(broken.wait(),60)
        event('INTERRUPTED')
        await guest.wait_for_selector('#resume:visible',timeout=120000)
        interrupt=False
        await restart([8872])
        await guest.reload()
        await balance(guest,84)
        require(tx in await guest.text_content('#ref') and await guest.text_content('#account')==address,'Origin restore')
        event('RESTORED-B',replica.reads,replica.lookups)
    finally:
        await guest.context.close()
    # Rebind the same authenticated application origin to a new process.
    await restart([8871])
    p=await original()
    try:
        await balance(p,84)
        require(tx in await p.text_content('#ref') and await p.text_content('#account')==address,'Cold profile')
        event('COLD-PROFILE',replica.reads,replica.lookups)
        require(sum(x==tx for _,x in seen)==attempts,'Automatic resubmission')
        # A separate transport-duplication control, after recovery. No signing.
        result=await p.evaluate('''async packet=>{
            await reserve()
            try{
              const response=await fetch('/submit/'+scope,{method:'POST',body:packet,
                credentials:'omit',redirect:'error',headers:{'Content-Type':'application/json','X-TEST-Turn':turn}})
              return response.ok?await response.json():response.status
            }finally{await releaseTurn()}
        }''',submitted[0])
        require(result=={'known':tx} and len(rows())==42 and not (run/'spool/in/offer').exists(),'Duplicate not recognized')
        event('KNOWN',tx)
        await transfer(p,5,70)
    finally:
        await p.context.close()
    pair.update()
    require(len(rows())==43 and sum(tx in r['ids'] for r in rows())==1 and
            sum(x==tx for _,x in seen)==attempts+1,'Duplicate')
    row=pair.b.chain.state['accounts'][address]
    require(row['balance']==70 and row['nonce']==2,'Incorrect state')
    require(sum(a['balance'] for a in pair.b.chain.state['accounts'].values())==10000,'Supply')
    account(70,2)
    event('PASS',tx,rows()[-1]['ids'],row['balance'],row['nonce'])
    await services.aclose()
