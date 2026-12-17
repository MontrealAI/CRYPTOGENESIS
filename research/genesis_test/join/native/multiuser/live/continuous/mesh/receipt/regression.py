"""Offline TEST UI regression. No network service, signing state, POST or account.
A public historical row populates the active wallet display. Delay the actual
scheduled renewal at the feed read and click the ordinary wallet controls.
"""
import asyncio
import json
import lzma
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
from prepare import BASE, corrected, digest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'beacon'))
from audit import object_graph, raw, cid, read, check


def fixture(old):
    if old:
        ledger = read(HERE.parent/'stream/evidence/payments-h13.json')
        doc = dict(pins=read(old/'pins'))
        graph = {}
        def load(k):
            data = (old/k).read_bytes()
            check(cid(data)==k, 'CID')
            graph[k] = data
            return json.loads(data)
        for row in ledger['history']:
            m=load(row['root'])
        load(m['profile'])
        for group in ('seals','checkpoints','receipts'):
            for k in m[group]:
                load(k)
        row = ledger['history'][10]
    else:
        sample = (HERE.parent/'beacon/evidence/h11.json.xz').read_bytes()
        check(digest(sample)=='b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974','fixture')
        doc=json.loads(lzma.decompress(sample))
        graph,refs=object_graph(doc)
        ledger=read(HERE.parent/'fronts/gap/evidence/ledger.json')
        check(refs[-1][0]==ledger['root'],'tip')
        row=ledger['history'][9]
    check(doc['pins']['cid']==ledger['first'] and doc['pins']['chain']==ledger['chain'],'network')
    room = ledger['room'] if not old else read(HERE.parent/'stream/evidence/configuration.json')['overlay']['fixture_room']
    return graph,doc['pins'],room,row


async def trial(browser, app, fixture_data, before, lang, button, corrupt=False, legacy=False):
    graph,pins,room,row=fixture_data
    web=app/'web'
    original=(app/'web/phone.js').read_bytes()
    script=original if before else corrected(original)
    port=8765 if legacy else (8872 if lang=='fr' else 8871)
    host=f'localhost:{port}'
    with tempfile.TemporaryDirectory() as t:
        folder=Path(t)
        (folder/'out').mkdir()
        (folder/'out/pins').write_bytes(raw(pins))
        (folder/'room').write_text(room)
        (folder/'origin').write_text('https://localhost:8765')
        subprocess.run([sys.executable,'-I',app/'anchor.py','unused',folder,folder],check=True)
        pin=(folder/'pin').read_text()
        page=await browser.new_page(service_workers='block')
        log=[]
        waiting,release=asyncio.Event(),asyncio.Event()
        async def handle(r):
            u=urlsplit(r.request.url)
            path=u.path
            log.append((r.request.method,u.netloc,path))
            if u.netloc!=host or r.request.method!='GET':
                return await r.abort()
            if path.startswith('/feed/'):
                if armed:
                    waiting.set()
                    await release.wait()
                return await r.fulfill(status=503)
            if path=='/phone.js':
                return await r.fulfill(body=script,content_type='text/javascript')
            if path in ['/trust.json','/routes.json']:
                return await r.fulfill(path=folder/path[1:])
            if path.startswith('/ipfs/') and path[6:] in graph:
                body=graph[path[6:]]
                if corrupt and path[6:]==row['receipt']:
                    body+=b' '
                return await r.fulfill(body=body)
            f=(web/path[1:]).resolve()
            if web.resolve() in f.parents and f.is_file():
                return await r.fulfill(path=f)
            await r.abort()
        armed=False
        await page.context.route('**/*',handle)
        # Capture only the app's renewal timer. Keep actual locks, fetch, native
        # worker, busy checks and error handling in the scripts under test.
        await page.add_init_script("""const realTimeout=window.setTimeout.bind(window)
        window.setTimeout=(fn,ms,...args)=>{
          if(fn.name==='renew'){window.runRenew=fn;return 0}
          return realTimeout(fn,ms,...args)
        }""")
        try:
            await page.goto(f'https://{host}/wallet.html?{lang}&net={pin}#{room}')
            await page.wait_for_function("!!window.runRenew && !busy",timeout=12000)
            receipt=json.loads(graph[row['receipt']])[0]
            selection=dict(id=row['tx'],after=row['after'],cid=row['root'],height=row['height'],fee=row['fee'],
                           sender='fixture',to='bob',amount=row['amount'],signed=3,kind='transfer',
                           settlement=digest(raw(receipt)))
            await page.evaluate("""p=>{
              view={activity:[p],height:p.height,known:true,nonce:p.after[1],balance:p.after[0],
                    address:'fixture',fee:9,accounts:['fixture','bob'],jobs:{}}
              root=p.cid;showProof(p);draw()
            }""",selection)
            armed=True
            await page.evaluate("()=>{window.done=window.runRenew()}")
            await asyncio.wait_for(waiting.wait(),6)
            assert await page.evaluate("busy && !writable()")
            assert await page.is_enabled(button)
            log.clear()
            await page.click(button,timeout=2000)
            if not before:
                assert await page.evaluate("msg==='verifying' && $('verify').disabled && $('check').disabled")
                # A later selection cannot retarget the queued proof.
                await page.evaluate("()=>{view.activity=[];$('verify').click();$('check').click()}")
            release.set()
            await asyncio.wait_for(page.evaluate("window.done"),timeout=100)
            status=await page.evaluate("msg")
            reads=[origin for _,origin,p in log if p=='/ipfs/'+row['root']]
            starts=reads.count(host)
            assert reads==([] if before else (['localhost:8871',host] if port==8872 else [host]))
            shown=await page.is_visible('#proof #link')
            assert not any(m!='GET' for m,_,_ in log)
            assert await page.text_content('#balance')=='—' and await page.is_disabled('#pay')
            print(json.dumps(dict(build='integration1' if legacy else 'fronts',original=before,
                  lang=lang,control=button,corrupt=corrupt,tx=row['tx'],height=row['height'],
                  status=status,manifest_served=starts,unavailable=len(reads)-starts,link=shown,posts=0)),flush=True)
            if before:
                assert not shown and not starts and status=='closed'
            elif corrupt:
                assert not shown and starts==1 and status=='missing'
            else:
                assert shown and starts==1 and status=='checked'
                assert row['tx'] in await page.text_content('#ref')
                assert row['root'] in await page.text_content('#ref')
                assert ('3 signatures de validation' if lang=='fr' else '3 validator signatures') in await page.text_content('#cert')
        finally:
            release.set()
            await page.context.close()


async def main(chrome, app, *legacy):
    check(__debug__ and digest((app/'FRONTS.json').read_bytes())==BASE,'input')
    for name,expected in read(app/'FRONTS.json')['files'].items():
        check(digest((app/name).read_bytes())==expected,'changed file')
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=chrome,args=['--disable-gpu','--disk-cache-size=1048576'])
        try:
            if legacy:
                old,public=legacy
                for name,expected in read(HERE.parent/'stream/evidence/BUILD.json')['files'].items():
                    check(digest((old/name).read_bytes())==expected,'changed legacy build')
                sample=fixture(public)
                for before in (True,False):
                    await trial(browser,old,sample,before,'fr','#verify',legacy=True)
            sample=fixture(None)
            for before,lang,button,corrupt in [(True,'fr','#verify',False),(False,'fr','#verify',False),
                    (False,'en','#check',False),(False,'fr','#check',True)]:
                await trial(browser,app,sample,before,lang,button,corrupt)
        finally:
            await browser.close()


if __name__=='__main__':
    asyncio.run(main(*map(Path,sys.argv[1:])))
