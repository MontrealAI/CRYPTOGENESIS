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
MANIFEST = "caf4853bbe9ea9d236f42c28f2bef7b98d0b5ddfdf4477e946537e1cfa829f49"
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
    # Use the pinned earlier reader's exact file import, checkpoint, proof and
    # worker code. Replace only UI scaffolding and network bindings in this lab.
    compat = (js[:js.index("async function bounded(")] +
              js[js.index("  const C=/^bafkrei"):js.index("  function sealIndex(")] +
              js[js.index("  const MAX_HISTORY="):js.index("  // Private TEST build only.")])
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


def serve(assets,ctx):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            name=self.path[1:]
            if name not in assets or self.headers.get("Host")!="127.0.0.1:"+str(self.server.server_port):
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
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server


def browser(p,home):
    return p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or shutil.which("chromium"),headless=True,
        args=["--disable-gpu","--disable-software-rasterizer","--in-process-gpu",
              "--renderer-process-limit=1","--js-flags=--wasm-num-compilation-tasks=1"],
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home/".config"),
             "XDG_DATA_HOME":str(home/".local/share"),"XDG_CACHE_HOME":str(home/".cache")})


def journey(page,base,lab):
    calls={"grant":0,"pay":0}
    def dispatch(kind,body):
        need(kind in calls and calls[kind]==0)
        calls[kind]+=1
        (lab.grant if kind=="grant" else lab.pay)(body)
        return True
    page.expose_function("dispatchFixture",dispatch)
    page.on("worker",lambda w:print("worker",w.url.split("/")[-1],flush=True))
    page.on("pageerror",lambda e:print("page error",e.name,flush=True))
    def visit(lang):
        r=page.goto(base+"/"+lang+".html")
        need(r.ok and r.security_details()["issuer"]=="Ephemeral TEST CA")
        need(page.evaluate("isSecureContext"))
        page.locator("button").first.wait_for(timeout=10000)
    def act(n):
        btn=page.locator("button").nth(n)
        need(btn.is_enabled())
        btn.click()
        page.wait_for_function("() => !document.querySelector('button').disabled",timeout=400000)
        status=page.get_by_role("status").text_content()
        print(n,status,flush=True)
        page.request_gc()
        need("Unable" not in status and "impossible" not in status)
        return status
    def code():
        page.locator("input").first.fill(secret)
    visit("en")
    need(act(0).endswith(" 5"))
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
    old=floor()
    while int(time.time())<=old["issued"]:
        time.sleep(.1)
    lab.renew()
    visit("fr")
    need(act(0).endswith(" 5"))
    new=floor()
    need(old["tip"]==new["tip"] and old["link"]!=new["link"] and old["issued"]<new["issued"])
    code()
    act(3)
    need(owner.text_content().startswith(account))
    code()
    need(act(4).endswith(" 6"))
    need(owner.text_content()==account+" · 25 TEST")
    code()
    need(page.locator("button").nth(4).is_disabled())
    page.locator("input").nth(1).fill(lab.recipient)
    page.locator("input").nth(2).fill("7")
    act(5)
    code()
    act(6)
    ref=page.locator("input").nth(4).input_value()
    need(len(ref)==64 and calls=={"grant":1,"pay":1})
    need(act(7)=="Paiement vérifié sur cet appareil au bloc 7")
    visit("en")
    need(act(0).endswith(" 7"))
    code()
    act(3)
    need(owner.text_content()==account+" · 9 TEST")
    need(page.locator("input").nth(4).input_value()==ref)
    need(page.locator("button").nth(4).is_disabled())
    need(act(7)=="Verified on this device at block 7")
    proof=lab.payment(ref)
    need(proof["amount"]==7 and proof["sender"]==account and proof["height"]==7)
    need(calls=={"grant":1,"pay":1} and floor()["height"]==7)
    print("PASS disposable Chromium EN/FR renewal H5, one H6 registration, one H7 payment, restored receipt")


def main(build,site):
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
        lab=Lab()
        assets["profile.json"]=dump(pins(lab.history()))
        assets["history.json"]=lambda:dump(lab.payload())
        for lang in ("en","fr"):
            assets[lang+".html"]=(f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
                '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
        server=serve(assets,ctx)
        try:
            with sync_playwright() as p:
                app=browser(p,home)
                try:
                    page=app.new_page()
                    origin="https://127.0.0.1:"+str(server.server_port)
                    page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
                    journey(page,origin,lab)
                finally:
                    app.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)!=3:
        sys.exit("usage: browser_lab.py BUILD SITE")
    main(*[Path(x).resolve(strict=True) for x in sys.argv[1:]])
