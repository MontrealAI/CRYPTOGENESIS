"""Exercise the unmodified Passage wallet on a single visitor origin."""
import asyncio
import secrets
from edge import require, ORIGINS


async def new(browser, lang, pin):
    page = await browser.new_page(viewport={'width':390 if lang=='fr' else 1080,'height':860})
    page.set_default_timeout(150000)
    page.on('pageerror', lambda e: print('page error',str(e)[:100]))
    page.on('response', lambda r: print('HTTP',r.url.split('/')[3][:14],r.status)
            if r.status >= 400 and r.status != 429 else None)
    return page, ORIGINS[0]+'/?'+lang+'&net='+pin


async def balance(p, amount):
    await p.wait_for_function("""n=>document.querySelector('#balance').textContent===String(n)
         &&!document.querySelector('#pay').disabled&&!document.querySelector('#verify').disabled""",
         arg=amount,timeout=240000)


async def verify(p):
    await p.click('#verify')
    await p.wait_for_selector('#proof #link:visible')
    ref = await p.text_content('#ref')
    require('3 ' in await p.text_content('#cert'), 'Certificate')
    return ref


async def quote(p,n):
    await p.click('#pay')
    await p.fill('#to','bob')
    await p.fill('#amount',str(n))
    require(' 9 TEST' in await p.text_content('#cost'), 'Wrong fee')


async def first(browser, room, pin, run):
    events = []
    def observe(i, r):
        if r.method=='POST':
            events.append((i,r.url.split('/')[3]))
    wallets = []
    for i, lang in enumerate(('en','fr')):
        p,url = await new(browser,lang,pin)
        p.on('request',lambda r,i=i:observe(i,r))
        await p.goto(url)
        await p.click('#join[href]')
        await p.click('#create')
        await p.wait_for_selector('#get:enabled')
        wallets.append(p)
        print('READY',lang)
    keeper = wallets[0]
    address = await keeper.text_content('#account')
    require(address!=await wallets[1].text_content('#account'), 'Independent wallet creation')
    for button, amounts in [('get',[100,100]), ('send',[84,86])]:
        if button=='send':
            await asyncio.gather(quote(wallets[0],7),quote(wallets[1],5))
        events.clear()
        await asyncio.gather(*(p.click('#'+button) for p in wallets))
        await asyncio.gather(*(balance(p,n) for p,n in zip(wallets,amounts)))
        posts = [i for i,op in events if op=='submit']
        require(sorted(posts)==[0,1] and {i for i,op in events[:events.index((posts[0],'submit'))]
                if op=='turn'}=={0,1}, 'Overlapping requests')
        print('CERTIFIED',button,amounts)
    ref = await verify(keeper)
    await verify(wallets[1])
    password = secrets.token_urlsafe(32)
    await keeper.locator('#recovery summary').click()
    await keeper.fill('#savePass',password)
    async with keeper.expect_download() as download:
        await keeper.click('#backup')
    backup = await download.value
    encrypted = (await backup.path()).read_bytes()
    await backup.delete()
    for p in wallets:
        await p.context.close()
    return address, password, encrypted, ref


async def returned(browser, room, pin, run, state, *, offline):
    address,password,encrypted,ref = state
    tx, settlement, cid = ref.split(' · ')
    p,url = await new(browser,'fr',pin)
    if offline:
        await p.goto(url+'#receipt/'+room+'/'+cid+'/'+tx)
        await p.wait_for_function("()=>document.querySelector('#status').textContent==='Historique vérifié'")
        require(tx in await p.text_content('#proof') and not await p.get_attribute('#join','href'), 'Old receipt')
        require(await p.evaluate("async path=>(await fetch(path,{method:'POST'})).status",'/turn/'+room)==503,
                'Offline intake')
        print('OFFLINE verified original receipt, turns closed')
    else:
        await p.goto(url)
        await p.click('#join[href]')
        await p.click('#restore')
        await p.set_input_files('#file',dict(name='backup.json',mimeType='application/json',buffer=encrypted))
        await p.fill('#pass',password)
        await p.click('#importNow')
        await balance(p,84)
        require(address==await p.text_content('#account') and ref==await verify(p), 'Restored wallet or receipt')
        print('RESTORED same wallet, receipt and 84 TEST')
        await quote(p,5)
        await p.click('#send')
        await balance(p,70)
        require(tx not in await verify(p), 'No fresh payment')
        (run/'spool/PAUSE').touch(exist_ok=False)
        await p.click('#refresh')
        await p.wait_for_function("()=>document.querySelector('#balance').textContent==='—' && document.querySelector('#pay').disabled")
        require(await p.evaluate("async path=>(await fetch(path,{method:'POST'})).status",'/turn/'+room)==503,
                'Operator pause')
        print('PAUSE after 6. Balance hidden, further admission refused')
    await p.context.close()
