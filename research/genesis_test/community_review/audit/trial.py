"""Run from a verified disposable kit. Output only public TEST evidence."""
from pathlib import Path
import json,sys,subprocess,time,tempfile,mimetypes,hashlib,os
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
root=Path.cwd()
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preflight import verify,read,sha,raw
lock=read(sys.argv[2])
trusted=sys.argv[3]
if sha(raw(lock))!=trusted or lock['scope']!='isolated Experimental TEST':
    raise ValueError('Untrusted rehearsal runtime')
if lock['inputs']['audit/trial.py']!=sha(Path(__file__).read_bytes()):
    raise ValueError('Driver changed')

out=Path(sys.argv[1]).resolve()
out.mkdir()
def require(ok):
    if not ok: raise ValueError('Inconsistent TEST evidence')
def save(name,value):
    (out/(name+'.json')).write_text(json.dumps(value,sort_keys=True,separators=(',',':')))
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def worker(name):
    wd=Path(tmp)/name
    wd.mkdir()
    proc=subprocess.Popen([sys.executable,'-ISB',Path(__file__).with_name('seat.py').resolve(),root],
        cwd=wd,env={'PATH':'/usr/bin:/bin','HOME':str(wd),'LD_LIBRARY_PATH':str(root/'NODE-P1/lib')},
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    stack.callback(proc.wait)
    stack.callback(proc.terminate)
    def call(*args):
        proc.stdin.write(json.dumps(args)+'\n')
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())
    return call
def parts():
    return dict(profile=json.dumps(cfg),**{k:list(map(json.dumps,v)) for k,v in history.items()})
def certify(item):
    start=time.monotonic()
    active=list(voters.values())[:3]
    for v in active: require(v('admit',item)!={'rejected':True})
    time.sleep(.75)
    frames=[]
    for _ in range(60):
        responses=[v('poll',[x for j,x in enumerate(frames) if i!=j]) for i,v in enumerate(active)]
        frames=[x['frame'] for x in responses]
        seal=next((x['seal'] for x in responses if x['seal']),None)
        if seal: break
        time.sleep(.1)
    require(seal)
    first=ops['witness-1']('attest',seal)
    proofs=[first,ops['witness-2']('attest',seal,first)]
    rows=[v('accept',seal,proofs) for v in ops.values()]
    row=rows[0]
    require(all(r==row for r in rows))
    for k,v in zip(history,[seal,row['checkpoint'],row['receipts']]): history[k].append(v)
    print('certified',row['height'],row['tip'],flush=True)
    return row,time.monotonic()-start
with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
    voters={'seat-'+s:worker('seat-'+s) for s in 'abcd'}
    ops={**voters,**{n:worker(n) for n in ['sponsor','witness-1','witness-2','witness-3']}}
    roster={n:v('enroll_role',n) for n,v in ops.items()}
    proposal=worker('profile')('commission',roster)
    cfg=proposal['profile']
    for v in ops.values(): require(v('bind_roster',roster,proposal['digest'])==cfg)
    history=dict(seals=[],checkpoints=[],receipts=[])
    # Only disposable locally generated keys. No external enrollment or live activation.
    require(digest(cfg)==proposal['digest'])
    require(cfg['genesis']['name']=='JOIN native private TEST')
    require(set(cfg['genesis']['validators'])==set(lock['seats'])==set(voters))
    local=dict(lock,profile_sha256=digest(cfg))
    local_pin=digest(local)
    save('session',dict(runtime=trusted,profile=digest(cfg),binding=local_pin))
    def measure(stage):
        measurements={n:v('measure') for n,v in voters.items()}
        for n,m in measurements.items():
            verify(root,local,local_pin,cfg,n,roster[n]['vote'],stage,m)
        save(stage,measurements)
    measure('before')
    h,_=certify(ops['sponsor']('permit'))
    pins=dict(chain=cfg['chain'],pin=cfg['pin'],**{k:h[k] for k in ('height','tip','head')})
    pw=stack.enter_context(sync_playwright())
    browser=pw.chromium.launch(executable_path=str(root/'chromium'),args=['--disable-gpu','--disable-background-networking'])
    stack.callback(browser.close)
    def page():
        p=browser.new_page(service_workers='block')
        def route(r):
            prefix='http://localhost/'
            url=r.request.url
            if url==prefix: return r.fulfill(content_type='text/html',body='<script src="/runtime.js"></script>')
            f=(root/'web'/url[len(prefix):]).resolve()
            if not url.startswith(prefix) or not f.is_relative_to(root/'web') or not f.is_file(): return r.abort()
            r.fulfill(path=f,content_type=mimetypes.guess_type(str(f))[0] or 'application/octet-stream')
        p.context.route('**/*',route)
        p.on('console',lambda m:print(m.text[:140],flush=True))
        p.on('pageerror',lambda e:print(str(e)[:140],flush=True))
        p.goto('http://localhost/')
        p.evaluate('()=>{window.run=role()}')
        def invoke(*args):
            print(args[0],flush=True)
            return p.evaluate("(a)=>Promise.race([run(...a),new Promise((_,reject)=>setTimeout(()=>reject(Error(a[0])),60000))])",args)
        return invoke
    call=page()
    call('recover',parts(),pins)
    grant=call('grant')
    certify(ops['sponsor']('permit',grant))
    require(call('check_grant',parts(),pins,grant['body'])==100)
    start=time.monotonic()
    item=call('send','recipient',7)
    txid=call('identify',item)
    row,elapsed=certify(item)
    require(row['ids']==[txid])
    check=page()('receipt',parts(),pins,txid)
    end=time.monotonic()-start
    require(check['tip']==row['tip'] and check['amount']==7 and check['fee']==9)
    measure('settled')
    for v in voters.values(): require(v('reopen_store')==row['tip'])
    measure('reopened')
    require(page()('receipt',parts(),pins,txid)==check)
    data=dict(cfg,**history)
    replay=worker('cold')('audit',data)
    require(replay['tip']==row['tip'] and replay['rows'][-1]['settlements']==[check['settlement']])
    prev,last=[r['accounts'] for r in replay['rows'][-2:]]
    for accounts in [prev,last]: require(sum(v[0] for v in accounts.values())==10000)
    for name in prev:
        require(last[name][0]-prev[name][0]=={check['sender']:-16,'recipient':7,'fees':9}.get(name,0))
    save('history',data)
    save('pins',pins)
    save('replay',replay)
    save('browser',dict(check=check,chromium=browser.version,transaction_sha256=digest(item),
        certification_seconds=elapsed,through_verification_seconds=end,genesis_sha256=digest(cfg['genesis'])))
    print('verified',check)
