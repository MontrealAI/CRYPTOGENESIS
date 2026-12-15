"""Start the surviving Helia store alone after rehearse.py exits. Requires the retained provider directory."""
import os,sys,json,subprocess,time,base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify import load,verify,expect,encoded

d=Path(sys.argv[1]).resolve()
m=load(d/"h12.json")
r=json.loads((d/"report.json").read_bytes())
profile=dict(g=load(d/"genesis.json"),anchor=r["final"],gateways=["http://127.0.0.1:18793"],
             relays=["ws://127.0.0.1:18793/mesh"])
server=subprocess.Popen(["node","provider.mjs","serve",str(d/"B"),"18793"],stdout=subprocess.PIPE,text=True)
try:
    expect(json.loads(server.stdout.readline())["ready"])
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--disable-gpu"])
        p=browser.new_page(viewport=dict(width=390,height=844),locale="fr-CA",is_mobile=True,has_touch=True)
        start=time.perf_counter()
        p.goto(profile["gateways"][0]+"/#"+base64.b64encode(encoded(profile)).decode())
        p.click("#go")
        p.wait_for_selector("#proof:visible",timeout=6000)
        elapsed=round((time.perf_counter()-start)*1000,2)
        expect(p.evaluate("state")==r["state"])
        result=p.evaluate("""async m=>{
           const base=cfg.gateways[0]
           const app=await fetchRaw(base,m.app)
           const genesis=await fetchRaw(base,m.genesis)
           ok(dec.decode(genesis)===canon(cfg.g))
           return {app:app.length,genesis:genesis.length,history:metrics.read-app.length-genesis.length,
             signer:!!seat,joined:metrics.joinMs}
        }""",m)
        expect(not result["signer"])
        p.wait_for_timeout(2700)
        expect(p.evaluate("!freshAt && !active && state.h===12"))
        print(json.dumps(dict(**result,navigationMs=elapsed,receipt=r["firstReceipt"],
                 state="read-only, no quorum, no new blocks"),indent=2))
        browser.close()
finally:
    server.terminate();server.wait(timeout=6)
    print(server.stdout.read())
