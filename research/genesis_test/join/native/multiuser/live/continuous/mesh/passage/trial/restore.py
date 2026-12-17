"""NEW browser storage, encrypted import, interrupted replay, payment. Private loopback only."""
from local import *

async def wallet(run,fronts,client,chromium):
    async with start(run,fronts,client,chromium,True) as (f,b):
        context=await b.new_context(viewport={'width':1080,'height':900})
        initial=read(f.public/'feed')['entries']
        assert len(initial)==515
        async def page(lang):
            p=await context.new_page()
            observe(p)
            await p.goto(f.url(lang))
            return p
        p=await page('fr')
        await p.wait_for_selector('#create:enabled')
        assert await p.evaluate("async()=>!await store('vault')&&!await store('anchor')&&!await store('pending')")
        print('EMPTY no prior wallet, prefix or pending payment, new browser store')
        await p.click('#restore')
        await p.set_input_files('#file',run/'backup.json')
        await p.fill('#pass',(run/'pass').read_text())
        start_time=time.monotonic()
        await p.click('#importNow')
        await p.wait_for_function("()=>syncPhase?.phase==='checking'||(!busy&&document.getElementById('status').textContent!=='')",timeout=120000)
        print('begin',await p.text_content('#syncLabel'),await p.text_content('#status'))
        await p.wait_for_function('()=>scan?.height>=12||!busy')
        print('progress',await p.text_content('#syncLabel'),await p.text_content('#status'))
        before=await p.evaluate('scan?.height')
        assert before and 12<=before<500
        assert await p.text_content('#balance')=='—' and await p.is_disabled('#pay')
        await p.click('#lang')
        assert 'Verifying' in await p.text_content('#syncLabel')
        await p.close()
        saved=f.reads.copy()
        print('INTERRUPTED',before,'height, objects',len(saved),'bytes',f.transfer)
        p=await page('en')
        began=time.monotonic()
        try:
            h=0
            while time.monotonic()-began<1500:
                snap=await p.evaluate("""()=>[scan?.height,scan?.hits,scan?.bytes,busy,
                   $('balance').textContent,$('pay').disabled,$('status').textContent]""")
                if snap[0] and snap[0]>=h+16:
                    h=snap[0]
                    print('checking',h,'seconds',round(time.monotonic()-began,2),snap[1:3])
                if not snap[3]:break
                assert snap[4]=='—' and snap[5],snap
                await asyncio.sleep(1)
            print('resumed',snap)
            await p.wait_for_selector('#pay:enabled',timeout=20000)
            assert await p.text_content('#balance')=='100'
            assert await p.evaluate('view.nonce===0&&view.height===515&&view.known')
            prior=await p.evaluate('view.activity.find(e=>e.height===2)')
            assert prior['id']==initial[1]['ids'][0] and prior['cid']==initial[1]['chunk']
            usage=await p.evaluate("""async()=>({bytes:scan.bytes,hit:scan.hits,peak_batch:scan.maxBatch,
                count:scan.count,recent:scan.events.length,store:(await navigator.storage.estimate()).usage})""")
            print('RESTORED at 515, 100 TEST nonce 0, seconds',round(time.monotonic()-start_time,3),usage)
            duplicates=sum(f.reads[k]-v for k,v in saved.items() if k!=initial[0]['cid'])
            print('Repeated HTTP objects excluding the directory anchor',duplicates)
            await p.locator('#events .row').first.click()
            await p.click('#check')
            await p.wait_for_selector('#link:visible')
            assert prior['id'] in await p.text_content('#ref')
            print('VERIFIED old grant',prior['id'],prior['cid'],await p.text_content('#cert'))
            await p.click('#pay')
            await p.fill('#to','bob')
            await p.fill('#amount','3')
            async with p.expect_response(lambda r:'/submit/' in r.url) as event:
                await p.click('#send')
            tx=(await (await event.value).json())['queued']
            print('ACK',tx)
            await p.wait_for_function("()=>view?.height===516&&!busy")
            print('after',await p.text_content('#status'),await p.text_content('#origin'),await p.text_content('#balance'))
            assert await p.text_content('#balance')=='88'
            assert await p.evaluate('view.nonce===1&&!pending&&view.activity.length===2')
            last=await p.evaluate('view.activity.at(-1)')
            assert last['id']==tx and last['signed']==3 and last['height']==516
            assert tx in await p.text_content('#ref') and len(f.log)==1
            print('VERIFIED final',last['id'],last['settlement'],last['cid'],await p.text_content('#cert'))
            f.readonly=True
            await p.click('#refresh')
            await p.wait_for_function("()=>!busy&&document.getElementById('balance').textContent==='—'")
            assert await p.is_disabled('#pay')
            print('PAUSED',await p.text_content('#expiry'),'current balance hidden, spend disabled')
            print('done',round(time.monotonic()-start_time,3),'s',f.transfer,'public object payload bytes')
        finally:
            print('last state',await p.text_content('#status'),await p.text_content('#syncLabel'))
            await context.close()

if __name__=='__main__':
    os.umask(0o077)
    if not __debug__:raise RuntimeError('Require assertions')
    asyncio.run(wallet(*map(Path,sys.argv[1:])))
