"""Offline h1088 TEST comparison. Only use disposable browser profiles.

Use community on PYTHONPATH, installed TEST dependencies, psutil and Playwright.
Provide the separately pinned archive from #188 comment 7740785996. Example

python measure_return.py FILE.zip ../index.html CHROMIUM NEW_DIR \
    fresh=R10/app.js return=R10/app.js profile=OUT.js
python measure_return.py FILE.zip ../index.html CHROMIUM OTHER_NEW_DIR \
    fresh=R11/app.js return=R11/app.js control=R10/app.js repeat=R11/app.js

These are isolated browser replays. For each leg, use a new Chromium process,
the recorded issuance clock plus ten seconds, real elapsed waits and the
original per-edge rate limiter. The primary fails on every return. Origin
and profile directory persist. No live host, signing material, TLS traffic,
device or independent operator evidence. API payload bytes exclude the UI,
failed connections and framing. The wall timer runs from navigation to a
visible verified receipt. ready and catchup are browser clock marks in ms
relative to clock installation (before navigation). Use their DIFFERENCE
for the receipt lag from the verified checkpoint. CPU seconds are sampled
process user + system. Peak summed browser RSS can count shared pages twice.
"""
from pathlib import Path
import sys,time,hashlib,json,threading,tempfile,datetime
from zipfile import ZipFile
from urllib.parse import urlsplit
import psutil
from playwright.sync_api import sync_playwright
from cryptogenesis import codec,submission
from edge import Limits
from worker import identified

SITE='https://wallet.invalid'
A='https://first.invalid'
B='https://backup.invalid'
PIN='786b6ce532597de59ce0d494ee291af01efbc979b90c41d20da85fbd67f75c66'
# Out-of-band archive pin above authenticates both witness checkpoints.
# Explicit digests prevent accidental substitution in the controller.
FIRST='e1d6f6b55252a3da39e0aa1aa1385725968c5274643f913b99b0e3788e14c253'
HEAD='7ea96d6a050b1a1ba21ec7e88de1371568f41390d6236d75d4bb1410506f36e0'
APPS={'71fea0f482a681f0ba2ccb55f80345f68827de48ff7fcb8121da571ce4d4cd65',
      'fa926c032c94ef5ac9d6febf68c3bbc6549d5e7cd0a1551390113aeb51f870c2'}
PROFILE='c6cf539edd8882356faf65e43b8d23ea96446bc04fe20072fe2a194ed388db41'
TX='71044ceae9a6c0b5dd9e57209aaa4857b5b436d8b5d85380db77c318469b9c35'
sha=lambda b:hashlib.sha256(b).hexdigest()
def check(ok):
    if not ok: raise ValueError('failed fixture or verification check')
def fixture(archive,template):
    with archive.open('rb') as f:
        check(hashlib.file_digest(f,'sha256').hexdigest()==PIN)
    with ZipFile(archive) as z:
        first,head,profile,meta=(codec.loads(z.read(n+'.json')) for n in ('first','head','profile','receipt'))
        blocks=[z.read(f'block-{h}.json').strip() for h in range(1,1089)]
    block=codec.loads(blocks[0])
    anchor=FIRST
    check(sha(codec.canonical(first))==FIRST and sha(codec.canonical(head))==HEAD)
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        for name,obj in [('profile',profile),('1',first)]:
            (d/(name+'.json')).write_bytes(codec.canonical(obj))
        identified(d,meta['profile'],anchor)
    check(meta['id']==TX and submission.transaction_id(block['body']['transactions'][0])==TX)
    proof=dict(certificate=block['certificate'],packet=dict(id=TX,schema=submission.SETTLEMENT_SCHEMA,blocks=[block['body']],checkpoint=first))
    data={k:codec.canonical(v) for k,v in {'/head':head,'/profile':profile,'/anchor':first,'/proof/'+TX:proof,'/availability':dict(faucet='paused',chain=profile['chain_id'])}.items()}
    for h in range(4,1089,4): data[f'/bodies/{h}/4']=b'['+b','.join(reversed(blocks[h-4:h]))+b']'
    html=(template.read_text().replace('@lang','en').replace('@gateway',A).replace('@pin',meta['profile'])
          .replace('@first',first['statement']['block_id']).replace('<title>',f'<meta name="wallet-origin" content="{SITE}"><meta name="alternate" content="{B}"><meta name="checkpoint" content="{anchor}"><title>'))
    return html.encode(),data,head

