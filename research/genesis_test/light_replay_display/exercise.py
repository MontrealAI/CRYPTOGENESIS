"""One disposable sender and four observer tabs on a separate HTTPS origin."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import os
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build_display import build
import browser_restart_lab as b
from playwright.sync_api import sync_playwright


def need(value, label):
    if not value:
        raise AssertionError(label)


def exercise(p,home,assets,original,f,lab,channel,tls):
    sender_server = b.serve(assets,tls,channel,None)
    observer_server = b.serve(assets,tls,channel,None)
    sender = "https://127.0.0.1:"+str(sender_server.server_port)
    observer = "https://127.0.0.1:"+str(observer_server.server_port)
    labels = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
    paid = {"en":"Verified on this device at block 7","fr":"Paiement vérifié sur cet appareil au bloc 7"}
    refused = {"en":"Insufficient TEST","fr":"Solde insuffisant"}
    changed = {"en":"Account activity changed.","fr":"Le compte a changé."}
    seen = {"en":"Registration already verified.","fr":"Inscription déjà vérifiée."}
    posts,errors = [],[]
    app = None

    # Even the baseline observers must remain read-only. Record and refuse
    # any unexpected dispatch before it can reach the disposable ledger.
    def route(r):
        url = r.request.url
        if not url.startswith((sender+"/",observer+"/")):
            return r.abort()
        if r.request.method=="POST":
            posts.append(url)
            if not url.startswith(sender+"/"):
                return r.abort()
        return r.continue_()

    def visit(page,base,lang):
        page.on("pageerror",lambda e:errors.append(e.name))
        response = page.goto(base+"/"+lang+".html")
        need(response.ok and response.security_details()["issuer"]=="Ephemeral TEST CA" and
             page.evaluate("isSecureContext"),"loopback TLS")
        page.locator("button").first.wait_for(timeout=15000)
        need(run(page,0)==labels[lang]+"5","H5")

    def run(page,index):
        button = page.locator("button").nth(index)
        need(button.is_enabled(),"disabled control "+str(index))
        button.click(timeout=20000)
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=90000,polling=150)
        return page.get_by_role("status").text_content()

    def field(page,n):
        return page.locator("input").nth(n)

    def owner(page):
        return page.locator("section section").nth(2).locator("p").nth(1).text_content()

    def grant(page):
        return page.locator('[data-proof="registration"]').text_content()

    def unlocked(page):
        field(page,0).fill(secret)
        run(page,3)
        need(owner(page).startswith(account+" · "),"reopened another wallet")

    def review(page):
        field(page,1).fill(lab.recipient)
        field(page,2).fill("7")
        run(page,5)
        field(page,0).fill(secret)
        need(page.locator("button").nth(6).is_enabled(),"H6 draft")

    def records(page):
        return page.evaluate("""() => Object.fromEntries(Object.entries(localStorage).filter(([k])=>
          k.startsWith('test-grant-') || k.startsWith('sovereign-test-outgoing-v1:')))""")

    try:
        app = b.browser(p,home)
        app.route("**/*",route)
        writer, = app.pages
        visit(writer,sender,"en")
        run(writer,2)
        secret = writer.locator("code").text_content()
        need(len(secret)==64,"disposable code")
        field(writer,0).fill(secret)
        run(writer,3)
        account = owner(writer).split(" · ")[0]
        need(account.startswith("wallet-"),"identity")
        observers = []
        for lang in ("en","fr"):
            for control in (True,False):
                page = app.new_page()
                if control:
                    page.route(observer+"/entrance.mjs",
                               lambda r:r.fulfill(body=original,content_type="text/javascript"))
                visit(page,observer,lang)
                unlocked(page)
                observers.append((page,lang,control,owner(page)))
        need(not posts and not errors,"unexpected action at H5")
        print("PASS two HTTPS origins, one sender and four read-only H5 views")
        field(writer,0).fill(secret)
        need(run(writer,4)==labels["en"]+"6","sender registration")
        grant_id = lab.history()["rows"][5]["ids"][0]
        for page,lang,control,initial in observers:
            field(page,0).fill(secret)
            status = run(page,4)
            need(labels[lang]+"6" in page.locator("main").text_content(),"wrong H6 label")
            field(page,0).fill(secret)
            if control:
                need(owner(page)==initial and not grant(page) and
                     page.locator("button").nth(4).is_enabled(),"stale H5 control not reproduced")
            else:
                need(status.startswith(seen[lang]) and owner(page)==account+" · 25 TEST" and
                     grant_id in grant(page) and page.locator("button").nth(4).is_disabled(),
                     "stale registration")
                need(page.locator('[data-proof="request"]').text_content().startswith(
                     "No saved request ID" if lang=="en" else "Aucun identifiant de demande"),
                     "remote registration misattributed")
            need(not records(page),"unexpected local attribution")
            # Explicit recovery binds the payment slot. The display never
            # advances a local journal or makes a new choice for the visitor.
            unlocked(page)
            need(owner(page)==account+" · 25 TEST","H6 recovery")
            review(page)
        need(posts==[sender+"/operations/grant"],"repeat grant dispatch")
        print("PASS EN/FR H5 to H6 control stayed unregistered, candidate showed proof without another grant")
        review(writer)
        run(writer,6)
        ref = field(writer,4).input_value()
        need(len(ref)==64 and run(writer,7)==paid["en"],"sender payment")
        saved = records(writer)
        need(saved.get("test-grant-v1:"+lab.chain+":"+account)=="hold" and
             saved.get("sovereign-test-outgoing-v1:"+lab.chain+":"+account+":0")==ref,
             "sender markers")
        for page,lang,control,_ in observers:
            # A pre-existing review must become unusable after remote spend.
            status = run(page,6)
            need(labels[lang]+"7" in page.locator("main").text_content() and
                 not field(page,0).input_value() and page.locator("button").nth(6).is_disabled(),
                 "draft or input survived")
            if control:
                need(owner(page)==account+" · 25 TEST","stale H6 control not reproduced")
            else:
                need(status.startswith(changed[lang]) and owner(page)==account+" · 9 TEST" and
                     not page.locator("section section").nth(3).locator("p").last.text_content(),
                     "stale payment review")
            status = run(page,5)
            if control:
                need(owner(page)==account+" · 25 TEST","control stale review")
            else:
                need(status.startswith(refused[lang]) and owner(page)==account+" · 9 TEST" and
                     page.locator("button").nth(6).is_disabled(),"insufficient balance")
            need(not records(page),"observer wrote payment journal")
            field(page,4).fill(ref)
            need(run(page,7)==paid[lang] and owner(page)==account+" · 9 TEST","receipt verification")
        need(posts==[sender+"/operations/grant",sender+"/operations/pay"] and
             not observer_server.audit and len(sender_server.audit)==1 and records(writer)==saved and
             not errors,"unexpected request, marker change or browser error")
        print("PASS EN/FR H6 to H7 control retained 25 TEST, candidate displayed 9 TEST and cleared draft")
        replay = f.port.Reader(f.port.decode_parts(channel.fetch()),lab.reader_pins())
        need(len(replay.rows)==7 and replay.rows[5]["ids"]==[grant_id] and
             replay.rows[6]["ids"]==[ref] and replay.rows[6]["accounts"][account]==[9,1] and
             all(sum(a[0] for a in row["accounts"].values())==10000 for row in replay.rows),"native replay")
        channel.close()
        print("PASS two sender POSTs, zero observer POSTs, one payment ID, 10000 TEST, native replay and STOP")
    finally:
        if app:
            app.close()
        for server in (observer_server,sender_server):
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
    prior_spec = importlib.util.spec_from_file_location("peer_render",parent_overlay/"community_public_render.py")
    prior = importlib.util.module_from_spec(prior_spec)
    prior_spec.loader.exec_module(prior)
    original = prior.revise_entrance(supplied).encode()
    overlay = home/"one"/"overlay"
    spec = importlib.util.spec_from_file_location("display_render",overlay/"community_public_render.py")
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
