"""Check the assembled wallet on the new certified tip. All wallet POSTs are refused."""
from local import *

async def verify(run,fronts,client,chromium):
    async with start(run,fronts,client,chromium,True) as (f,b):
        feed=read(f.public/'feed')
        grant=feed['entries'][1]
        final=feed['entries'][-1]
        assert final['height']==516
        ctx=await b.new_context(viewport={'width':1120,'height':800},service_workers='block')
        posts=[]
        pause=asyncio.Event()
        waiting=asyncio.Event()
        release=asyncio.Event()
        async def protect(route):
            r=route.request
            if r.method!='GET':
                posts.append(r.method)
                return await route.abort()
            if '/feed/' in r.url and pause.is_set():
                waiting.set()
                await release.wait()
                return await route.fulfill(status=503)
            await route.continue_()
        await ctx.route('**/*',protect)
        p=await ctx.new_page()
        observe(p)
        await p.goto(f.url('fr'))
        await p.click('#restore')
        await p.set_input_files('#file',run/'backup.json')
        await p.fill('#pass',(run/'pass').read_text())
        t=time.monotonic()
        await p.click('#importNow')
        await p.wait_for_selector('#syncReceipt:visible')
        assert await p.is_disabled('#pay') and await p.text_content('#balance')=='—'
        async with ctx.expect_page() as opened:
            await p.click('#syncReceipt')
        rec=await opened.value
        await rec.wait_for_function("()=>document.querySelector('#status').textContent==='Historique vérifié'",timeout=65000)
        assert await rec.text_content('#height')=='#2' and grant['ids'][0] in await rec.text_content('#proof')
        print('Receipt verified in a second tab during sync',await p.text_content('#syncLabel'))
        await rec.close()
        old=0
        async with asyncio.timeout(1500):
            while True:
                h,busy,balance,disabled=await p.evaluate("()=>[scan?.height,busy,$('balance').textContent,$('pay').disabled]")
                if h and h-old>=50:
                    old=h
                    print('Verifying',h,round(time.monotonic()-t,3))
                if not busy:break
                assert balance=='—' and disabled
                await asyncio.sleep(.7)
        assert h==516 and balance=='88' and not disabled and await p.evaluate("view.nonce===1&&view.activity.length===2")
        assert await p.evaluate("view.activity.at(-1).id")==final['ids'][0]
        print('Verified current height 516 balance 88 nonce 1',final['ids'][0],round(time.monotonic()-t,3))
        # Select the public grant. Wait for an ordinary timed refresh, delay only its
        # network read and verify the click survives the failure without any writes.
        await p.locator('#events .row').last.click()
        assert grant['ids'][0] in await p.text_content('#ref')
        pause.set()
        await asyncio.wait_for(waiting.wait(),35)
        assert await p.text_content('#balance')=='—' and await p.is_disabled('#pay')
        await p.click('#check',timeout=3500)
        assert await p.evaluate("waitingProof?.id")==grant['ids'][0]
        release.set()
        await p.wait_for_selector('#link:visible')
        assert grant['ids'][0] in await p.text_content('#ref')
        print('Single tap retained across unavailable feed',await p.text_content('#cert'))
        assert not posts and not f.log and await p.is_disabled('#pay') and await p.text_content('#balance')=='—'
        print('PASS French wallet verified old receipt, current balance hidden, no POST')
        await ctx.close()

if __name__=='__main__':
    os.umask(0o077)
    if not __debug__:raise RuntimeError('Assertions required')
    asyncio.run(verify(*map(Path,sys.argv[1:])))