def metrics(stop,totals):
    root=psutil.Process()
    used={}
    while not stop.is_set():
        mem=0
        for proc in root.children(recursive=True):
            try:
                if 'chrom' not in proc.name().lower(): continue
                t=proc.cpu_times()
                used[proc.pid]=t.user+t.system
                mem+=proc.memory_info().rss
            except psutil.Error: continue
        totals['peak']=max(totals['peak'],mem)
        totals['cpu']=sum(used.values())
        stop.wait(.1)

def run(dir,html,data,head,app,pw,phase,chrome,backup=False):
    script=app.read_bytes()
    check(sha(script)==PROFILE if phase=='profile' else sha(script) in APPS)
    ctx=pw.chromium.launch_persistent_context(dir,executable_path=chrome)
    page=ctx.pages[0]
    page.on('pageerror',lambda e: print(str(e)[:90]))
    page.set_default_timeout(400000)
    when=datetime.datetime.fromtimestamp(head['statement']['issued_at']+10,datetime.timezone.utc)
    page.clock.install(time=when)
    responses=[]
    budgets={A:Limits(),B:Limits()}
    def route(r):
        url=urlsplit(r.request.url)
        path=url.path
        origin='https://'+url.netloc
        if origin==SITE:
            if path=='/app.js': return r.fulfill(content_type='text/javascript',body=script)
            if path=='/index.html': return r.fulfill(content_type='text/html',body=html)
            if path=='/style.css': return r.fulfill(content_type='text/css',body=b'')
        if origin not in budgets or (origin==A and backup) or path not in data: return r.abort()
        ok=budgets[origin].take('loopback')
        body=data[path] if ok else b'{}'
        responses.append((path,len(body),ok))
        if len(responses)%68==0: print(phase,len(responses),round(time.monotonic()-start,2),flush=True)
        r.fulfill(headers={'Access-Control-Allow-Origin':SITE},content_type='application/json',status=200 if ok else 429,body=body)
    page.route('**/*',route)
    page.add_init_script("""new MutationObserver(()=>{
      const p=document.getElementById('progress')
      if(!window.caught && p?.textContent.includes('#1088'))window.caught=performance.now()
      if(!window.ready && document.getElementById('receipt')?.hidden===false)window.ready=performance.now()
    }).observe(document,{childList:true,subtree:true,attributes:true})""")
    stop=threading.Event()
    stats=dict(peak=0,cpu=0)
    thread=threading.Thread(target=metrics,args=(stop,stats),daemon=True)
    thread.start()
    time.sleep(.25)
    base=stats['cpu']
    start=time.monotonic()
    try:
        page.goto(SITE+'/index.html#'+TX)
        page.wait_for_function("window.ready || document.querySelector('#state').dataset.kind==='error'")
        elapsed=time.monotonic()-start
        info=page.evaluate("""() => ({ready:window.ready,catchup:window.caught,state:document.querySelector('#state').textContent,
         prof:window.timings,tx:document.querySelector('#block').textContent.includes('"""+TX+"""'),
         height:JSON.parse(localStorage.getItem(Object.keys(localStorage).find(x=>x.startsWith('sovereign-test:head:')))||'{}').bundle?.statement?.height})""")
        time.sleep(.13)
        print(json.dumps(dict(phase=phase,app=sha(script),wall=round(elapsed,3),cpu=round(stats['cpu']-base,3),
            peakRSSMiB=round(stats['peak']/2**20,1),bytes=sum(x[1] for x in responses),pages=sum(x[0].startswith('/bodies/') for x in responses),
            limited=sum(not x[2] for x in responses),**info)),flush=True)
        check(sum(x[0].startswith('/bodies/') and x[2] for x in responses)==(0 if backup else 272))
        check(info.get('ready') and info.get('catchup') and info['tx'] and info['height']==1088)
    finally:
        stop.set()
        thread.join()
        ctx.close()
if __name__=='__main__':
    archive,template,chrome,directory,*steps=sys.argv[1:]
    check(steps and steps[0].startswith('fresh=') and all(not step.startswith('fresh=') for step in steps[1:]))
    Path(directory).mkdir(mode=0o700)
    check(sha(Path(template).read_bytes())=='e33db7f03ccccb3f5a7b5cefdd3bb4270b9b3843ecd6f8d76147d8235afb0847')
    inputs=fixture(Path(archive),Path(template))
    with sync_playwright() as pw:
        for step in steps:
            phase,app=step.split('=',1)
            run(Path(directory).resolve(),*inputs,Path(app),pw,phase,chrome,phase!='fresh')
