"""Real elapsed H5 expiry. All keys and histories are disposable."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import json
import os
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from compose import build
import browser_restart_lab as b
from playwright.sync_api import sync_playwright


def need(value, label):
    if not value:
        raise AssertionError(label)


def short_history(f):
    lab = f.Lab()
    old = lab._checkpoints[-1]["statement"]
    while int(time.time())<=old["issued_at"]:
        time.sleep(.05)
    now = int(time.time())
    # Sign a new short-lived fixture statement. No clock changes or certificate edits.
    stmt = dict(old,issued_at=now,valid_until=now+95)
    policy = lab._profile["policy"]
    cp = f.history.assemble([f.history._sign(n,k,stmt,policy,f.c)
            for n,k in list(lab._witnesses.items())[:2]])
    f.history.authenticate(policy,lab._profile["pin"],cp,backend=f.c,at_unix=now,
                           minimum_height=5,previous=f.history.retained_anchor(old))
    lab._checkpoints[-1] = cp
    lab._receipts[-1] = lab._settlements(cp)
    lab._setpins()
    return lab,cp


def verify_gap(f,lab,cp,channel):
    old = cp["statement"]
    now = int(time.time())
    need(now>=old["valid_until"] and now<channel.window.stop,"time boundary")
    policy = lab._profile["policy"]
    try:
        f.history.authenticate(policy,lab._profile["pin"],cp,backend=f.c,at_unix=now,minimum_height=5)
    except f.history.HistoryError:
        pass
    else:
        raise AssertionError("expired checkpoint accepted")
    need(not channel.exchanges and not channel.publisher.ready,"premature activity")
    before = lab.payload()
    tip,state = lab.head.tip,lab.head.state_commitment()
    # Only the owner of this synthetic history signs a separate, later statement.
    # The old proof is checked only at issuance by renewed_receipts on publication.
    lab.renew()
    new = lab._checkpoints[-1]
    anchor,keys = f.history.authenticate(policy,lab._profile["pin"],new,backend=f.c,
          at_unix=int(time.time()),minimum_height=5,previous=f.history.retained_anchor(old))
    need(anchor==dict(f.history.retained_anchor(old),issued_at=new["statement"]["issued_at"]) and
         anchor["issued_at"]>=old["valid_until"] and (lab.head.tip,lab.head.state_commitment())==(tip,state)
         and len(new["approvals"])==2,"witness continuity")
    f.history._observes_history(keys,anchor)(lab.head,lab._work.seals[-1]["native_block"])
    channel.publish()
    after = channel.fetch()
    need(before["seals"]==after["seals"] and before["profile"]==after["profile"] and
         before["receipts"][:-1]==after["receipts"][:-1] and
         before["receipts"][-1]!=after["receipts"][-1],"history mutation")
    print("PASS expired H5 rejected at current time, fresh two-witness H5 accepted with unchanged tip and state")


def exercise(p,home,assets,baseline,f,lab,cp,channel,tls):
    origin_server = b.serve(assets,tls,channel,None)
    control_server = b.serve(baseline,tls,channel,None)
    base = "https://127.0.0.1:"+str(origin_server.server_port)
    comparison = "https://127.0.0.1:"+str(control_server.server_port)
    labels = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
    expiry = {"en":"Checkpoint expired.","fr":"Attestation expirée."}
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
    def floor(page):
        return page.evaluate("""() => JSON.parse(localStorage[Object.keys(localStorage)
            .find(k=>k.startsWith('sovereign-reader-v1:'))])""")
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

    app = None
    try:
        app = context()
        original, = app.pages
        visit(original,comparison,"en")
        need(run(original,0)==labels["en"]+"5","baseline discovery")
        pages = {}
        for lang in ("en","fr"):
            page = app.new_page()
            pages[lang] = page
            visit(page,base,lang)
            need(run(page,0)==labels[lang]+"5","discovery "+lang)
        page = pages["fr"]
        run(page,2)
        secret = page.locator("code").text_content()
        need(len(secret)==64,"test code")
        code(page,secret)
        run(page,3)
        account = owner(page).split(" · ")[0]
        need(account.startswith("wallet-"),"identity")
        code(page,secret)
        need(page.locator("button").nth(4).is_enabled(),"pre-expiry eligibility")
        stored = floor(page)
        deadline = cp["statement"]["valid_until"]
        need(stored["height"]==5 and stored["issued"]==cp["statement"]["issued_at"]
             and time.time()<deadline,"pre-expiry floor")
        print("PASS trusted TLS, baseline and EN/FR candidate at H5, local wallet eligible before expiry")
        while time.time()<deadline+.4:
            page.wait_for_timeout(200)
        need(original.get_by_role("status").text_content()==labels["en"]+"5","baseline stale status")
        for lang,page in pages.items():
            page.bring_to_front()
            page.wait_for_function("(label)=>document.querySelector('[role=status]').textContent.startsWith(label)",
                                   arg=expiry[lang],timeout=12000)
            need(all(page.locator("button").nth(i).is_disabled() for i in range(2,7)) and
                 not page.locator("input").first.input_value() and not owner(page) and
                 not grant(page) and floor(page)==stored,"stale state "+lang)
            need(run(page,1).startswith(expiry[lang]) and floor(page)==stored,"stale refresh "+lang)
        need(not channel.exchanges and not origin_server.audit and not control_server.audit,"dispatch during gap")
        print("PASS old tab retained verified label, new EN/FR tabs disarmed at real expiry, stale refresh refused")
        app.close()
        app = None
        verify_gap(f,lab,cp,channel)
        app = context()
        page, = app.pages
        visit(page,base,"en")
        need(floor(page)==stored,"saved floor lost")
        need(run(page,0)==labels["en"]+"5","fresh recovery")
        updated = floor(page)
        need(updated["link"]!=stored["link"] and updated["issued"]>stored["issued"]
             and updated["tip"]==stored["tip"],"wallet anchor")
        code(page,secret)
        run(page,3)
        need(owner(page).startswith(account+" · "),"wallet changed")
        code(page,secret)
        need(run(page,4)==labels["en"]+"6" and owner(page)==account+" · 25 TEST","registration")
        row = lab.history()["rows"][5]
        need(row["ids"][0] in grant(page) and row["settlements"][0] in grant(page),"grant receipt")
        visit(page,base,"fr")
        need(run(page,1)==labels["fr"]+"6","French watch")
        code(page,secret)
        run(page,3)
        need(owner(page)==account+" · 25 TEST" and row["ids"][0] in grant(page),"French grant")
        code(page,secret)
        need(page.locator("button").nth(4).is_disabled(),"duplicate")
        page.locator("input").nth(1).fill(lab.recipient)
        page.locator("input").nth(2).fill("7")
        run(page,5)
        code(page,secret)
        run(page,6)
        ref = page.locator("input").nth(4).input_value()
        need(len(ref)==64 and run(page,7)=="Paiement vérifié sur cet appareil au bloc 7","French payment")
        need(owner(page)==account+" · 9 TEST","French balance")
        visit(page,base,"en")
        need(run(page,0)==labels["en"]+"7","English replay")
        code(page,secret)
        run(page,3)
        need(page.locator("input").nth(4).input_value()==ref and
             run(page,7)=="Verified on this device at block 7","English receipt")
        need(owner(page)==account+" · 9 TEST" and row["ids"][0] in grant(page),"English balance")
        payload = channel.fetch()
        replay = f.port.Reader(f.port.decode_parts(payload),lab.reader_pins())
        item, = json.loads(payload["seals"][5])["native_block"]["body"]["transactions"]
        need([f.port.digest(dict(body=item["body"],proof=item["proof"]))]==origin_server.audit and
             replay.rows[6]["ids"]==[ref] and replay.rows[6]["accounts"][account]==[9,1] and
             all(sum(a[0] for a in r["accounts"].values())==10000 for r in replay.rows),"native comparison")
        channel.close()
        print("PASS same wallet after shutdown, exactly one grant and payment, EN/FR receipt IDs, native replay, STOP")
    finally:
        if app is not None:
            app.close()
        for server in (origin_server,control_server):
            server.shutdown()
            server.server_close()


def main(parent,site,home):
    os.environ["FIXTURE_RUNTIME"]=str(site/"runtime")
    assets = b.files(parent,site)
    original = assets["entrance.mjs"]
    for name in ("one","two"):
        path = home/name
        path.mkdir(mode=0o700)
        digest = build(parent,path)
        if name=="one":
            first = digest
    need(first==digest,"non-reproducible assembly")
    print("PASS two inactive builds",first)
    overlay = home/"one"/"overlay"
    spec = importlib.util.spec_from_file_location("expiry_render",overlay/"community_public_render.py")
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
        lab,cp = short_history(f)
        channel = Channel(pub,lab,lab.payload(),home)
        assets["profile.json"]=b.dump(dict(b.pins(lab.history()),room=channel.api.room))
        for lang in ("en","fr"):
            assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                                  '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
        baseline = dict(assets)
        assets["entrance.mjs"] = candidate
        exercise(p,home,assets,baseline,f,lab,cp,channel,tls)


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory() as home:
        main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(home))
