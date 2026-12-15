"""One machine only. Driver controls outages and copies public CARs, never signs or orders."""
import hashlib, os, time, sys, json, subprocess, threading, http.server, functools, shutil, tempfile
from contextlib import ExitStack
from pathlib import Path
from playwright.sync_api import sync_playwright
from client import Static
from lab_lock import lab_slot
terminate_wallet='--terminate-wallet' in sys.argv
direct='--direct' in sys.argv
use_webkit=direct or '--webkit' in sys.argv
opts=dict(direct=direct,ice=[])
if direct:
    from loopback_stun import sock
    opts['ice']=['stun:127.0.0.1:'+str(sock.getsockname()[1])]
out=Path(sys.argv[1])
out.mkdir()
epoch=time.monotonic()
def event(what,kind='harness'):
    with (out/'events.jsonl').open('a') as f:
        print(json.dumps(dict(t=round(time.monotonic()-epoch,3),event=what,kind=kind)),file=f)
event('start')
base="http://127.0.0.1:"
ports=[18963,18964] if direct else [18965,18966]

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def wait(test):
    for _ in range(450):
        if test():
            return
        time.sleep(.1)
    raise TimeoutError()

def serve(stack,directory='web'):
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory=str(directory)))
    threading.Thread(target=s.serve_forever,daemon=True).start()
    stack.callback(s.server_close)
    stack.callback(s.shutdown)
    return s

def stop(p):
    if p.poll() is None:
        p.terminate()
        p.wait(timeout=10)

def save(name,value):
    (out/name).write_text(json.dumps(value))

