"""Run from a verified disposable kit. Output only public TEST evidence."""
from pathlib import Path
import json,sys,subprocess,time,tempfile,mimetypes,hashlib,os
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from guard import verify,sha,raw
trusted=sys.argv[2]
verify(trusted)
chromium=Path(sys.argv[3]).resolve()
if sha(chromium.read_bytes())!='78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121':
    raise ValueError('Browser changed')
out=Path(sys.argv[1]).resolve()
out.mkdir()
def require(ok):
    if not ok: raise ValueError('Inconsistent TEST evidence')
def save(name,value):
    (out/(name+'.json')).write_text(json.dumps(value,sort_keys=True,separators=(',',':')))
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def worker(name,binding="new"):
    wd=Path(tmp)/name
    if binding=="new": wd.mkdir(mode=0o700)
    proc=subprocess.Popen([sys.executable,'-ISB',root/'service.py',trusted,name,binding],
        cwd=wd,env={'PATH':'/usr/bin:/bin','HOME':str(wd)},
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    stack.callback(proc.wait)
    stack.callback(proc.terminate)
    def call(*args):
        proc.stdin.write(json.dumps(args)+'\n')
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())
    call.proc=proc
    return call
def parts():
    return dict(profile=json.dumps(cfg),**{k:list(map(json.dumps,v)) for k,v in history.items()})
def certify(item):
    start=time.monotonic()
    active=list(voters.values())[:3]
    for v in active: require(v('admit',item)!={'rejected':True})
    if len(history['seals'])==2:
        restart('pending')
        require(all(v('measure')['pending']==[digest(item)] for v in list(voters.values())[:3]))
        active=list(voters.values())[:3]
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
    require(set(cfg['genesis']['validators'])==set(voters))
    bindings={n:digest(dict(runtime=trusted,seat=n,profile=digest(cfg),identity=digest(roster[n]))) for n in voters}
    save('session',dict(runtime=trusted,profile=digest(cfg),bindings=bindings,roster=roster))
    def measure(stage):
        measurements={n:v('measure') for n,v in voters.items()}
        for n,m in measurements.items():
            require(m['runtime']==trusted and m['seat']==n and m['identity']==digest(roster[n])
                and m['profile']==digest(cfg) and m['height']==len(history['seals']))
        save(stage,measurements)
    refusals={}
    def refuse(label,reason,pin=trusted,binding=None,checkpoint=None,seat='seat-a',code=root):
        folder=Path(tmp)/'seat-a'
        cmd=[sys.executable,'-ISB',code/'service.py',pin,seat,binding or bindings['seat-a']]
        r=subprocess.run(cmd,input=raw(['restore',roster,checkpoint or history['checkpoints'][-1]])+b'\n',
            cwd=folder,env={'PATH':'/usr/bin:/bin','HOME':str(folder)},capture_output=True,timeout=45)
        require(r.returncode>0 and not r.stdout and reason.encode() in r.stderr)
        refusals[label]=reason
    def restart(stage):
        if stage=='funded': refuse('duplicate process','wallet is already open')
        print('terminating',stage,flush=True)
        for v in voters.values(): v.proc.kill()
        for v in voters.values(): require(v.proc.wait()==-9)
        cp=history['checkpoints'][-1]
        if stage=='funded':
            refuse('wrong runtime','runtime pin',pin='0'*64)
            refuse('wrong identity','deployment binding',seat='seat-b')
            refuse('wrong profile','deployment binding',binding='0'*64)
            refuse('old checkpoint','checkpoint rollback',checkpoint=history['checkpoints'][0])
            import shutil
            alt=Path(tmp)/'changed'
            shutil.copytree(root,alt)
            with (alt/'baseline/cryptogenesis/ledger.py').open('ab') as f: f.write(b'\n')
            refuse('changed module','runtime substitution',code=alt)
            for path,msg in [('vote.json','missing wallet'),('seat-a/pending.db','missing database')]:
                p=Path(tmp)/'seat-a'/path
                backup=p.with_name('unavailable')
                p.rename(backup)
                try: refuse(path,msg)
                finally: backup.rename(p)
            save('refusals',refusals)
        if stage=='reopened':
            save('refusals',refusals)
        for n in voters:
            voters[n]=ops[n]=worker(n,bindings[n])
        for n,v in voters.items():
            report=v('restore',roster,cp)
            require(report['tip']==cp['statement']['block_id'])
        measure(stage)
        print('restored',stage,flush=True)
    measure('before')
    h,_=certify(ops['sponsor']('permit'))
    pins=dict(chain=cfg['chain'],pin=cfg['pin'],**{k:h[k] for k in ('height','tip','head')})
    pw=stack.enter_context(sync_playwright())
    browser=pw.chromium.launch(executable_path=str(chromium),args=['--disable-gpu','--disable-background-networking'])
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
    restart('funded')
    start=time.monotonic()
    item=call('send','recipient',7)
    txid=call('identify',item)
    row,elapsed=certify(item)
    require(row['ids']==[txid])
    check=page()('receipt',parts(),pins,txid)
    end=time.monotonic()-start
    require(check['tip']==row['tip'] and check['amount']==7 and check['fee']==9)
    measure('settled')
    restart('reopened')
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
