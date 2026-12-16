"""Another fresh, read-only browser context. Real signed TEST proofs, intercepted HTTP only."""
from local import *
from projection import envelope
from urllib.parse import urlsplit
from hashlib import sha256

async def run_check(run,webroot,chromium):
    public=run/'public'
    pin=sha256((run/'trust.json').read_bytes()).hexdigest()
    room=read(run/'routes.json')['body']['room']
    heights=[]
    count=Counter()
    async def serve(route):
        u=urlsplit(route.request.url)
        name=u.path.lstrip('/') or 'index.html'
        count[route.request.method]+=1
        if route.request.method!='GET' or u.netloc not in ('localhost:8871','localhost:8872'):
            return await route.abort()
        if name=='feed/'+room:
            data=envelope(read(public/'feed'))
            heights.append(data['entries'][0]['height'])
            return await route.fulfill(json=data,headers={'Access-Control-Allow-Origin':base})
        if name in ('routes.json','trust.json'):path=run/name
        elif re.fullmatch('ipfs/bafkrei[a-z2-7]{52}',name):
            path=public/name[5:]
        elif re.fullmatch(r'(py/)?[a-zA-Z0-9._-]+',name):path=webroot/name
        else:return await route.abort()
        if not path.is_file():return await route.abort()
        return await route.fulfill(path=path,headers={'Access-Control-Allow-Origin':base})
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=chromium,args=['--disable-gpu'])
        ctx=await b.new_context(viewport={'width':390,'height':844},service_workers='block')
        await ctx.route('**/*',serve)
        p=await ctx.new_page()
        observe(p)
        print('Chromium',b.version,'French, intercepted GET only, no external traffic')
        await p.goto(base+'/wallet.html?fr&net='+pin+'#'+room)
        await p.click('#restore')
        await p.set_input_files('#file',run/'backup.json')
        await p.fill('#pass',(run/'pass').read_text())
        t=time.monotonic()
        await p.click('#importNow')
        await p.wait_for_selector('#syncReceipt:visible')
        assert await p.text_content('#balance')=='—' and await p.is_disabled('#pay')
        async with ctx.expect_page() as opening:
            await p.click('#syncReceipt')
        receipt=await opening.value
        await receipt.wait_for_function("()=>document.getElementById('status').textContent==='Historique vérifié'",timeout=60000)
        assert await receipt.text_content('#height')=='#2'
        print('Original grant verified while the wallet was catching up',await p.text_content('#syncLabel'))
        await receipt.close()
        old=0
        while time.monotonic()-t<1800:
            h,busy,balance,disabled=await p.evaluate("()=>[scan?.height,busy,$('balance').textContent,$('pay').disabled]")
            if h and h>=old+50:
                old=h;print('Active reader',h,round(time.monotonic()-t,2))
            if not busy:
                print('Ready',h,balance,await p.text_content('#status'));break
            assert balance=='—' and disabled
            await asyncio.sleep(1)
        assert h==516 and balance=='88' and heights[0]==515 and heights[-1]==516 and count['POST']==0
        assert await p.evaluate("view.nonce===1&&scan.count===516&&scan.events.length===32&&view.activity.length===2")
        print('PASS one native worker followed the tip from 515 to 516, 88 TEST nonce 1, no POST',count['GET'],'GETs')
        await b.close()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    asyncio.run(run_check(*map(Path,sys.argv[1:])))
