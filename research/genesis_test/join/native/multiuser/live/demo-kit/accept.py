"""Run inside an isolated TEST guest. Emit only IDs, balances and public receipt references."""
import asyncio,json,os,secrets,sys
from pathlib import Path
from playwright.async_api import async_playwright
origin='https://localhost:8765'
home=Path.home()
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
def require(ok,why):
    if not ok:raise RuntimeError(why)
async def proof(page,h,tx):
    await page.locator('#verify').click()
    await page.locator('#proof #link').wait_for(state='visible')
    cert=await page.locator('#cert').inner_text()
    require(f' {h} · 3 ' in cert and (await page.locator('#ref').text_content()).split()[0]==tx,
            'Different receipt or certificate')
    print('Verified',cert,tx,flush=True)


async def pay(page,amount,balance,height):
    await page.click('#pay')
    await page.fill('#to','bob')
    await page.fill('#amount',str(amount))
    async with page.expect_response(lambda r:'/submit/' in r.url) as event:
        await page.click('#send')
    response=await event.value
    require(response.status==200,'Payment was not acknowledged')
    tx=(await response.json())['queued']
    await page.wait_for_function("id=>document.querySelector('#pendingid').textContent.includes(id)",arg=tx)
    print('Pending',tx,flush=True)
    await page.wait_for_function("n=>document.querySelector('#balance').textContent===n && !document.querySelector('#verify').disabled",arg=str(balance))
    await proof(page,height,tx)
    return tx


async def main(chrome,step):
    os.umask(0o077)
    async with async_playwright() as driver:
        b=await driver.chromium.launch(executable_path=chrome,args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            p=await b.new_page(viewport={'width':390 if step=='after' else 1250,'height':844})
            p.set_default_timeout(200000)
            if step in ('sample','shared'):
                await p.goto(('http://127.0.0.1:8092' if step=='sample' else origin)+'/?fr')
                if step=='sample':
                    await p.wait_for_function("!document.querySelector('#join').hasAttribute('href') && document.querySelector('#status').textContent==='Finalité suspendue'")
                await p.click('#sample')
                await p.locator('#proof h2').wait_for()
                require('13' in await p.locator('#proof h2').text_content(),'Archive')
                require('8e416471e305be87f1d5862c2321c4e008e186abcf26876c1ee5d792ba802455' in await p.locator('#proof').text_content(),'Sample transaction')
                print('SAMPLE-VERIFIED' if step=='sample' else 'SHARED-VERIFIED',await p.locator('#proof h2').text_content())
                return
            require(step in ('before','after'),'Step')
            observed={}
            def mark(r):
                route=r.url.split('?')[0].split('/')[3]
                if route in ('current','session','feed','ipfs'):
                    observed[route]=r.status
            p.on('response',mark)
            try:
                await p.goto(origin+'/?en')
                await p.wait_for_function("document.querySelector('#join').hasAttribute('href')")
            except Exception:
                print('JOIN-UNAVAILABLE',boot,observed,flush=True)
                if not p.is_closed():
                    print('JOIN-CHECK',await p.evaluate("""()=>({
                      stage:document.documentElement.dataset.joinCheck || 'page',
                      height:document.querySelector('#height')?.textContent,
                      signal:typeof lease!=='undefined'&&lease?health(lease,Date.now(),deadline):'none'
                    })"""),flush=True)
                raise
            href=await p.locator('#join').get_attribute('href')
            room=href.split('#')[1]
            async def feed():
                f=await p.evaluate("room=>fetch('/feed/'+room,{cache:'no-store'}).then(r=>r.json())",room)
                require(f['online']==3 and not f['closed'],'Unavailable')
                return f['entries']
            entries=await feed()
            print('BOOT',boot,'ROOM',room,'HEIGHT',len(entries))
            if step=='before':
                require(len(entries)==1 and not (home/'first').exists(),'Not fresh')
                await p.goto(origin+href)
                await p.click('#create')
                await p.click('#get')
                await p.wait_for_function("document.querySelector('#balance').textContent==='100' && !document.querySelector('#pay').disabled")
                tx=await pay(p,7,84,3)
                await p.click('#recovery summary')
                password=secrets.token_hex(32)
                await p.fill('#savePass',password)
                async with p.expect_download() as event:await p.click('#backup')
                backup=await event.value
                payload=(await backup.path()).read_bytes()
                await backup.delete()
                require(set(json.loads(payload))=={'version','salt','iv','box'},'Backup format')
                rows=await feed()
                require(len(rows)==3 and rows[-1]['ids']==[tx],'First receipt')
                (home/'wallet.json').write_bytes(payload)
                (home/'test-password').write_text(password)
                (home/'first').write_text(json.dumps(dict(entries=rows,room=room,boot=boot,account=await p.locator('#account').text_content())))
                print('PAY-ONE',rows[-1]['cid'],tx,'balance=84')
            else:
                first=json.loads((home/'first').read_bytes())
                require(first['boot']!=boot,'No guest reboot')
                require(room==first['room'] and first['entries']==entries and len(entries)==3,'Wrong history')
                await p.goto(origin+href.replace('?en','?fr'))
                await p.click('#restore')
                await p.locator('#file').set_input_files(home/'wallet.json')
                await p.fill('#pass',(home/'test-password').read_text())
                await p.click('#importNow')
                await p.wait_for_function("document.querySelector('#balance').textContent==='84' && !document.querySelector('#verify').disabled")
                require(first['account']==await p.locator('#account').text_content(),'Different wallet')
                old=entries[-1]['ids'][0]
                await proof(p,3,old)
                print('RESTORED-RECEIPT',entries[-1]['cid'],old,flush=True)
                tx=await pay(p,5,70,4)
                rows=await feed()
                require(rows[:-1]==entries and rows[-1]['ids']==[tx] and tx!=old,'Unexpected extension')
                (home/'test-password').unlink()
                (home/'wallet.json').unlink()
                print('PAY-TWO',rows[-1]['cid'],tx,'balance=70')
                print('CHAIN',rows[-1]['chain'])
        finally:
            await b.close()
            group=Path('/proc/self/cgroup').read_text().strip().removeprefix('0::/')
            peak=Path('/sys/fs/cgroup')/group/'memory.peak'
            if group and peak.is_file():print('CLIENT-PEAK-BYTES',step,int(peak.read_text()))

if __name__=='__main__':asyncio.run(main(*sys.argv[1:]))
