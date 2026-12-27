"""Bilingual pending-payment recovery with a deliberately lost HTTP answer. All keys and histories are disposable."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import importlib.util
import json
import os
import shutil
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
    # Keep the normal TLS path and HTTP handler. Drop each response at the
    # last loopback hop only after the simulated controller has finalized.
    class LoseReplies:
        host = channel.api.host
        origin = channel.api.origin

        def handle(self,method,path,**kwargs):
            response = channel.api.handle(method,path,**kwargs)
            if method=="POST":
                code,_,data = response
                lost.append((path,code,json.loads(data)["status"]))
                return 503,{"Content-Type":"text/plain"},b"unknown"
            return response

    lost = []
    transport = SimpleNamespace(api=LoseReplies(), publisher=channel.publisher)
    server = b.serve(assets,tls,transport,None)
    base = "https://127.0.0.1:"+str(server.server_port)
    labels = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
    paid = {"en":"Verified on this device at block 7","fr":"Paiement vérifié sur cet appareil au bloc 7"}
    app = None
    posts = []
    errors = []

    def context(profile=home):
        app = b.browser(p,profile)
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
        print("Click",index,flush=True)
        button.click(timeout=20000)
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=90000,polling=150)
        return page.get_by_role("status").text_content()

    def field(page,n):
        return page.locator("input").nth(n)

    def owner(page):
        return page.locator("section section").nth(2).locator("p").nth(1).text_content()

    def request_status(page):
        return page.locator('[data-proof="request"]').text_content()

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
        print("PASS sender opened at H5")
        # A write failure between the two durable records must prevent
        # dispatch. Use a different disposable wallet on the same origin.
        interrupted = app.new_page()
        interrupted.add_init_script("""{
          const put=Storage.prototype.setItem
          Storage.prototype.setItem=function(k,v) {
            if(k.startsWith('test-grant-request-v1:')) throw new DOMException('full','QuotaExceededError')
            return put.call(this,k,v)
          }
        }""")
        visit(interrupted,"en")
        need(run(interrupted,0)==labels["en"]+"5","storage trial")
        run(interrupted,2)
        alt = interrupted.locator("code").text_content()
        field(interrupted,0).fill(alt)
        run(interrupted,3)
        key = owner(interrupted).split(" · ")[0]
        need(key.startswith("wallet-") and key!=account,"separate wallet")
        field(interrupted,0).fill(alt)
        run(interrupted,4)
        need(not posts and not lost and not server.audit and not channel.exchanges,"sent on partial storage")
        need(record(interrupted,"test-grant-v1:"+lab.chain+":"+key)=="hold" and
             record(interrupted,"test-grant-request-v1:"+lab.chain+":"+key) is None,"partial record")
        need(run(interrupted,1)==labels["en"]+"5","partial storage reload")
        field(interrupted,0).fill(alt)
        need(interrupted.locator("button").nth(4).is_disabled() and
             request_status(interrupted).startswith("No saved request ID"),"partial storage reopened")
        interrupted.close()
        print("PASS failed reference write kept the hold and produced zero POSTs")
        peer = app.new_page()
        visit(peer,"fr")
        need(run(peer,0)==labels["fr"]+"5","grant peer")
        field(peer,0).fill(secret)
        run(peer,3)
        field(peer,0).fill(secret)
        need(peer.locator("button").nth(4).is_enabled(),"grant eligible")
        field(sender,0).fill(secret)
        requestkey = "test-grant-request-v1:"+lab.chain+":"+account
        run(sender,4)
        need(lost==[("/operations/grant",200,"Finalized")] and record(sender,grantkey)=="hold","registration")
        commitment = record(sender,requestkey)
        need(server.audit==[commitment] and len(commitment)==64 and
             request_status(sender).startswith("Request saved.") and not sender.locator('[data-proof="registration"]').text_content(),
             "premature receipt or request mismatch")
        need(run(sender,1)==labels["en"]+"6" and request_status(sender).startswith("Certified registration matches")
             and commitment in request_status(sender),"H6 request replay")
        peer.wait_for_function("()=>document.querySelector('[role=status]').textContent.startsWith('Une inscription')",polling=150)
        disarmed(peer)
        need(run(peer,1)==labels["fr"]+"6" and owner(peer)==account+" · 25 TEST","registration replay")
        need(lab.history()["rows"][5]["ids"][0] in peer.locator('[data-proof="registration"]').text_content(),
             "registration proof")
        need(request_status(peer).startswith("L’inscription certifiée correspond") and
             commitment in request_status(peer),"French request replay")
        print("PASS grant HTTP 503, durable request hash equals native audit, H6 verified in both languages")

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

        run(sender,6)
        ref = field(sender,4).input_value()
        need(len(ref)==64 and lost==[("/operations/grant",200,"Finalized"),("/operations/pay",200,"Finalized")] and record(sender,prefix+"0")==ref,"lost reply")
        need(owner(control)==account+" · 25 TEST" and control.locator("button").nth(6).is_enabled()
             and field(control,0).input_value()==secret and not field(control,4).input_value(),"control mismatch")
        need(owner(other)==alternate and other.locator("button").nth(3).is_enabled(),"unrelated wallet reset")
        print("PASS control retained H6 balance, code and draft after actual H7 settlement and HTTP 503")
        suspended.evaluate("()=>dispatchEvent(new Event('focus'))")
        for tab in (english,peer,suspended):
            tab.wait_for_function("id=>document.querySelectorAll('input')[4].value===id",arg=ref,polling=150)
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
        need(record(page,requestkey)==commitment and commitment in request_status(page),"returning request")
        print("PASS full Chromium restart, grant matched and previous payment required explicit verification")

        # Simulate a peer exiting with no ID at the NEXT nonce. A prior
        # receipt is valid history but must not release an unknown hold.
        interrupted = app.new_page()
        visit(interrupted,"en")
        interrupted.evaluate("k=>localStorage.setItem(k,'hold')",prefix+"1")
        page.wait_for_function("()=>document.querySelector('[role=status]').textContent.startsWith('La signature')",polling=150)
        disarmed(page)
        run(page,7)
        need(page.locator("button").nth(5).is_disabled() and record(page,prefix+"1")=="hold",
             "earlier payment released unknown hold")
        need(record(page,prefix+"0")==ref and not errors,"browser fault")
        app.close()
        app = None
        # Only copy the dummy CA stores. No wallet, journal or browser state.
        second = home/"other-profile"
        for folder in (".pki/nssdb",".local/share/pki/nssdb"):
            shutil.copytree(home/folder,second/folder)
        app = context(second)
        fresh, = app.pages
        visit(fresh,"en")
        need(run(fresh,0)==labels["en"]+"7","fresh H7")
        need(record(fresh,requestkey) is None and record(fresh,grantkey) is None,"shared profile")
        fresh.evaluate("k=>localStorage.setItem(k,'hold')",grantkey)
        field(fresh,0).fill(secret)
        run(fresh,3)
        need(request_status(fresh).startswith("No saved request ID") and owner(fresh)==account+" · 14 TEST",
             "legacy hold misattributed")
        fresh.evaluate("([k,v])=>localStorage.setItem(k,v)",[requestkey,ref])
        run(fresh,1)
        need(request_status(fresh).startswith("Request records disagree") and
             record(fresh,requestkey)==ref and fresh.locator("button").nth(4).is_disabled(),
             "mismatched reference misattributed")
        print("PASS second profile with legacy marker and substituted ID never claimed a match")
        need(posts==['/operations/grant','/operations/pay'] and len(server.audit)==1 and len(lost)==2 and not errors,"unexpected HTTP request or script error")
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
    need(first==digest=="d21dd9516fbb2d26327462aa057b58745d18e2d59680be01ffbe1190071c62fa",
         "unexpected or non-reproducible assembly")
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
