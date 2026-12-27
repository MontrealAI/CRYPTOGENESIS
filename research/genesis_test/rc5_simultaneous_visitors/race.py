"""Disposable RC5 trial. No external service, operator input or persistent profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from time import monotonic
import importlib.util
import json
import os
import sys

from playwright.sync_api import sync_playwright

BACKUP = sys.argv[-1:] == ["--backup"]
SOURCE, INPUT, SITE = [Path(x).resolve(strict=True) for x in (sys.argv[1:-1] if BACKUP else sys.argv[1:])]
sys.path.insert(0,str(SOURCE/"light_replay_display"))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from receipt_recovery import build
import browser_restart_lab as b

PIN = "577594b871e18d67d7ac1231576a5564079c04d255d1afe93a118d4a1ba0164e"
if BACKUP:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"rc7_browser"))
    import check_backup
    from build import build as build_wallet
    PIN = check_backup.PIN

FOUND = {"en":"Verified through block ","fr":"Historique vérifié jusqu’au bloc "}
PAID = {"en":"Verified on this device at block 7","fr":"Paiement vérifié sur cet appareil au bloc 7"}
CANDIDATES = (1,3,5,7)


def need(ok,reason):
    if not ok:
        raise AssertionError(reason)


class LateReply:
    """Only delay the HTTP return after the original handler has finalized."""
    def __init__(self,api):
        self.api,self.host,self.origin = api,api.host,api.origin
        self.started = {}
        self.release = {k:Event() for k in ("grant","pay")}
        self.outcomes = []
        self.timeouts = []

    def handle(self,method,path,**kwargs):
        result = self.api.handle(method,path,**kwargs)
        if method!="POST":
            return result
        kind = path.rsplit("/",1)[1]
        code,_,data = result
        outcome = json.loads(data) if code==200 else {}
        self.outcomes.append((kind,code,outcome.get("status")))
        if code!=200 or outcome.get("status")!="Finalized":
            return result
        self.started[kind] = (outcome["id"],monotonic())
        if not self.release[kind].wait(timeout=65):
            self.timeouts.append(kind)
        return 503,{"Content-Type":"text/plain"},b"unknown"


def trial(p,home,assets,ledger,lab,channel):
    context = None
    tls = b.tls(home)
    late = LateReply(channel.api)
    servers = [b.serve(assets,tls,SimpleNamespace(api=late,publisher=channel.publisher),None)]
    servers.extend(b.serve(assets,tls,channel,None) for _ in range(5 if BACKUP else 4))
    origins = ["https://127.0.0.1:"+str(s.server_port) for s in servers]
    errors,posts,responses,senders,readers = [],[],[],[],[]
    post_paths = ["/operations/grant","/operations/pay"]
    audit = {"overlap":[],"reply_wait_s":[],"reader_checks":0,"peer_checks":0}

    def route(r):
        url = r.request.url
        if not url.startswith(tuple(s+"/" for s in origins)):
            return r.abort()
        if r.request.method=="POST":
            page = r.request.frame.page
            index = senders.index(page) if page in senders else -1
            kind = url.rsplit("/",1)[-1]
            n = len(posts)
            posts.append((index,kind))
            # Refuse any excess request and still fail the run if one appears.
            if n>=2 or index<0 or url!=origins[0]+post_paths[n]:
                return r.abort()
        return r.continue_()

    def visit(page,n,lang,height=5,variant=""):
        page.on("pageerror",lambda e:errors.append(e.name))
        response = page.goto(origins[n]+"/"+variant+lang+".html")
        need(response.ok and response.security_details()["issuer"]=="Ephemeral TEST CA" and
             page.evaluate("isSecureContext"),"trusted loopback TLS")
        page.locator("button").first.wait_for(timeout=15000)
        status = finished(page) if BACKUP and not variant else act(page,0)
        need(status==FOUND[lang]+str(height),"discover height")

    def field(page,i):
        return page.locator("input").nth(i)

    def press(page,i):
        button = page.locator("button").nth(i)
        need(button.is_enabled(),"unexpected disabled control "+str(i))
        button.click(timeout=15000)

    def finished(page):
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=120000,polling=150)
        return page.get_by_role("status").text_content()

    def act(page,i):
        press(page,i)
        return finished(page)

    def owner(page):
        return page.locator("section section").nth(2).locator("p").nth(1).text_content()

    def held(page,key):
        return page.evaluate("k=>localStorage.getItem(k)",key)

    def open_wallet(page):
        field(page,0).fill(secret)
        act(page,3)
        need(owner(page).startswith(account+" · "),"opened wrong disposable wallet")

    def race(button,kind):
        before = len(posts)
        for tab in senders:
            need(tab.locator("button").nth(button).is_enabled(),"peer ineligible before race")
        for tab in senders:
            press(tab,button)
        overlap = sum(tab.locator("button").first.is_disabled() for tab in senders)
        audit["overlap"].append(overlap)
        need(overlap==len(senders) and len(posts)==before,"actions did not overlap before POST")
        print("PASS",kind,overlap,"overlapping browser actions before first POST")
        deadline = monotonic()+120
        while kind not in late.started and monotonic()<deadline:
            senders[0].wait_for_timeout(100)
            need(len(posts)<=before+1,"extra dispatch before finality")
        need(kind in late.started and len(posts)==before+1 and posts[-1][1]==kind,"finality missing")
        ref,stamp = late.started[kind]
        need(lab.head.height==6+before and len(ref)==64,"wrong committed height or reference")
        winner = senders[posts[-1][0]]
        need(winner.locator("button").first.is_disabled(),"request completed before held response")
        # These two origins cannot receive the writer's storage events.
        # Replay while its request is still outstanding, without polling status.
        for page,lang in readers:
            if kind=="grant":
                need(act(page,1)==FOUND[lang]+"6" and owner(page)==account+" · 25 TEST",
                     "remote H6")
                need(ref in page.locator('[data-proof="registration"]').text_content(),
                     "wrong remote grant")
                need(page.locator('[data-proof="request"]').text_content().startswith(
                     "No saved request ID" if lang=="en" else "Aucun identifiant de demande"),
                     "remote grant attributed locally")
            else:
                field(page,4).fill(ref)
                need(act(page,7)==PAID[lang],"independent payment proof")
                expected = 16-CANDIDATES[posts[-1][0]]
                need(owner(page)==account+" · "+str(expected)+" TEST","wrong remote balance")
            need(all(held(page,k) is None for k in (grantkey,requestkey,prefix+"0")),
                 "observer store changed")
            audit["reader_checks"]+=1
        need(not late.timeouts and len(responses)==before and
             winner.locator("button").first.is_disabled(),"sender reply overtook independent replay")
        audit["reply_wait_s"].append(round(monotonic()-stamp,3))
        late.release[kind].set()
        for page in senders:
            finished(page)
            need(not field(page,0).input_value(),"code retained")
        need(responses==[503]*(before+1) and len(posts)==before+1 and not errors,
             "response, duplicate dispatch or browser error")
        print("PASS",kind,"settled once, EN/FR observers verified before HTTP 503",audit)
        return ref
    try:
        context = b.browser(p,home)
        context.route("**/*",route)
        context.on("response",lambda r:responses.append(r.status) if r.request.method=="POST" else None)
        first, = context.pages
        senders.append(first)
        visit(first,0,"en")
        act(first,2)
        secret = first.locator("code").text_content()
        need(len(secret)==64,"empty fixture code")
        field(first,0).fill(secret)
        act(first,3)
        account = owner(first).split(" · ")[0]
        need(account.startswith("wallet-"),"missing wallet")
        if BACKUP:
            archive = check_backup.snapshot(first,secret,finished)
        grantkey = "test-grant-v1:"+lab.chain+":"+account
        requestkey = "test-grant-request-v1:"+lab.chain+":"+account
        prefix = "sovereign-test-outgoing-v1:"+lab.chain+":"+account+":"
        for lang in ("fr","en","fr"):
            tab = context.new_page()
            senders.append(tab)
            visit(tab,0,lang)
            open_wallet(tab)
        for n,lang in enumerate(("en","fr"),1):
            page = context.new_page()
            visit(page,n,lang)
            open_wallet(page)
            readers.append((page,lang))
        other = context.new_page()
        visit(other,0,"fr")
        act(other,2)
        field(other,0).fill(other.locator("code").text_content())
        act(other,3)
        initial = owner(other)
        need(initial.startswith("wallet-") and not initial.startswith(account),"unrelated wallet")
        need(not posts and not errors and not channel.exchanges,"unexpected preflight traffic")
        print("PASS seven real tabs, two disposable wallets, three separate HTTPS stores")
        for tab in senders:
            field(tab,0).fill(secret)
        grant = race(4,"grant")
        commitment = held(first,requestkey)
        need(held(first,grantkey)=="hold" and commitment and len(commitment)==64 and
             servers[0].audit==[commitment],"grant hold or commitment")
        for i,page in enumerate(senders):
            lang = "fr" if i%2 else "en"
            need(act(page,1)==FOUND[lang]+"6" and owner(page)==account+" · 25 TEST","grant refresh")
            need(grant in page.locator('[data-proof="registration"]').text_content() and
                 commitment in page.locator('[data-proof="request"]').text_content(),"wrong grant proof")
            field(page,0).fill(secret)
            need(page.locator("button").nth(4).is_disabled(),"grant rearmed")
            field(page,1).fill(lab.recipient)
            field(page,2).fill(str(CANDIDATES[i]))
            act(page,5)
            field(page,0).fill(secret)
            need(page.locator("button").nth(6).is_enabled(),"payment draft")
        need(owner(other)==initial and held(first,prefix+"0") is None,"cross-wallet grant or early hold")
        print("PASS four conflicting reviewed amounts at the same nonce",CANDIDATES)
        ref = race(6,"pay")
        amount = CANDIDATES[posts[-1][0]]
        balance = 16-amount
        need(held(first,prefix+"0")==ref and held(first,prefix+"1") is None,
             "wrong local payment marker")
        for i,page in enumerate(senders):
            lang = "fr" if i%2 else "en"
            page.wait_for_function("id=>document.querySelectorAll('input')[4].value===id",
                                   arg=ref,timeout=15000,polling=150)
            need(field(page,4).evaluate("f=>f.readOnly") and
                 page.locator("button").nth(6).is_disabled(),"editable ID or reusable draft")
            need(act(page,7)==PAID[lang] and owner(page)==account+" · "+str(balance)+" TEST",
                 "local receipt or final balance")
            audit["peer_checks"]+=1
        need(not field(other,4).input_value() and owner(other)==initial and
             act(other,1)==FOUND["fr"]+"7" and owner(other)==initial,"unrelated wallet affected")
        need(not errors and len(posts)==2 and responses==[503,503] and
             late.outcomes==[("grant",200,"Finalized"),("pay",200,"Finalized")] and
             not late.timeouts and all(not s.audit for s in servers[1:]),"unexpected extra action")
        need(held(first,prefix+"0")==ref and held(first,prefix+"1") is None and
             held(first,grantkey)=="hold" and held(first,requestkey)==commitment,"journal changed")
        # Two more origins have never received a reference, code or journal.
        # Reopen each wallet on the exact parent and the candidate at H7.
        for n,(page,lang) in enumerate(readers,3):
            visit(page,n,lang,7,"parent-")
            open_wallet(page)
            need(not field(page,4).input_value(),"parent supplied an unexpected ID")
            visit(page,n,lang,7)
            open_wallet(page)
            need(field(page,4).input_value()==ref and
                 not page.locator("section section").nth(4).locator("p").text_content(),
                 "recovered lookup missing or presented as a receipt")
            need(act(page,7)==PAID[lang] and owner(page)==account+" · "+str(balance)+" TEST",
                 "fresh return proof")
            need(all(held(page,k) is None for k in (grantkey,requestkey,prefix+"0",prefix+"1")),
                 "wallet recovery changed the journal")
            # Model interrupted signing separately at the previous and current
            # nonce. No lookup may supersede a reservation on either one.
            key=prefix+str(n-3)
            page.evaluate("k=>localStorage.setItem(k,'hold')",key)
            visit(page,n,lang,7)
            field(page,0).fill(secret)
            held_note=act(page,3)
            need(held_note.startswith("Signing is incomplete." if lang=="en" else "La signature est incomplète.") and
                 not field(page,4).input_value() and held(page,key)=="hold" and
                 all(page.locator("button").nth(i).is_disabled() for i in (4,5,6)),
                 "local hold overwritten by history")
            field(page,4).fill(ref)
            need(act(page,7)==PAID[lang] and owner(page)==account+" · "+str(balance)+" TEST" and
                 held(page,key)=="hold" and page.locator("button").nth(5).is_disabled(),
                 "manual receipt verification released an unresolved hold")
        need(not errors and len(posts)==2 and responses==[503,503] and
             all(not s.audit for s in servers[1:]),"fresh return traffic")
        print("PASS two fresh EN/FR stores, two parent controls, two recovered IDs and proofs, two holds retained")
        if BACKUP:
            recovered = context.new_page()
            visit(recovered,5,"fr",7)
            check_backup.recover(recovered,archive,account,ref,balance,secret,finished)
            need(not errors and len(posts)==2 and not servers[5].audit,"recovery traffic")
            check_backup.engines(p,archive,secret,lab.chain)
        public = channel.fetch()
        replay = ledger.port.Reader(ledger.port.decode_parts(public),lab.reader_pins())
        proof = lab.payment(ref)
        need(len(replay.rows)==7 and replay.rows[5]["ids"]==[grant] and replay.rows[6]["ids"]==[ref]
             and replay.rows[6]["accounts"][account]==[balance,1] and
             replay.rows[6]["accounts"][lab.recipient][0]==replay.rows[5]["accounts"][lab.recipient][0]+amount
             and proof["sender"]==account and proof["amount"]==amount and proof["height"]==7 and
             proof["settlement"]==replay.rows[6]["settlements"][0] and
             all(sum(a[0] for a in row["accounts"].values())==10000 for row in replay.rows),
             "native replay, conservation or winner mismatch")
        channel.close()
        audit.update(amount=amount,balance=balance,supply=10000,
                     public_history_sha256=b.sha(b.dump(public)))
        print("PASS one grant, one transfer, matching native receipts, unrelated wallet unchanged, STOP",audit)
    finally:
        for flag in late.release.values():
            flag.set()
        channel.open = False
        stopped = channel.api.handle("GET","/feed/"+channel.api.room,host=channel.api.host)[0]
        print("OBSERVED",json.dumps(dict(audit=audit,posts=posts,http=responses,errors=errors,
              controller=late.outcomes,timeouts=late.timeouts,stopped=stopped),sort_keys=True))
        if context:
            context.close()
        for server in servers:
            server.shutdown()
            server.server_close()
        need(stopped==503,"STOP failure")


def main(home):
    os.environ["FIXTURE_RUNTIME"]=str(SITE/"runtime")
    assets = b.files(INPUT,SITE)
    digest = (build_wallet if BACKUP else build)(INPUT,home)
    need(digest==PIN,"inactive renderer manifest changed")
    overlay = home/"overlay"
    spec = importlib.util.spec_from_file_location("rc5_renderer",overlay/"community_public_render.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    assets["entrance.mjs"] = render.revise_entrance((overlay/"public"/"entrance.mjs").read_text()).encode()
    need(render.revise_reader((SITE/"verify.js").read_text()).encode()==assets["verify.js"],"reader changed")
    if BACKUP:
        need(b.sha(assets["entrance.mjs"])==check_backup.ENTRY,"backup renderer changed")
    prior = (home/"previous" if BACKUP else home)/"display"/"overlay"
    spec = importlib.util.spec_from_file_location("parent_renderer",prior/"community_public_render.py")
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    assets["parent.mjs"] = parent.revise_entrance((prior/"public"/"entrance.mjs").read_text()).encode()
    need(b.sha(assets["parent.mjs"])=="b159d0923c58e40eeba54a9c8050397507fd34798ff2b5fa15a24d2f3203f4e1",
         "parent renderer changed")
    need(assets["lab.mjs"].count(b"'./entrance.mjs'")==1,"unexpected test bridge")
    assets["parent-lab.mjs"]=assets["lab.mjs"].replace(b"'./entrance.mjs'",b"'./parent.mjs'")
    print("PASS receipt lookup inventory",digest,"entrance",b.sha(assets["entrance.mjs"]))
    import lab_ledger as f
    from feed_lab import Channel
    import community_publication as pub
    lab = f.Lab()
    channel = Channel(pub,lab,lab.payload(),home)
    assets["profile.json"]=b.dump(dict(b.pins(lab.history()),room=channel.api.room))
    lab.renew()
    channel.publish()
    for lang in ("en","fr"):
        assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                              '<meta name="viewport" content="width=device-width, initial-scale=1"><main></main><script type="module" src="lab.mjs"></script></html>').encode()
        assets["parent-"+lang+".html"]=assets[lang+".html"].replace(b"lab.mjs",b"parent-lab.mjs")
    with sync_playwright() as p:
        trial(p,home,assets,f,lab,channel)


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        # The renderer and fixture have distinct directory namespaces.
        main(workspace)
