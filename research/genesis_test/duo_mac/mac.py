"""Disposable TEST. One host. No uploaded inputs, retained keys, network peers or releases."""
import hashlib,json,os,platform,secrets,subprocess,sys,time
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright

def raw(o):
    return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def check(x):
    if not x: raise ValueError('TEST mismatch')

def run(stack):
    server=subprocess.Popen([sys.executable,'-ISB','serve.py'],stdout=subprocess.PIPE,text=True)
    stack.callback(server.wait)
    stack.callback(server.terminate)
    url=server.stdout.readline().strip()
    check(url.startswith('http://127.0.0.1:'))
    pw=stack.enter_context(sync_playwright())
    browser=pw.chromium.launch(executable_path=os.environ['CHROME'],args=['--disable-background-networking','--disable-gpu'])
    stack.callback(browser.close)
    print(platform.system(),platform.release(),platform.machine(),browser.version,sha(Path(os.environ['CHROME']).read_bytes()),flush=True)
    node=browser.new_page(service_workers='block')
    node.goto(url)
    node.evaluate("()=>{window.seats=new Map()}")
    def call(name,*args):
        return node.evaluate("""async ([k,args])=>{
          if(!seats.has(k))seats.set(k,role())
          if(args[0]==='unlock')args[1]=new Uint8Array(args[1])
          return await seats.get(k)(...args)
        }""",[name,args])
    voters=['seat-'+x for x in 'abcd']
    others=['witness-1','witness-2','witness-3','sponsor']
    roster={n:call(n,'enroll_role',n) for n in voters+others}
    print('Disposable TEST roles ready',flush=True)
    proposal=call('profile','commission',roster)
    cfg=proposal['profile']
    check(sha(raw(cfg))==proposal['digest'])
    for n in roster: check(call(n,'bind_roster',roster,sha(raw(cfg)))==cfg)
    hist=dict(seals=[],checkpoints=[],receipts=[])
    def parts():
        return dict(profile=json.dumps(cfg),**{k:list(map(json.dumps,v)) for k,v in hist.items()})
    def certify(item):
        height=len(hist['seals'])+1
        active=voters[1:] if height==4 else voters[:3]
        for n in active:call(n,'admit',item)
        frames=[]
        time.sleep(.75)
        for _ in range(500):
            results=[call(n,'poll',[v for j,v in enumerate(frames) if j!=i]) for i,n in enumerate(active)]
            frames=[x['frame'] for x in results]
            seal=next((x['seal'] for x in results if x['seal']),None)
            if seal:break
            time.sleep(.1)
        check(seal and sorted(seal['native_block']['certificate'])==active)
        one=call('witness-1','attest',seal)
        proofs=[one,call('witness-2','attest',seal,one)]
        rows=[call(n,'accept',seal,proofs) for n in roster]
        row=rows[0]
        check(all(x==row for x in rows) and row['height']==height)
        for k,v in zip(hist,[seal,row['checkpoint'],row['receipts']]):hist[k].append(v)
        print('certified',height,active,row['ids'],flush=True)
        return row
    h=certify(call('sponsor','permit'))
    pins=dict(chain=cfg['chain'],pin=cfg['pin'],**{k:h[k] for k in ('height','tip','head')})
    code=secrets.token_bytes(32)
    call('wallet','recover',parts(),pins)
    check(call('wallet','unlock',list(code),cfg['chain']))
    grant=call('wallet','grant')
    certify(call('sponsor','permit',grant))
    check(call('wallet','check_grant',parts(),pins,grant['body'])==100)
    original=call('wallet','send','recipient',7)
    txid=call('wallet','identify',original)
    row=certify(original)
    check(row['ids']==[txid])
    first=call('receipt','receipt',parts(),pins,txid)
    node.evaluate("()=>{seats.get('wallet').close();seats.delete('wallet')}")
    latest=dict(pins,height=3,tip=row['tip'],head=row['head'])
    def page(path):
        p=browser.new_page(accept_downloads=True,service_workers='block')
        p.set_default_timeout(180000)
        p.goto(url+path)
        return p
    for lang in ['index.html','fr.html']:
        p=page(lang)
        p.click('#open')
        p.wait_for_function("()=>/^(Arrêt|Stopped)/.test(document.querySelector('output').textContent)")
        p.context.close()
    p=page('fr.html')
    def load(name,field,pin,data):
        b=raw(data)
        p.set_input_files('#'+field,dict(name=name+'.json',mimeType='application/json',buffer=b))
        p.fill('#'+pin,sha(b))
    def step(button,expected):
        p.click('#'+button)
        p.wait_for_function("s=>document.querySelector('output').textContent.includes(s)||document.querySelector('output').textContent.startsWith('Arrêt')",arg=expected)
        check(expected in p.inner_text('output'))
    def download(name):
        copies=[]
        for _ in range(2):
            with p.expect_download() as event:p.click('#save-'+name)
            copies.append(event.value.path().read_bytes())
        check(copies[0]==copies[1] and sha(copies[0]) in p.inner_text('#records'))
        return json.loads(copies[0])
    load('restore','original','pin',dict(parts=parts(),pins=pins,latest=latest,txid=txid,check=first))
    p.fill('#anchor',sha(raw(pins)))
    step('open','Reçu initial')
    p.fill('#secret',code.hex())
    del code
    step('unlock','84 TEST')
    step('pay','signé')
    payment=download('payment')
    check(payment['owner']==dict(owner=first['sender'],balance=84,nonce=1))
    end=certify(payment['fresh'])
    check(end['ids']==[payment['nextid']] and txid!=payment['nextid'])
    load('final','result','endpin',dict(parts=parts(),tip=end['tip']))
    step('verify','70 TEST')
    receipt=download('verified')
    check(receipt==call('receipt','receipt',parts(),pins,payment['nextid']))
    print('PASS verified restored 84 to 70 TEST, original and fresh receipts, BCD, identical downloads',flush=True)

if __name__=='__main__':
    try:
        with ExitStack() as stack:run(stack)
    except Exception as exc:
        import traceback
        print('HOLD',type(exc).__name__,[(x.name,x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename.endswith('mac.py')])
        sys.exit(1)
