"""Cross-tab contention with actual browser locks. All keys and histories are disposable."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import json
import os
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build_lock import build
import browser_restart_lab as b
from playwright.sync_api import sync_playwright


def need(value, label):
    if not value:
        raise AssertionError(label)


def fixture(f):
    class ShortGrant(f.Lab):
        def _checkpoint(self):
            original = super()._checkpoint()
            if self.head.height!=6:
                return original
            stmt = original["statement"]
            stmt = dict(stmt,valid_until=stmt["issued_at"]+115)
            policy = self._profile["policy"]
            cp = f.history.assemble([f.history._sign(n,k,stmt,policy,f.c)
                for n,k in list(self._witnesses.items())[:2]])
            f.history.authenticate(policy,self._profile["pin"],cp,backend=f.c,
                                   at_unix=int(time.time()),minimum_height=6)
            return cp
    return ShortGrant()


def exercise(p,home,assets,baseline,f,lab,channel,tls):
    origin_server = b.serve(assets,tls,channel,None)
    control_server = b.serve(baseline,tls,channel,None)
    base = "https://127.0.0.1:"+str(origin_server.server_port)
    comparison = "https://127.0.0.1:"+str(control_server.server_port)
    labels = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
    def visit(page,origin,lang):
        r = page.goto(origin+"/"+lang+".html")
        need(r.ok and r.security_details()["issuer"]=="Ephemeral TEST CA" and
             page.evaluate("isSecureContext"), "TLS")
        page.locator("button").first.wait_for(timeout=15000)
    def run(page,index):
        button = page.locator("button").nth(index)
        need(button.is_enabled(), "disabled button "+str(index))
        button.click()
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=200000)
        return page.get_by_role("status").text_content()
    def owner(page):
        return page.locator("section section").nth(2).locator("p").nth(1).text_content()
    def grant(page):
        return page.locator('[data-proof="registration"]').text_content()
    def code(page,secret):
        page.locator("input").first.fill(secret)
    def context():
        app = b.browser(p,home)
        app.route("**/*",lambda r:r.continue_() if r.request.url.startswith((base+"/",comparison+"/")) else r.abort())
        return app

    def hold(peer,key):
        peer.evaluate("""key=>new Promise(ready=>{
          navigator.locks.request(key, lock=>new Promise(done=>{
            window.releaseTestLock=done
            ready(lock.name===key)
          }))
        })""",key)
        peer.wait_for_function("async k=>(await navigator.locks.query()).held.some(x=>x.name===k)",arg=key)
    def release(peer,key):
        peer.evaluate("()=>window.releaseTestLock()")
        peer.wait_for_function("async k=>!(await navigator.locks.query()).held.some(x=>x.name===k)",arg=key)
    def saved(page,key):
        return page.evaluate("k=>localStorage.getItem(k)",key)
    def review(page):
        page.locator("input").nth(1).fill(lab.recipient)
        page.locator("input").nth(2).fill("7")
        run(page,5)
        code(page,secret)
        need(page.locator("button").nth(6).is_enabled(),"review")
    def refused(page,button,label):
        need(run(page,button).startswith(label),"missing contention warning")
        need(not page.locator("input").first.input_value(),"code retained")

    app = context()
    try:
        page, = app.pages
        visit(page,base,"en")
        need(run(page,0)==labels["en"]+"5","H5")
        run(page,2)
        secret = page.locator("code").text_content()
        need(len(secret)==64,"test code")
        code(page,secret)
        run(page,3)
        account = owner(page).split(" · ")[0]
        need(account.startswith("wallet-"),"identity")
        gkey = "test-grant-v1:"+lab.chain+":"+account
        pkey = "sovereign-test-outgoing-v1:"+lab.chain+":"+account+":0"
        peer = app.new_page()
        visit(peer,base,"fr")
        hold(peer,gkey)
        code(page,secret)
        refused(page,4,"Another tab")
        need(saved(page,gkey) is None and not channel.exchanges and not origin_server.audit,"early grant")
        release(peer,gkey)
        print("PASS EN grant contention, no hold, no dispatch, input cleared")
        code(page,secret)
        need(run(page,4)==labels["en"]+"6" and saved(page,gkey)=="hold","registration")
        row = lab.history()["rows"][5]
        need(row["ids"][0] in grant(page) and row["settlements"][0] in grant(page),"registration proof")
        deadline = lab._checkpoints[-1]["statement"]["valid_until"]
        need(time.time()<channel.window.stop<deadline,"fixture deadline")

        baseline_tab,blocker = app.new_page(),app.new_page()
        visit(blocker,comparison,"fr")
        visit(baseline_tab,comparison,"en")
        need(run(baseline_tab,0)==labels["en"]+"6","control H6")
        code(baseline_tab,secret)
        run(baseline_tab,3)
        need(owner(baseline_tab)==account+" · 25 TEST","control owner")
        hold(blocker,pkey)
        review(baseline_tab)
        baseline_tab.locator("button").nth(6).click()
        blocker.wait_for_function("async k=>(await navigator.locks.query()).pending.some(x=>x.name===k)",
                                  arg=pkey,timeout=25000)
        need(saved(blocker,pkey) is None,"control already reserved")
        print("PASS control queued at H6 behind genuine peer lock")
        hold(page,pkey)
        need(run(peer,0)==labels["fr"]+"6","French H6")
        code(peer,secret)
        run(peer,3)
        need(owner(peer)==account+" · 25 TEST","French balance")
        review(peer)
        refused(peer,6,"Un autre onglet")
        need(saved(peer,pkey) is None and saved(peer,gkey)=="hold" and
             [k for k,_ in channel.exchanges]==["grant"],"reserved or sent on contention")
        release(page,pkey)
        need(peer.locator("button").nth(6).is_disabled(),"draft reused")
        print("PASS FR payment contention, no payment hold, grant hold retained, explicit new review required")
        review(peer)
        run(peer,6)
        ref = peer.locator("input").nth(4).input_value()
        need(len(ref)==64 and saved(peer,pkey)==ref and
             run(peer,7)=="Paiement vérifié sur cet appareil au bloc 7","French receipt")
        need(run(page,1)==labels["en"]+"7","English H7")
        page.locator("input").nth(4).fill(ref)
        need(run(page,7)=="Verified on this device at block 7","English receipt")
        need(owner(page)==owner(peer)==account+" · 9 TEST","balance")
        payload = channel.fetch()
        replay = f.port.Reader(f.port.decode_parts(payload),lab.reader_pins())
        need(replay.rows[6]["ids"]==[ref] and replay.rows[6]["accounts"][account]==[9,1] and
             all(sum(a[0] for a in r["accounts"].values())==10000 for r in replay.rows),"native replay")
        need(time.time()<channel.window.stop,"late trial")
        channel.close()
        print("PASS fresh review, one grant and payment, EN/FR receipt, native replay, supply, STOP")

        while time.time()<deadline+.4:
            blocker.wait_for_timeout(200)
        release(blocker,pkey)
        baseline_tab.wait_for_function("() => !document.querySelector('button').disabled",timeout=15000)
        need(saved(blocker,pkey)=="hold" and not control_server.audit,"control hold not reproduced")
        need(saved(peer,pkey)==ref and saved(page,gkey)=="hold" and len(channel.exchanges)==2,"marker change")
        print("PASS control reproduced false hold after expiry, candidate markers unchanged")
    finally:
        app.close()
        for server in (origin_server,control_server):
            server.shutdown()
            server.server_close()


def main(parent,site,home):
    os.environ["FIXTURE_RUNTIME"]=str(site/"runtime")
    assets = b.files(parent,site)

    for name in ("one","two"):
        path = home/name
        path.mkdir(mode=0o700)
        digest = build(parent,path)
        if name=="one":
            first = digest
    need(first==digest,"non-reproducible assembly")
    print("PASS two inactive builds",first)
    parent_overlay = home/"one"/"parent"/"overlay"
    supplied = (parent_overlay/"public"/"entrance.mjs").read_text()
    prior_spec = importlib.util.spec_from_file_location("expiry_render",parent_overlay/"community_public_render.py")
    prior = importlib.util.module_from_spec(prior_spec)
    prior_spec.loader.exec_module(prior)
    original = prior.revise_entrance(supplied).encode()
    assets["entrance.mjs"] = original
    overlay = home/"one"/"overlay"
    spec = importlib.util.spec_from_file_location("preflight_render",overlay/"community_public_render.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    candidate = render.revise_entrance((overlay/"public"/"entrance.mjs").read_text()).encode()
    need(candidate!=original and render.revise_reader((site/"verify.js").read_text()).encode()==assets["verify.js"],
         "reader bytes changed")
    import lab_ledger as f
    from feed_lab import Channel
    import community_publication as pub
    tls = b.tls(home)
    with sync_playwright() as p:
        lab = fixture(f)
        channel = Channel(pub,lab,lab.payload(),home)
        channel.window.stop = int(time.time())+108
        assets["profile.json"]=b.dump(dict(b.pins(lab.history()),room=channel.api.room))
        lab.renew()
        channel.publish()
        for lang in ("en","fr"):
            assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                                  '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
        baseline = dict(assets)
        assets["entrance.mjs"] = candidate
        exercise(p,home,assets,baseline,f,lab,channel,tls)


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory() as home:
        main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(home))
