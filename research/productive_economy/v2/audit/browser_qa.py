"""Exercise Edition II offline and through a loopback server. Requires Playwright and Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from contextlib import contextmanager
import argparse,hashlib,json,itertools,base64,io,re,zipfile
if __package__:
    from .browser_inputs import recorded_trial,ARCHIVE_SHA as SHA
else:
    from browser_inputs import recorded_trial,ARCHIVE_SHA as SHA
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def log(*v):print(*v,flush=True)
def get(page,selector):
    with page.expect_download(timeout=90000) as d:page.locator(selector).evaluate('(e)=>e.click()')
    download=d.value
    b=download.path().read_bytes();n=download.suggested_filename
    download.delete()
    return n,b
def click(page,selector):page.locator(selector).evaluate('(e)=>e.click()')
def trim(s):return re.sub(r'\s+','',s).replace('−','-')
def money(value,lang,usd=False):
    amount=f'{value:,}' if usd else f'{value/100:,.2f}'
    if lang=='fr':return amount.replace(',','').replace('.',',')+('$US' if usd else '$CA')
    return ('US$' if usd else 'C$')+amount
def inspect(page,lang,shots,filename):
    require(page.evaluate('document.documentElement.lang').startswith(lang),'initial language')
    page.keyboard.press('Tab')
    require(page.evaluate('document.activeElement.id')=='skip','skip link focus')
    page.keyboard.press('Enter')
    require(page.evaluate('document.activeElement.id')=='main','main focus')
    widths=[]
    for active in [lang,'fr' if lang=='en' else 'en']:
        click(page,'#'+active)
        page.evaluate('()=>document.fonts.ready')
        page.evaluate('()=>Promise.all(Array.from(document.images).map(n=>n.decode()))')
        require(page.evaluate('document.images.length')==4,'art count')
        require(page.evaluate('document.documentElement.lang').startswith(active),'switch')
        for width in (320,390,1360,1920):
            page.set_viewport_size(dict(width=width,height=840 if width<1000 else 1000))
            stats=page.evaluate('''()=>[document.documentElement.scrollWidth,innerWidth,
                [...document.querySelectorAll('main *,header *,footer *')].filter(n=>n.getClientRects().length&&
                n.getBoundingClientRect().right>innerWidth+1).map(n=>n.id||n.tagName).slice(0,4)]''')
            require(stats[0]<=width+1 and stats[1]==width and not stats[2],f'{filename} {active} {width} {stats}')
            widths.append([active,width])
            if shots and filename=='Economy-II.html':
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=str(shots/f'{active}-{width}.jpg'),type='jpeg',quality=85)
    click(page,'#'+lang)
    for section in ['journey','repair','payments','markets','library']:
        click(page,'#links a[href="#'+section+'"]')
        require(page.locator('#'+section).count()==1,'missing nav target')
    return widths
def scenarios(page,export,lang):
    facts=page.evaluate("""()=>{
       const pick=(id,value)=>{const el=document.getElementById(id);el.value=String(value);el.dispatchEvent(new Event('change',{bubbles:true}))};
       let out=[],scale=[];
       for(const a of [100,90,75,50,25,0])for(const c of [0,100,250,500]){
        pick('reach',a);pick('fee',c);out.push([a,c,...Array.from(document.querySelectorAll('#sensitivity .delta'),e=>e.textContent)])
       }
       for(let j=0;j<5;j++){pick('pace',j);scale.push(document.querySelector('#forecast .delta').textContent)}
       return [out,scale]
    }""")
    table={(r['available_percent'],r['extra_acquisition_cents']):r for r in export['stress']}
    require(len(table)==len(facts[0])==24 and len(facts[1])==len(export['scale'])==5,'scenario coverage')
    for a,c,net,cash in facts[0]:
        r=table[a,c]
        require(trim(net)==money(r['profit'],lang) and trim(cash)==money(r['collected']-r['expense'],lang),
                ('locale or economic net',a,c,net,cash))
    for k,value in enumerate(facts[1]):
        require(trim(value)==money(export['scale'][k]['years'][-1]['profit'],lang,True),('scale',k,value))
    return dict(stress=24,pace=5)
def receipts(page,export,root):
    with recorded_trial(root) as trial:
        return compare_receipts(page,export,root,trial)
def compare_receipts(page,export,root,trial):
    result=[]
    for origin,heights in [('56',[10,29,56]),('42',[5,16,29])]:
        click(page,f'#origins [data-key="{origin}"]')
        require(page.locator('#journal details').count()==int(origin),'timeline rows')
        rows=export['proof'][origin]['rows']
        for j,h in enumerate(heights):
            row=rows[j]
            require(row['height']==h,'settlement height')
            click(page,f'#batches [data-key="{j}"]')
            require(page.input_value('#expected')==row['id'],'receipt selector')
            click(page,'#verify')
            page.wait_for_selector('#outcome.good',state='visible')
            require('H'+str(h)+' ' in page.inner_text('#outcome'),'original height')
            page.fill('#expected','0'*64);click(page,'#verify')
            page.wait_for_selector('#outcome.bad',state='visible')
            click(page,'#reset')
            click(page,'#receipt details:has(#record) summary')
            name,r=get(page,'#record')
            require(name==f'TEST-{origin}-H{h}.json' and digest(r)==row['id'] and r==base64.b64decode(row['raw']),'receipt bytes')
            ledger=trial if origin=='56' else root/('../product/run' if (root/'../product/run').exists() else '../v1/run')
            path=ledger/'seals'/f'{h:08d}.json'
            require(path.is_file(),f'original seal missing for TEST-{origin} H{h}')
            item,=json.loads(path.read_bytes())['native_block']['body']['transactions']
            require(r==json.dumps(item,sort_keys=True,separators=(',',':')).encode('ascii'),'original seal')
            for ok,payload in [(True,r),(False,r+b' ')]:
                page.set_input_files('#uploaded',dict(name=name,mimeType='application/json',buffer=payload))
                page.wait_for_selector('#outcome.'+('good' if ok else 'bad'),state='visible')
            click(page,'#reset')
            result.append(dict(origin=origin,height=h,id=row['id'],seal_compared=path.is_file()))
            log('receipt',origin,h)
    return result
def repair(page,export):
    tests=page.evaluate("""async()=>{
       const e=id=>document.getElementById(id);
       const select=(i,j)=>{for(const [k,v] of [['lost1',i],['lost2',j]]){e(k).value=String(v);e(k).dispatchEvent(new Event('change'))}e('run').click()};
       const answers=[];
       select(0,0);if(!e('restored').textContent||e('restored').querySelector('button'))throw Error('duplicate accepted');
       for(let i=0;i<8;i++)for(let j=i+1;j<8;j++){
        select(i,j);
        const start=Date.now();
        while(e('run').disabled){if(Date.now()-start>30000)throw Error('timeout');await new Promise(resolve=>setTimeout(resolve,8))}
        const hashes=[...e('restored').querySelectorAll('code')].map(x=>x.textContent);
        if(hashes.length!==2)throw Error(e('restored').textContent);
        answers.push([i,j,...hashes])
       }
       return answers
    }""")
    names=export['repair'][0]['list']
    require(len(tests)==28 and len(names)==8,'pair coverage')
    for i,j,a,b in tests:
        require([a,b]==[names[k]['sha256'] for k in [i,j]],('lost pair',i,j))
    for index in (0,1):
        n,b=get(page,f'#restored button:nth-of-type({index+1})')
        require(n==names[index+6]['name']+'.txt' and digest(b)==names[index+6]['sha256'],'repaired download')
    return dict(pairs=28,duplicate_refused=True,verified_downloads=2)
def evidence(page,web,pdfs):
    name,b=get(page,'#zip')
    require(name=='Native-TEST-56.zip' and digest(b)==SHA,'archive identity')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        require(z.testzip() is None,'archive CRC')
        n=len(z.namelist())
    parts=['Proof-56.part0','Proof-56.part1']
    require(b==b''.join((web/f).read_bytes() for f in parts),'part order')
    rows={}
    for f in parts+(['Economy-II-EN.pdf','Economy-II-FR.pdf','SHA256SUMS'] if pdfs else []):
        name,data=get(page,f'#library a[href="{f}"]')
        require(name==f and data==(web/f).read_bytes(),'download '+f)
        rows[f]=digest(data)
    if pdfs:
        for line in (web/'SHA256SUMS').read_text().splitlines():
            h,path=line.split('  ')
            require((web/path).resolve().parent==web and digest((web/path).read_bytes())==h,'published bytes')
    return dict(zip_sha256=SHA,zip_entries=n,downloads=rows)
@contextmanager
def serve(folder):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*a,**kw):super().__init__(*a,directory=str(folder),**kw)
        def log_message(self,*a):pass
        def do_GET(self):
            if self.path=='/favicon.ico':
                self.send_response(204);self.end_headers();return
            if self.path[1:] not in ('index.html','fr.html','hero.jpg','new.jpg','cover.jpg','proof.jpg','Proof-56.part0','Proof-56.part1','Economy-II-EN.pdf','Economy-II-FR.pdf','SHA256SUMS'):
                self.send_error(404);return
            return super().do_GET()
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:yield 'http://127.0.0.1:'+str(server.server_port)+'/'
        finally:server.shutdown();thread.join()
def run(args):
    web=args.web.resolve()
    result=dict(browser='Chromium',mode='No external network. Local file and loopback HTTP only.',routes={},pdf='PASS' if args.pdf else 'NOT RUN')
    if args.shots:args.shots.mkdir(exist_ok=True,parents=True)
    with serve(web) as base,sync_playwright() as p:
        b=p.chromium.launch(headless=True,executable_path=args.chromium,timeout=90000)
        result['browser_version']=b.version
        for filename,lang in [('Economy-II.html','en'),('fr.html','fr'),('index.html','en')]:
            offline=filename=='Economy-II.html'
            ctx=b.new_context(offline=offline,accept_downloads=True,reduced_motion='reduce')
            page=ctx.new_page()
            page.set_default_timeout(45000)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:errors.append('external request') if r.url.startswith('http') and (offline or not r.url.startswith(base)) else None)
            start=digest((web/filename).read_bytes())
            page.goto((web/filename).as_uri() if offline else base+filename)
            page.wait_for_selector('#expected',state='attached')
            row=dict(sha256=start,viewports=inspect(page,lang,args.shots,filename))
            log(filename,'keyboard, language, navigation and widths pass')
            name,raw=get(page,'#export');data=json.loads(raw)
            require(name=='Economy-II.json' and data['hosted']==(not offline),'data download')
            row.update(scenarios(page,data,lang))
            log(filename,'24+5 pass')
            if offline:
                row['receipts']=receipts(page,data,args.root)
                row['repair']=repair(page,data)
                require(not page.locator('#zip').count(),'offline ZIP')
            else:
                row['evidence']=evidence(page,web,args.pdf)
            require(not errors,errors)
            require(start==digest((web/filename).read_bytes()),'page changed during run')
            result['routes'][filename]=row
            ctx.close()
            log(filename,'PASS')
        b.close()
    result['status']='PASS'
    return result
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('web',type=Path,help='directory containing Economy-II.html and the two staged page routes')
    cli.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    cli.add_argument('--chromium',help='optional absolute Chromium executable path')
    cli.add_argument('--shots',type=Path)
    cli.add_argument('--pdf',action='store_true',help='also download both PDFs and the web manifest')
    cli.add_argument('--result',type=Path,required=True)
    args=cli.parse_args()
    args.result.write_text(json.dumps(run(args),ensure_ascii=False,sort_keys=True,indent=2)+'\n')
