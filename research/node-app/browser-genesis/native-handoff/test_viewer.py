"""Check the local replay UI and the browser-side fingerprint refusal."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from threading import Thread
import sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from viewer import server
root=Path(sys.argv[1])
count=int(sys.argv[4]) if len(sys.argv)>4 else 7
app,url=server(root/'web',root/'archive.json',sys.argv[2])
with app,sync_playwright() as p:
    Thread(target=app.serve_forever,daemon=True).start()
    try:
        b=p.chromium.launch(executable_path=sys.argv[3])
        page=b.new_page(locale='fr-CA',viewport={'width':360,'height':780})
        page.set_default_timeout(480000)
        network=[]
        page.on('request',lambda r:network.append(r.url.startswith(url.split('#')[0])))
        page.goto(url+'0')
        page.click('#run')
        page.wait_for_function("mode===3",timeout=15000)
        assert page.locator('li').count()==0
        page.goto(url)
        t=time.monotonic()
        page.locator('#run').press('Enter')
        page.wait_for_function("mode===2||mode===3")
        assert page.locator('li').count()==count and 'réussie' in page.inner_text('#state')
        elapsed=round(time.monotonic()-t,3)
        page.click('#language')
        assert 'Verified locally' in page.inner_text('#state')
        assert page.evaluate('document.documentElement.scrollWidth<=360') and all(network)
        delivery=page.evaluate("""() => {const e=performance.getEntriesByType("resource").filter(x=>x.name.endsWith("/archive.json")).at(-1);return [e.decodedBodySize,e.duration]}""")
        assert delivery[0]==(root/"archive.json").stat().st_size
        print(json.dumps(dict(local_http_bytes_ms=delivery,verified_s=elapsed,wrong_digest_refused=True,local_only=True,blocks=count)))
        b.close()
    finally:
        app.shutdown()
