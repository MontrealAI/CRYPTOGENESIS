"""Isolated Linux Chromium compatibility run. No public gateway or operator inputs."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
MANIFEST = "d9ce1f50cb61c048bb8f28f35acbd64fc2c3fa62d0915e0514c1a891ed5c1d54"
COMPAT = "cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3"
RUNTIME = "28127a09e839495dc194dc3f56b635df5aae52c7eeab5077d8125891ec00aa72"


def need(ok):
    if not ok:
        raise ValueError("TEST qualification refused")


def dump(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cid(b):
    return "b"+base64.b32encode(b"\x01\x55\x12\x20"+hashlib.sha256(b).digest()).decode().lower().rstrip("=")


def tls(home):
    # Only the temporary browser process sees these NSS stores.
    def run(*args):
        subprocess.run(args, cwd=home, check=True, timeout=20, capture_output=True)

    key = ("-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes")
    run("openssl","req","-x509",*key,"-subj","/CN=Ephemeral TEST CA","-days","1",
        "-addext","basicConstraints=critical,CA:TRUE","-addext","keyUsage=critical,keyCertSign",
        "-keyout","root.key","-out","root.pem")
    run("openssl","req","-new",*key,"-subj","/CN=loopback","-keyout","leaf.key","-out","req")
    (home/"ext").write_text("subjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:FALSE\n"
                            "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n")
    run("openssl","x509","-req","-in","req","-CA","root.pem","-CAkey","root.key",
        "-CAcreateserial","-days","1","-extfile","ext","-out","leaf.pem")
    run("openssl","verify","-CAfile","root.pem","-verify_ip","127.0.0.1","-purpose","sslserver","leaf.pem")
    for folder in (".pki/nssdb",".local/share/pki/nssdb"):
        db = home/folder
        db.mkdir(parents=True, mode=0o700)
        run("certutil","-N","-d","sql:"+str(db),"--empty-password")
        run("certutil","-A","-d","sql:"+str(db),"-t","C,,","-n","Temporary TEST","-i","root.pem")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(home/"leaf.pem",home/"leaf.key")
    return ctx


def files(build, site):
    manifest = (build/"candidate.json").read_bytes()
    need(sha(manifest)==MANIFEST)
    root = build/"overlay"
    source = {}
    for name,h in json.loads(manifest)["files"].items():
        source[name]=(root/name).read_bytes()
        need(sha(source[name])==h)
    assets = {str(p.relative_to(site)):p.read_bytes()
              for p in (site/"runtime").rglob("*") if p.is_file()}
    need(sha(dump({n:sha(b) for n,b in assets.items()}))==RUNTIME)
    reader = (site/"verify.js").read_bytes()
    need(sha(reader)==COMPAT)
    sys.path.insert(0,str(root))
    import community_public_render as render
    need(Path(render.__file__)==root/"community_public_render.py")
    assets.update({n:source["public/"+n] for n in render.MODULES})
    assets["entrance.mjs"]=render.revise_entrance(assets["entrance.mjs"].decode()).encode()
    js=render.revise_reader(reader.decode())
    assets["verify.js"]=js.encode()
    # Include the exact fetch limits, CID traversal, anchors, native worker,
    # receipt and storage checks. Replace only the private page composition.
    compat = (js[:js.index("async function verifyWorker(")] +
              js[js.index("  const C=/^bafkrei"):js.index("  // Private TEST build only.")])
    assets["lab.mjs"]=compat.encode()+(HERE/"lab.mjs").read_bytes()
    return assets


def pins(history):
    p=history["payload"]
    profile=json.loads(p["profile"])
    def point(i):
        cp=json.loads(p["checkpoints"][i])
        return dict(height=i+1,head=sha(dump(cp)),tip=cp["statement"]["block_id"],
                    chain=profile["chain"],pin=profile["pin"])
    start=point(0)
    start["cid"]=cid(dump(dict(schema="join-native-history-1",profile=cid(p["profile"].encode()),
        **{name:[cid(p[name][0].encode())] for name in ("seals","receipts","checkpoints")})))
    return dict(pins=start,floor=point(4))


def serve(assets,ctx,channel,interrupt):
    # Never retain a wallet code, proof body or reply. The audit compares
    # only a digest of the exact request to its independently replayed grant.
    from lab_ledger import port
    audit=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def valid_host(self):
            return self.headers.get("Host")=="127.0.0.1:"+str(self.server.server_port)

        def forward(self,**kwargs):
            # Loopback TLS is checked before mapping this fixed test origin to
            # the application fixture. No upstream connection or live route.
            api=channel.api
            code,headers,data=api.handle(self.command,self.path,host=api.host,**kwargs)
            if interrupt=="after" and self.path=="/operations/grant":
                need(code==200 and json.loads(data)["status"]=="Finalized")
                audit.append("settled")
                self.send_error(503)
                return
            self.send_response(code)
            for name,value in headers.items():
                self.send_header(name,value)
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            size=self.headers.get("Content-Length","")
            if (not self.valid_host() or self.headers.get("Origin")!="https://"+self.headers.get("Host")
                or self.path not in ("/operations/grant","/operations/pay") or not channel.publisher.ready
                or not size.isdecimal() or not 0<int(size)<=131072):
                self.send_error(400)
                return
            raw=self.rfile.read(int(size))
            if self.path=="/operations/grant":
                audit.append(port.digest(json.loads(raw)))
                if len(audit)!=1 or interrupt=="before":
                    self.send_error(503)
                    return
            self.forward(origin=channel.api.origin,media_type=self.headers.get("Content-Type"),body=raw)

        def do_GET(self):
            name=self.path[1:]
            if not self.valid_host():
                self.send_error(400)
                return
            if name.startswith(("feed/","ipfs/")):
                self.forward()
                return
            if name not in assets:
                self.send_error(404)
                return
            data=assets[name]
            if callable(data):
                data=data()
            typ=("application/wasm" if name.endswith(".wasm") else "text/javascript" if name.endswith((".js",".mjs")) else
                 "text/html; charset=utf-8" if name.endswith(".html") else "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type",typ)
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.audit=audit
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server


def browser(p,home):
    return p.chromium.launch_persistent_context(user_data_dir=home/"browser-profile",
        executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),headless=True,
        args=["--disable-gpu","--disable-software-rasterizer","--in-process-gpu",
              "--renderer-process-limit=1","--js-flags=--wasm-num-compilation-tasks=1"],
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home/".config"),
             "XDG_DATA_HOME":str(home/".local/share"),"XDG_CACHE_HOME":str(home/".cache")})


def journey(page,base,lab,channel,reopen,first,interrupt,audit):
    second={"en":"fr","fr":"en"}[first]
    found={"en":"Verified through block ", "fr":"Historique vérifié jusqu’au bloc "}
    paid={"en":"Verified on this device at block 7", "fr":"Paiement vérifié sur cet appareil au bloc 7"}
    grants={"en":"Verified grant · 25 TEST · block 6 · ", "fr":"Versement vérifié · 25 TEST · bloc 6 · "}
    print("TEST start / transact / recover",first,second,first,flush=True)
    page.on("worker",lambda w:print("worker",w.url.split("/")[-1],flush=True))
    page.on("pageerror",lambda e:print("page error",e.name,flush=True))
    def visit(lang):
        r=page.goto(base+"/"+lang+".html")
        need(r.ok and r.security_details()["issuer"]=="Ephemeral TEST CA")
        need(page.evaluate("isSecureContext"))
        page.locator("button").first.wait_for(timeout=10000)
    def act(n,*,expect_error=False):
        btn=page.locator("button").nth(n)
        need(btn.is_enabled())
        btn.click()
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=400000)
        status=page.get_by_role("status").text_content()
        print(n,status,flush=True)
        page.request_gc()
        if expect_error:
            need(n==4 and status.startswith("Unable to verify." if second=="en" else "Vérification impossible."))
        else:
            need("Unable" not in status and "impossible" not in status)
        return status
    def code():
        page.locator("input").first.fill(secret)
    visit(first)
    need(act(0)==found[first]+"5")
    act(2)
    secret=page.locator("code").text_content()
    need(len(secret)==64)
    code()
    act(3)
    owner=page.locator("section section").nth(2).locator("p").nth(1)
    account=owner.text_content().split(" · ")[0]
    need(account.startswith("wallet-") and page.locator("button").nth(4).is_disabled())
    def floor():
        return page.evaluate("""() => JSON.parse(localStorage[Object.keys(localStorage)
            .find(k=>k.startsWith('sovereign-reader-v1:'))])""")
    from tip_renewal import renew_fixture
    def check_rollover(prior, report, n):
        current=floor()
        need(prior["height"]==current["height"]==report["height"]==n)
        need(prior["link"]==report["old"] and current["link"]==report["new"])
        need(current["link"]!=prior["link"] and prior["tip"]==current["tip"] and
             prior["issued"]<current["issued"] and report["prior_digest"]!=report["digest"])
        print("PASS browser verified same block after witness renewal",n,flush=True)
    old=floor()
    while int(time.time())<=old["issued"]:
        time.sleep(.1)
    lab.renew()
    channel.publish()
    visit(second)
    need(act(0)==found[second]+"5")
    new=floor()
    need(old["tip"]==new["tip"] and old["link"]!=new["link"] and old["issued"]<new["issued"])
    code()
    act(3)
    need(owner.text_content().startswith(account))
    # Check eligibility before dispatch and distinguish a durable hold
    # from the disabled state caused by a blank field or busy wallet.
    chain=json.loads(lab.history()["payload"]["profile"])["chain"]
    def marker():
        key="test-grant-v1:"+chain+":"+account
        return page.evaluate("key => localStorage.getItem(key)",key)
    def blocked_with_code():
        need(marker()=="hold")
        code()
        need(page.locator("input").first.input_value()==secret)
        need(page.locator("button").nth(4).is_disabled())
        need(page.locator("button").nth(5).is_enabled())
        page.locator("input").first.fill("")
    need(page.locator("input").first.input_value()=="" and marker() is None)
    need(page.locator("button").nth(4).is_disabled() and not channel.exchanges)
    code()
    if interrupt:
        act(4,expect_error=True)
        need(floor()==new and not page.locator('[data-proof="registration"]').text_content())
        blocked_with_code()
        need(len(audit[0])==64)
        page.context.close()
        page=reopen()
        visit(first)
        need(floor()==new and marker()=="hold")
        seen=6 if interrupt=="after" else 5
        need(act(0)==found[first]+str(seen))
        code()
        act(3)
        blocked_with_code()
        owner=page.locator("section section").nth(2).locator("p").nth(1).text_content()
        need(owner.startswith(account+" · "))
        shown=page.locator('[data-proof="registration"]').text_content()
        from lab_ledger import port
        payload=channel.fetch()
        replay=port.Reader(port.decode_parts(payload),lab.reader_pins())
        need(len(replay.rows)==seen and channel.budget==channel.exchanges)
        if interrupt=="before":
            need(len(audit)==1 and not channel.exchanges and account not in replay.rows[-1]["accounts"])
            need(not shown and "25 TEST" not in owner and lab.visitor is None)
            print("PASS grant interrupted before relay, H5 still held after restart, zero relay calls")
        else:
            need(len(audit)==2 and audit[1]=="settled" and [k for k,_ in channel.exchanges]==["grant"])
            item,=json.loads(payload["seals"][-1])["native_block"]["body"]["transactions"]
            need(port.digest(dict(body=item["body"],proof=item["proof"]))==audit[0])
            need(item["body"]["payload"]["account"]==account and item["body"]["nonce"]==2)
            txid,=replay.rows[-1]["ids"]
            digest,=replay.rows[-1]["settlements"]
            need(shown.startswith(grants[first]) and txid in shown and digest in shown)
            need(owner==account+" · 25 TEST" and replay.rows[-1]["accounts"][account]==[25,0])
            print("PASS grant reply lost after settlement, H6 recovered by exact request, one relay call")
        need(channel.original==sha(channel.path.read_bytes()))
        channel.open=False
        need(channel.api.handle("GET","/feed/"+channel.api.room,host=channel.api.host)[0]==503)
        return
    need(act(4)==found[second]+"6")
    need(marker()=="hold" and [kind for kind,_ in channel.exchanges]==["grant"])
    need(owner.text_content()==account+" · 25 TEST")
    row=lab.history()["rows"][5]
    need(len(row["ids"])==len(row["settlements"])==1)
    def check_grant(prefix):
        text=page.locator('[data-proof="registration"]').text_content()
        need(text.startswith(prefix) and row["ids"][0] in text and row["settlements"][0] in text)
    check_grant(grants[second])
    prior=floor()
    report=renew_fixture(lab,channel)
    need(report["txid"]==row["ids"][0] and report["prior_digest"]==row["settlements"][0])
    need(act(1)==found[second]+"6")
    check_rollover(prior,report,6)
    row=lab.history()["rows"][5]
    need(row["settlements"]==[report["digest"]] and row["ids"]==[report["txid"]])
    check_grant(grants[second])
    need(owner.text_content()==account+" · 25 TEST")
    blocked_with_code()
    code()
    page.locator("input").nth(1).fill(lab.recipient)
    page.locator("input").nth(2).fill("7")
    act(5)
    code()
    act(6)
    ref=page.locator("input").nth(4).input_value()
    need(len(ref)==64 and [kind for kind,_ in channel.exchanges]==["grant","pay"])
    need(act(7)==paid[second])
    need(owner.text_content()==account+" · 9 TEST")
    need((found[second]+"7 · ") in page.locator("section section").nth(1).locator("p").text_content())
    check_grant(grants[second])
    prior=floor()
    proof_before=lab.payment(ref)
    # Close the entire first browser before renewing the tip. Keep just the
    # same private test profile. Never copy or inject a storage record.
    page.context.close()
    report=renew_fixture(lab,channel)
    page=reopen()
    owner=page.locator("section section").nth(2).locator("p").nth(1)
    need(proof_before["settlement"]==report["prior_digest"] and ref==report["txid"])
    visit(first)
    need(floor()==prior and marker()=="hold")
    need(act(0)==found[first]+"7")
    check_rollover(prior,report,7)
    code()
    act(3)
    need(owner.text_content()==account+" · 9 TEST")
    check_grant(grants[first])
    need(page.locator("input").nth(4).input_value()==ref)
    need(page.locator("button").nth(4).is_disabled())
    need(act(7)==paid[first])
    blocked_with_code()
    print("PASS grant hold survived browser shutdown and code re-entry",first,flush=True)
    proof=lab.payment(ref)
    need(proof==dict(proof_before,settlement=report["digest"]))
    need(proof["amount"]==7 and proof["sender"]==account and proof["height"]==7)
    need([kind for kind,_ in channel.exchanges]==["grant","pay"] and floor()["height"]==7)
    channel.close()
    print("PASS disposable Chromium TLS EN/FR through feed, CID fetch, relay and STOP,"
          " renewal H5/H6/H7, one H6 registration, one H7 payment, restored receipt")


def main(build,site,first,interrupt=None):
    if not __debug__:
        sys.exit("No optimized execution")
    assets=files(build,site)
    print("TEST verification target: browser WebAssembly")
    sys.path.insert(0,str(HERE))
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        ctx=tls(home)
        os.environ["FIXTURE_RUNTIME"]=str(site/"runtime")
        from lab_ledger import Lab
        from feed_lab import Channel
        import community_publication as pub
        need(Path(pub.__file__)==build/"overlay"/"community_publication.py")
        lab=Lab()
        channel=Channel(pub,lab,lab.payload(),home)
        assets["profile.json"]=dump(dict(pins(lab.history()),room=channel.api.room))
        for lang in ("en","fr"):
            assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
        server=serve(assets,ctx,channel,interrupt)
        try:
            with sync_playwright() as p:
                origin="https://127.0.0.1:"+str(server.server_port)
                contexts=[]
                def start():
                    app=browser(p,home)
                    contexts.append(app)
                    app.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
                    page,=app.pages
                    return page
                try:
                    journey(start(),origin,lab,channel,start,first,interrupt,server.audit)
                    need(len(contexts)==2)
                finally:
                    if contexts:
                        contexts[-1].close()
        finally:
            server.shutdown()
            server.server_close()


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)!=3:
        sys.exit("usage: browser_restart_lab.py BUILD SITE")
    build,site=[Path(x).resolve(strict=True) for x in sys.argv[1:]]
    main(build,site,"fr","before")
    main(build,site,"en","after")
    for first in ("en","fr"):
        main(build,site,first)
