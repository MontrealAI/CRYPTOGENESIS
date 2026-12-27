"""Bilingual pending-payment recovery with a deliberately lost HTTP answer. All keys and histories are disposable."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import json
import os
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build_peer import build
import browser_restart_lab as b
from playwright.sync_api import sync_playwright


def need(value, label):
    if not value:
        raise AssertionError(label)


def exercise(p,home,assets,original,f,lab,channel,tls):
    server = b.serve(assets,tls,channel,None)
    base = "https://127.0.0.1:"+str(server.server_port)
    labels = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
    paid = {"en":"Verified on this device at block 7","fr":"Paiement vérifié sur cet appareil au bloc 7"}
    app = None
    lost = []
    posts = []
    errors = []

    def context():
        app = b.browser(p,home)
        def route(r):
            if not r.request.url.startswith(base+"/"):
                return r.abort()
            if r.request.method=="POST":
                posts.append(r.request.url[len(base):])
            return r.continue_()
        app.route("**/*",route)
        return app

    def visit(page,lang):
        page.on("pageerror",lambda e:errors.append(e.name))
        r = page.goto(base+"/"+lang+".html")
        need(r.ok and r.security_details()["issuer"]=="Ephemeral TEST CA" and
             page.evaluate("isSecureContext"),"loopback TLS")
        page.locator("button").first.wait_for(timeout=15000)

    def run(page,index):
        button = page.locator("button").nth(index)
        need(button.is_enabled(),"disabled control "+str(index))
        button.click()
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=180000)
        return page.get_by_role("status").text_content()

    def field(page,n):
        return page.locator("input").nth(n)

    def owner(page):
        return page.locator("section section").nth(2).locator("p").nth(1).text_content()

    def prepare(page):
        field(page,1).fill(lab.recipient)
        field(page,2).fill("2")
        run(page,5)
        field(page,0).fill(secret)
        need(page.locator("button").nth(6).is_enabled(),"draft")

    def disarmed(page):
        need(not owner(page) and not field(page,0).input_value() and
             all(page.locator("button").nth(i).is_disabled() for i in range(2,7)) and
             not page.locator("section section").nth(3).locator("p").last.text_content(),
             "wallet retained a balance, code, draft or action")

    def record(page,key):
        return page.evaluate("key=>localStorage.getItem(key)",key)

    def interrupt(r):
        # Forward only this isolated request, exactly once. Suppress the
        # result after the local measured publisher has accepted it.
        response = r.fetch(max_redirects=0,max_retries=0,timeout=90000)
        lost.append((response.status,response.json()["status"]))
        r.fulfill(status=503,content_type="text/plain",body="unknown")

    try:
        app = context()
        sender, = app.pages
        visit(sender,"en")
        need(run(sender,0)==labels["en"]+"5","initial replay")
        run(sender,2)
        secret = sender.locator("code").text_content()
        need(len(secret)==64,"disposable code")
        field(sender,0).fill(secret)
        run(sender,3)
        account = owner(sender).split(" · ")[0]
        need(account.startswith("wallet-"),"identity")
        grantkey = "test-grant-v1:"+lab.chain+":"+account
        prefix = "sovereign-test-outgoing-v1:"+lab.chain+":"+account+":"
        peer = app.new_page()
        visit(peer,"fr")
        need(run(peer,0)==labels["fr"]+"5","grant peer")
        field(peer,0).fill(secret)
        run(peer,3)
        field(peer,0).fill(secret)
        need(peer.locator("button").nth(4).is_enabled(),"grant eligible")
        field(sender,0).fill(secret)
        need(run(sender,4)==labels["en"]+"6" and record(sender,grantkey)=="hold","registration")
        peer.wait_for_function("()=>document.querySelector('[role=status]').textContent.startsWith('Une inscription')")
        disarmed(peer)
        need(run(peer,1)==labels["fr"]+"6" and owner(peer)==account+" · 25 TEST","registration replay")
        need(lab.history()["rows"][5]["ids"][0] in peer.locator('[data-proof="registration"]').text_content(),
             "registration proof")
        print("PASS peer registration discarded code and actions, read-only refresh recovered native H6")

        control,english,suspended,other = [app.new_page() for _ in range(4)]
        # Compare the parent renderer on the same origin and same journal.
        control.route(base+"/entrance.mjs",lambda r:r.fulfill(body=original,content_type="text/javascript"))
        suspended.add_init_script("addEventListener('storage',e=>e.stopImmediatePropagation(),true)")
        for tab in (control,english,suspended,other):
            visit(tab,"en")
            need(run(tab,0)==labels["en"]+"6","H6 discovery")
            if tab==other:
                run(tab,2)
                field(tab,0).fill(tab.locator("code").text_content())
            else:
                field(tab,0).fill(secret)
            run(tab,3)
            if tab!=other:
                need(owner(tab)==account+" · 25 TEST","shared wallet")
                prepare(tab)
        alternate = owner(other)
        need(alternate.startswith("wallet-") and not alternate.startswith(account),"distinct wallet")
        prepare(peer)
        prepare(sender)
        # A notification alone carries no authority. The actual slot is empty.
        english.evaluate("""key=>dispatchEvent(new StorageEvent('storage',
            {key,newValue:'f'.repeat(64),storageArea:localStorage}))""",prefix+"0")
        need(field(english,0).input_value()==secret and record(sender,prefix+"0") is None,"spurious event")
        print("PASS six TLS tabs, two wallets, parent control, missed notifications and untrusted event")

        sender.route(base+"/operations/pay",interrupt)
        run(sender,6)
        ref = field(sender,4).input_value()
        need(len(ref)==64 and lost==[(200,"Finalized")] and record(sender,prefix+"0")==ref,"lost reply")
        need(owner(control)==account+" · 25 TEST" and control.locator("button").nth(6).is_enabled()
             and field(control,0).input_value()==secret and not field(control,4).input_value(),"control mismatch")
        need(owner(other)==alternate and other.locator("button").nth(3).is_enabled(),"unrelated wallet reset")
        print("PASS control retained H6 balance, code and draft after actual H7 settlement and HTTP 503")
        suspended.evaluate("()=>dispatchEvent(new Event('focus'))")
        for tab in (english,peer,suspended):
            tab.wait_for_function("id=>document.querySelectorAll('input')[4].value===id",arg=ref)
            disarmed(tab)
            need(field(tab,4).evaluate("f=>f.readOnly"),"editable pending ID")
        need(record(peer,grantkey)=="hold" and record(peer,prefix+"1") is None,"reservation changed")
        print("PASS EN/FR and missed-event tabs cleared stale controls and recovered the same read-only ID")

        # A valid earlier payment for a different account cannot release this slot.
        earlier = lab.history()["rows"][4]["ids"][0]
        field(peer,4).evaluate("(e,id)=>e.value=id",earlier)
        need(run(peer,7)!=paid["fr"] and peer.locator("button").nth(5).is_disabled(),"unrelated proof")
        field(peer,4).evaluate("(e,id)=>e.value=id",ref)
        for tab,lang in ((peer,"fr"),(english,"en"),(sender,"en")):
            need(run(tab,7)==paid[lang] and owner(tab)==account+" · 14 TEST" and
                 tab.locator("button").nth(5).is_enabled() and tab.locator("button").nth(6).is_disabled(),
                 "payment proof "+lang)
        print("PASS unrelated ID refused, exact H7 payment verified in both languages, no draft restored")
        app.close()
        app = context()
        page, = app.pages
        visit(page,"fr")
        need(run(page,0)==labels["fr"]+"7","returning replay")
        field(page,0).fill(secret)
        run(page,3)
        need(field(page,4).input_value()==ref and page.locator("button").nth(5).is_disabled(),"returning ID")
        need(run(page,7)==paid["fr"] and record(page,grantkey)=="hold" and
             record(page,prefix+"0")==ref and record(page,prefix+"1") is None,"returning proof")
        print("PASS full Chromium restart, previous payment still required explicit verification")

        # Simulate a peer exiting with no ID at the NEXT nonce. A prior
        # receipt is valid history but must not release an unknown hold.
        interrupted = app.new_page()
        visit(interrupted,"en")
        interrupted.evaluate("k=>localStorage.setItem(k,'hold')",prefix+"1")
        page.wait_for_function("()=>document.querySelector('[role=status]').textContent.startsWith('La signature')")
        disarmed(page)
        run(page,7)
        need(page.locator("button").nth(5).is_disabled() and record(page,prefix+"1")=="hold",
             "earlier payment released unknown hold")
        need(record(page,prefix+"0")==ref and not errors,"browser fault")
        need(posts==["/operations/grant"] and len(server.audit)==1 and len(lost)==1,"unexpected HTTP request")
        payload = channel.fetch()
        replay = f.port.Reader(f.port.decode_parts(payload),lab.reader_pins())
        need(len(replay.rows)==7 and replay.rows[6]["ids"]==[ref] and
             replay.rows[6]["accounts"][account]==[14,1] and replay.rows[5]["accounts"][account]==[25,0] and
             all(sum(a[0] for a in row["accounts"].values())==10000 for row in replay.rows),"native replay")
        channel.close()
        print("PASS unresolved next hold retained, one grant, one payment, 10000 TEST, native replay and STOP")
    finally:
        if app:
            app.close()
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
    prior_spec = importlib.util.spec_from_file_location("lock_render",parent_overlay/"community_public_render.py")
    prior = importlib.util.module_from_spec(prior_spec)
    prior_spec.loader.exec_module(prior)
    original = prior.revise_entrance(supplied).encode()
    overlay = home/"one"/"overlay"
    spec = importlib.util.spec_from_file_location("peer_render",overlay/"community_public_render.py")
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
        lab = f.Lab()
        channel = Channel(pub,lab,lab.payload(),home)
        assets["profile.json"]=b.dump(dict(b.pins(lab.history()),room=channel.api.room))
        lab.renew()
        channel.publish()
        for lang in ("en","fr"):
            assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                                  '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
        assets["entrance.mjs"] = candidate
        exercise(p,home,assets,original,f,lab,channel,tls)


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory() as home:
        main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(home))
