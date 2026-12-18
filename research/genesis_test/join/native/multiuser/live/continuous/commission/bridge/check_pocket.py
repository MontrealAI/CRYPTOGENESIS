import asyncio, base64, gzip, hashlib, os, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pilot import witness


async def negative(browser, file):
    # Rebuild the outer integrity digest after changing the transaction
    # expected by the verifier. Native settlement must still refuse it.
    source = file.read_text()
    marker = '<script id="payload" type="application/octet-stream">'
    prefix, tail = source.split(marker)
    payload, suffix = tail.split('</script>', 1)
    raw = gzip.decompress(base64.b64decode(payload))
    tx = witness.SPEC['tx'].encode()
    assert tx in raw
    proof = raw.replace(tx,b'0'*64,1)
    field = b'"tx": "' + tx + b'"'
    assert raw.count(field)==1
    expected = raw.replace(field,field.replace(tx,b'0'*64))
    original = hashlib.sha256(raw).hexdigest()
    assert suffix.count(original)==1
    with tempfile.TemporaryDirectory() as tmp:
        for label, changed in [('digest',proof),('proof',proof),('transaction',expected)]:
            modified = hashlib.sha256(changed).hexdigest()
            corrupted = base64.b64encode(gzip.compress(changed, compresslevel=1)).decode()
            end = suffix if label=='digest' else suffix.replace(original,modified)
            target = Path(tmp)/(label+'.html')
            target.write_text(prefix+marker+corrupted+'</script>'+end)
            page = await browser.new_page(offline=True)
            await page.goto(target.as_uri())
            await page.locator('#verify').click()
            await page.wait_for_function("['failed','verified'].includes(document.body.dataset.state)",timeout=310000)
            assert await page.get_attribute('body','data-state')=='failed'
            assert not await page.text_content('code')
            print(label,'refused',flush=True)
            await page.close()

async def run(file,chrome):
    with chrome.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121'
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=str(chrome),args=['--disable-background-networking','--no-proxy-server'])
        async def one(lang):
            page=await browser.new_page(offline=True,locale=lang,viewport=dict(width=390,height=844),is_mobile=True,has_touch=True)
            requests=[]
            page.on('request',lambda r:requests.append(r.url.split(':')[0]))
            page.on('console',lambda m:print(m.text[-950:],flush=True) if m.type=='error' else None)
            page.on('pageerror',lambda e:print(str(e)[:180],flush=True))
            await page.goto(file.resolve().as_uri())
            await page.locator('#verify').click()
            await page.wait_for_function("['failed','verified'].includes(document.body.dataset.state)",timeout=310000)
            print(lang,await page.inner_text('#status'),requests,flush=True)
            assert await page.get_attribute('body','data-state')=='verified'
            assert set(requests)<= {'file','blob','data'}
            await page.locator('summary').click()
            assert await page.text_content('code')==witness.SPEC['tx']
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        try:
            await asyncio.gather(one('en-CA'),one('fr-CA'))
            await negative(browser,file)
        finally:
            await browser.close()

if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    asyncio.run(run(*map(Path,sys.argv[1:])))