with ExitStack() as stack:
    if os.environ.get('JOIN_DIAGNOSTIC')!='overlap':
        stack.enter_context(lab_slot())
    root=Path(stack.enter_context(tempfile.TemporaryDirectory()))
    dirs=[root/i for i in ['A','B']]
    providers=[]
    for d,port in zip(dirs,ports):
        d.mkdir()
        log=out/(d.name+'.log')
        p=subprocess.Popen(['node','relay.mjs',d,str(port)],
            stdout=stack.enter_context(log.open('w')),stderr=subprocess.STDOUT)
        providers.append(p)
        stack.callback(stop,p)
        wait(lambda:'ready' in log.read_text() or p.poll()!=None)
        require(p.poll() is None,'Provider unavailable')
    entry=shutil.copytree('launch',root/'entry')
    first,second=serve(stack),serve(stack,entry)
    pw=stack.enter_context(sync_playwright())
    def start(origin,suffix=None,webkit=False,profile=None):
        if profile:
            ctx=pw.chromium.launch_persistent_context(str(root/profile),executable_path=os.getenv('CHROMIUM'),
                args=['--disable-gpu','--disable-background-timer-throttling'],
                viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(95000)
            page.on('crash',lambda _:event('target_crash',profile))
            page.on('pageerror',lambda _:event('page_error',profile))
            page.goto(suffix or base+str(origin.server_port)+'/role.html')
            if suffix:page.locator('#get').wait_for(state='attached',timeout=60000)
            return ctx,page
        b=pw.webkit.launch() if webkit else pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu','--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
        page=b.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        kind='webkit' if webkit else 'chromium'
        event('start',kind)
        page.on('crash',lambda _:event('target_crash',kind))
        page.on('pageerror',lambda _:event('page_error',kind))
        b.on('disconnected',lambda _:event('disconnected',kind))
        page.set_default_timeout(95000)
        page.on('console',lambda m:print(m.text[:240],flush=True))
        page.on('pageerror',lambda m:print(str(m)[:900],flush=True))
        page.goto(suffix or base+str(origin.server_port)+'/role.html')
        if suffix:page.locator('#get').wait_for(state='attached',timeout=60000)
        return b,page
    names=['seat-a','seat-b','seat-c','seat-d','witness-1','witness-2','witness-3','sponsor']
    urls=[base+str(port) for port in ports]
    subprocess.run(['node','distribute.mjs',*urls],check=True)
    app=json.loads(Path('app.json').read_bytes())
    operators={}
    for name in names:
        b,page=start(first,webkit=use_webkit and name in ('seat-a','seat-b'),profile='signer' if terminate_wallet and name=='seat-d' else None)
        operators[name]=(b,page)
        page.on('console',lambda m,role=name: print(role,m.text[:1100]) if m.type=='error' else None)
        page.evaluate("n=>{enroll(n).then(r=>window.pub=r).catch(fail)}",name)
    roster={}
    for name,(_,page) in operators.items():
        page.wait_for_function('window.pub',timeout=180000)
        roster[name]=page.evaluate('window.pub')
    print('Public role policies ready')
    q=operators['sponsor'][1]
    result=q.evaluate("""async r=>{const reader=role();try{return await reader('commission',r)}finally{reader.close()}}""",roster)
    cfg=dict(**opts,app=app['root'],roster=roster,profileDigest=result['digest'],providers=urls,relays=urls,approvers=['witness-1','witness-2'])
    pin=q.evaluate("cfg=>shaHex(enc.encode(canon(cfg)))",cfg)
    for _,page in operators.values():
        page.evaluate("async a=>activate(...a)",[cfg,pin])
    q.locator('#seed').click()
    print("Initial TEST payment requested")
    watch=operators['witness-2'][1]
    def head(h):
        for i in range(480):
            raw=watch.locator('#anchor').input_value()
            if raw and json.loads(raw)['height']==h:
                return json.loads(raw)
            if i%50==0:
                print([p.locator('#status').inner_text() for b,p in operators.values()])
            time.sleep(.25)
        raise TimeoutError('checkpoint')
    pins=head(1)
    print('Observed',pins['height'],pins['copies'])
    require(pins['copies']==2,'Need 2 stores')
    save('first.json',pins)
    stop(providers[0])
    first.shutdown()
    first.server_close()
    session=dict(**opts,format='field-1',pins=pins,providers=urls,relays=urls,app=app['root'],
        source='e555d866a85fbebf918fcf0761ec62bbf0dba388',launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',
        primitive=app['files']['pq.js']['sha256'],commission=pin,dependencies=hashlib.sha256(Path('package-lock.json').read_bytes()).hexdigest())
    (entry/'session.json').write_text(json.dumps(session))
    print('Route A and initial origin offline')
    fingerprint=hashlib.sha256((entry/'session.json').read_bytes()).hexdigest()
    invitation=base+str(second.server_port)+'/#'+fingerprint
    client,y=start(second,invitation,webkit=use_webkit,profile='wallet' if terminate_wallet else None)
    if not use_webkit:y.context.grant_permissions(['clipboard-read','clipboard-write'],origin=base+str(second.server_port))
    def shot(page,label):
        page.screenshot(path=out/(label+'.png'))
        require(page.evaluate('document.body.scrollWidth<=innerWidth'),'layout overflow')
    def until(page,target):
        for i in range(700):
            if page.evaluate(target):
                return
            if i%75==0:
                print('waiting',target,page.locator('article').inner_text()[:160],
                    [p.locator('#status').inner_text() for b,p in operators.values()])
            if page.locator('#retry').is_visible() or page.evaluate("message==='absent'"):
                shot(page,'failure')
                raise ValueError(page.locator('#message').inner_text())
            time.sleep(.125)
        raise TimeoutError(target)
    event('wallet_open')
    shot(y,'get')
    y.locator('#get').click()
    until(y,"!document.querySelector('#form').hidden")
    require(y.locator('#funds').inner_text()=='100 TEST','Funding')
    print('funded')
    shot(y,'send')
    for value in ('0','92','-1','0.1','1e2',''):
        y.locator('#amount').fill(value)
        require(y.locator('#send').is_disabled(),'Invalid amount')
    y.locator('#to').select_option('bob')
    y.locator('#amount').fill('11')
    shot(y,'chosen')
    for name in ['seat-c','seat-d']:
        operators[name][1].locator('#pause').click()
    if direct:
        save('before.json',y.evaluate("directPeer.report()"))
    y.locator('#send').click()
    until(y,"state==='pending'")
    require(y.locator('#copy').is_hidden() and y.locator('#verify').is_hidden(),'Early finality')
    pending=y.url
    event('pending')
    shot(y,'pending')
    y.wait_for_timeout(5500)
    require(y.evaluate("state==='pending'") and watch.evaluate('height')==2,'Two-vote finality')
    if direct:
        save('during.json',y.evaluate("directPeer.report()"))
        save('validator.json',operators['seat-a'][1].evaluate("directPeer.report()"))
        save('other.json',operators['seat-b'][1].evaluate("directPeer.report()"))
        y.evaluate("sessionStorage.setItem('direct','off')")
    save('paused.json',y.evaluate('({...metrics,liveDown:channel?.rx,liveUp:channel?.tx})'))
    if terminate_wallet:
        import psutil
        old=pending.split('/')[-1]
        require(all(operators[n][1].evaluate('started&&height===2') for n in ('seat-a','seat-b')),'Not admitted')
        require(y.evaluate('async id=>!!await storedIntent(scope,cfg.pins.chain,id)',old),'Missing durable payment')
        # Terminate only the disposable wallet process launched under this test directory.
        matches=[]
        for proc in psutil.Process().children(recursive=True):
            try:
                args=proc.cmdline()
                if '--user-data-dir='+str(root/'wallet') in args and not any(x.startswith('--type=') for x in args):
                    matches.append(proc)
            except psutil.NoSuchProcess:pass
        require(len(matches)==1,'Unidentified wallet process')
        event('kill_after_admission')
        matches[0].kill()
        matches[0].wait(timeout=10)
        time.sleep(.5)
        client,y=start(second,invitation,profile='wallet')
        y.context.grant_permissions(['clipboard-read','clipboard-write'],origin=base+str(second.server_port))
        y.wait_for_function("state==='pending'&&channel?.tx>10000")
        require(y.evaluate('txid')==old,'Transaction changed during process restart')
        save('retry.json',dict(initial=old,reopened=y.evaluate('txid'),wallet_ws_out=y.evaluate('channel.tx')))
        event('retry_after_restart')
    else:
        y.reload()
    y.locator('#outcome').wait_for()
    require(y.evaluate("state==='pending'"),'Lost pending state')
    operators['seat-c'][1].locator('#pause').click()
    until(y,"state==='final'")
    event('final')
    shot(y,'final')
    if not y.evaluate("verified"):y.locator('#verify').click()
    until(y,'verified')
    y.locator('#copy').click()
    y.wait_for_function("['manual','copied'].includes(message)")
    link=y.evaluate("message==='manual'?document.querySelector('#fallback').value:share('receipt/'+rootCID+'/'+txid)") if use_webkit else y.evaluate("navigator.clipboard.readText()")
    require(link.startswith(invitation+'/receipt/') and pending.split('/')[-1]==link.split('/')[-1],'Copy link')
    shot(y,'verified')
    last=head(3)
    require(last['cid'] in link,'Wrong CID')
    save('last.json',last)
    save('times.json',dict(initial=y.evaluate('metrics.timeOrigin'),completed=y.evaluate('metrics.timeOrigin+metrics.verified')))
    save('browser.json',watch.evaluate('({ ...historyBundle.profile,seals:historyBundle.seals,checkpoints:historyBundle.checkpoints,receipts:historyBundle.receipts })'))
    save('metrics.json',y.evaluate('metrics'))
    saved=y.locator('#identity').text_content()
    require(last['ids'][0] in saved,'Missing payment ID')
    y.goto('about:blank')
    y.goto(pending)
    y.locator('#outcome').wait_for()
    y.wait_for_function("verified&&state==='final'")
    require(y.evaluate("metrics.wsUp===0"),'Saved receipt required a resend')
    require(y.locator('#identity').text_content()==saved,'Lost ack recovery')
    client.close()
    if terminate_wallet:
        # With the receipt now durably retained, opening the original invitation verifies
        # a second time without signing or submitting.
        returned,r=start(second,invitation,profile='wallet')
        r.wait_for_function("verified&&state==='final'")
        require(r.evaluate("txid===paid.id&&metrics.wsUp===0") and r.evaluate('txid')==old,'Unexpected return')
        require(r.evaluate("async()=>!(await paymentSlot(scope)).raw"),'Signed envelope retained')
        event('receipt_only_return')
        returned.close()
    if '--repeat' in sys.argv:
        # The same invitation must work even after the sponsor nonce has advanced.
        again,secondguest=start(second,invitation,webkit=use_webkit)
        secondguest.locator('#lang').click()
        secondguest.locator('#get').click()
        until(secondguest,"!document.querySelector('#form').hidden")
        require(secondguest.locator('#funds').inner_text()=='100 TEST','Second grant')
        save('repeat.json',head(4))
        save('four.json',watch.evaluate('({ ...historyBundle.profile,seals:historyBundle.seals,checkpoints:historyBundle.checkpoints,receipts:historyBundle.receipts })'))
        shot(secondguest,'repeat')
        again.close()
    for b,p in operators.values():
        b.close()
    print('Operators closed')
    if terminate_wallet:
        restored=stack.enter_context(http.server.ThreadingHTTPServer(('127.0.0.1',first.server_port),functools.partial(Static,directory='web')))
        threading.Thread(target=restored.serve_forever,daemon=True).start()
        stack.callback(restored.shutdown)
        context,probe=start(restored,profile='signer')
        result=probe.evaluate('''async ([cfg,digest])=>{
          const journalRows=await new Promise((ok,no)=>{
            const req=indexedDB.open('join-native-test-v1')
            req.onsuccess=()=>{const r=req.result.transaction('journals').objectStore('journals').count();r.onsuccess=()=>ok(r.result)}
            req.onerror=no
          })
          const idle=!work&&!peer
          const next=await enroll('seat-d')
          const changed=canon(next)!==canon(cfg.roster['seat-d'])
          let refused=false
          try{await activate(cfg,digest)}catch(e){refused=String(e).includes('Enrollment mismatch')}
          let stopped=false
          try{await work('poll',[])}catch(e){stopped=String(e).includes('Worker stopped')}
          return {journalRows,idle,changed,refused,stopped,noTransport:!peer}
        }''',[cfg,pin])
        save('halt.json',result)
        require(all(result.values()),'Unsafe signer restore')
        context.close()
        restored.shutdown()
        restored.server_close()
        event('restored_signer_refused')
    cold,z=start(second,link)
    z.wait_for_function("verified&&state==='final'")
    require(z.locator('#identity').text_content()==saved,'Wrong ID')
    require(z.locator('#sum').inner_text()=='11 TEST' and 'bob' in z.locator('#who').inner_text(),'Wrong amount')
    shot(z,'recipient')
    save('reader.json',z.evaluate('metrics'))
    z.set_viewport_size(dict(width=320,height=640))
    z.locator('#lang').click()
    shot(z,'fr')
    z.goto('about:blank')
    z.goto(link[:-1]+('0' if link[-1]!='0' else '1'))
    z.locator('#outcome').wait_for()
    z.wait_for_function("state==='bad'")
    require(z.locator('#copy').is_hidden(),'Altered link')
    z.goto('about:blank')
    z.goto(invitation+'/receipt/'+pins['cid']+'/'+pins['ids'][0])
    z.locator("#outcome").wait_for()
    z.wait_for_function("verified&&state==='final'")
    require(z.locator('#sum').inner_text()=='1 TEST','First receipt')
    print('Complete',cold.version)
    cold.close()
