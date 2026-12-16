import asyncio, os, json, sys, hashlib, base64
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from contextlib import asynccontextmanager
HERE=Path(__file__).resolve().parent
def raw(data):
    return json.dumps(data,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()
def sha(data):
    return hashlib.sha256(data).hexdigest()
def cid(data):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(data).digest()).decode().lower().rstrip('=')
PILOT=['grant','1 bob 5','2 alice 4','job_commission','job_submit','replace','commerce','job_review','job_accept','job_settle','growth']
SHOW=['grant','grant','1 bob 7','2 alice 4','0 recipient 19','3 alice 2','0 bob 12','2 recipient 6',
      'job_commission','job_submit','replace','commerce','job_review','job_accept','job_settle','growth',
      '0 alice 25','1 bob 11','2 alice 3','1 recipient 8']
assert len(SHOW)==20
@asynccontextmanager
async def browser(kit):
    app=web.Application()
    app.router.add_static('/',kit)
    runner=web.AppRunner(app)
    await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    try:
        async with async_playwright() as p:
            webkit=os.environ.get('JOIN_WEBKIT')=='1'
            b=await p.webkit.launch() if webkit else await p.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-background-timer-throttling','--disable-dev-shm-usage',
                 '--js-flags=--optimize-for-size --no-wasm-tier-up --max-old-space-size=192'])
            try:
                page=await b.new_page()
                await page.goto(f"http://127.0.0.1:{runner.addresses[0][1]}/lab.html")
                # Keep each seat and its IndexedDB journal in a separate browser context.
                # Forward only the structured role API, never a private signing key.
                panels={}
                async def seat_call(i,args):
                    if i not in range(5):raise ValueError("seat")
                    if i not in panels:
                        if args[0]!='seat':raise ValueError('missing signer')
                        seat=panels[i]=await b.new_page()
                        await seat.goto(page.url)
                        await seat.evaluate('window.workerRole=role();void 0')
                    if args[0]=='close':
                        await panels[i].close()
                        return
                    return await panels[i].evaluate("args=>workerRole(...args)",args)
                await page.expose_function("seatCall",seat_call)
                await page.evaluate("""()=>{
                  let serial=0
                  role=()=>{
                    const i=serial++, send=(...args)=>seatCall(i,args)
                    send.close=()=>send('close')
                    return send
                  }
                }""")
                await page.add_script_tag(path=str(HERE/'sequence.js'))
                print('WebKit' if webkit else 'Chromium',b.version,flush=True)
                await page.evaluate('async()=>{seats=await setup();await ping()}')
                yield page
            finally: await b.close()
    finally: await runner.cleanup()
async def run(kit,out):
    out.mkdir()
    async with browser(kit) as page:
        for step in ['compute']+PILOT:
            item=await page.evaluate('prepare',step)
            result=await page.evaluate('execute',item)
            assert result['ids']==[sha(raw(item))]
            print(step,result['height'],await page.evaluate('ping()'),flush=True)
            (out/str(result['height'])).write_bytes(raw(result))
            if step=='job_settle':
                print(await page.evaluate("x=>gov('reject',x)",item),flush=True)
        (out/'trial.json').write_text(await page.evaluate('JSON.stringify({history:doc,checks,states,work})'))
if __name__=='__main__':asyncio.run(run(*map(Path,sys.argv[1:])))
