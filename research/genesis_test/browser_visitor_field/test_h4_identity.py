"""Offline fixture only. Pass the private render archive and generated checker paths."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from build_h4_identity import page
import sys

with sync_playwright() as pw, TemporaryDirectory() as temp, ZipFile(sys.argv[1]) as z:
    browser = pw.chromium.launch(executable_path=sys.argv[3], args=["--no-sandbox"])
    ctx = browser.new_context(offline=True)
    tab = ctx.new_page()
    requests = []
    tab.on("request", lambda r: requests.append(r.url.split(":")[0]))
    tab.on("pageerror", lambda e: print(str(e)[:100]))
    tab.goto(Path(sys.argv[2]).resolve().as_uri())
    wallet = z.read("modules/wallet.mjs").decode()
    pq = z.read("closed/runtime/pq.js").decode()
    chain = "1"*96 + ":" + "2"*96
    with open(Path(temp)/"fixture.html","w") as f:
        f.write("<!doctype html><script>"+pq+"</script>")
    path = Path(temp)/"fixture.html"
    tab.goto(path.as_uri())
    account = tab.evaluate("async chain=>{"+wallet[:wallet.index("export function inWorker")].replace("export ","")+
                           "return (await operate(new Uint8Array(32),chain,{kind:'identify'})).account}", chain)
    path.write_text(page(pq,wallet,chain,account))
    for file, text, result in [(path,"0"*64,"MATCH"),(path,"1"*64,"NO MATCH"),
                               (Path(sys.argv[2]),"1"*64,"NO MATCH")]:
        tab.goto(file.resolve().as_uri())
        tab.fill("#code",text,timeout=3000)
        tab.click("#check")
        tab.wait_for_function("()=>['MATCH','NO MATCH','CHECK FAILED'].includes(document.querySelector('output').textContent)",timeout=8000)
        assert tab.inner_text("#result")==result and tab.input_value("#code")==""
        print(result, "as expected")
    assert not set(requests)-{"file","blob"}
    print("No external requests")
    browser.close()
