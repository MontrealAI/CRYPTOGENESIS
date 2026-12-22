"""Disposable TEST browser integration. No CLI or operational bind."""
from base64 import b64decode
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import ssl
import subprocess
import sys
import threading
import time as tm
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

import gateway as g
from adapter import StarterTranche
from public_visitor_admission import PublicVisitorAdmission, digest

app_boundary=os.environ.get("DISPOSABLE_VISITOR_APPLICATION_BOUNDARY")=="1"
snapshot_boundary=os.environ.get("DISPOSABLE_VISITOR_SNAPSHOT_BOUNDARY")=="1"
if snapshot_boundary and not app_boundary:
    raise SystemExit("Snapshot composition requires the standalone boundary")
renewal=os.environ.get("DISPOSABLE_VISITOR_WITNESS_RENEWAL")=="1"
if renewal and not snapshot_boundary:
    raise SystemExit("Witness renewal requires the stock-verified snapshot")
durable=os.environ.get("DISPOSABLE_VISITOR_DURABLE_PROOFS")=="1"
if durable and not renewal:
    raise SystemExit("Durable proof fixture requires same-height witness renewal")
cid_cache=os.environ.get("DISPOSABLE_VISITOR_CID_CACHE")=="1"
race=os.environ.get("DISPOSABLE_VISITOR_GRANT_RACE")=="1"
triple=os.environ.get("DISPOSABLE_VISITOR_TRIPLE_RACE")=="1"
if triple and not race:
    raise SystemExit("Three-wallet fixture requires explicit grant-race mode")
visitors=3 if triple else 2
if os.environ.get("DISPOSABLE_PUBLIC_VISITOR_LOOPBACK") != "1":
    raise SystemExit("Disposable public-visitor fixture disabled")
fixture_path=Path(os.environ["EXACT_FIXTURE"])
sys.argv[:]=[sys.argv[0],str(Path(os.environ["STOCK"])/"candidate"/"web"),"--dynamic","--single","--named-payee"]
exec(compile(fixture_path.read_text().split("if __name__=='__main__':")[0],str(fixture_path),"exec"))

d=Path.cwd()
tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(d/"tls.crt",d/"tls.key")
edge=g.EdgeServer(("127.0.0.1",0),None,tls)
assert edge.server_address[0]=="127.0.0.1"
host=f"127.0.0.1:{edge.server_port}"
origin=f"https://{host}"
genesis_pin=hashlib.sha256(canonical(genesis)).hexdigest()
assert genesis_pin!=g.GENESIS
bank=fixture.ledger.state["accounts"]["sponsor"]
tranche=StarterTranche("sponsor",25,14,bank["nonce"],visitors,bank["balance"]-39*visitors)
scope=dict(profile="public-visitor-test-disposable-v1",chain=initial.chain_id,
           floor_height=fixture.ledger.height,floor_tip=fixture.ledger.tip,
           sponsor_policy_sha256=digest(bank["policy"]),tranche=asdict(tranche),
           ttl_blocks=12,witness_policy_pin=pin)
def history_bytes():
    return dict(policy=wpolicy,seals=fixture.seals,checkpoints=[cp for cp,_ in rows])
dispatch=[]
def enqueue(wire):
    native_submit(wire)
    dispatch.append(json.loads(wire)["body"]["kind"])
def open_admission():
    return PublicVisitorAdmission(d/"admission.sqlite",scope=scope,expected_scope_sha256=digest(scope),
    verified_view=lambda:fixture.ledger,
    tip_at=lambda h: rows[h-1][0]["statement"]["block_id"],
    enqueue_once=enqueue,read_history=history_bytes,
    sign_sponsor=lambda message: wallet.sign_message(crypto,keys["sponsor"],message))

service=open_admission()
initial_feed,_=feed_for(len(rows))
p=dict(origin=origin,room=room,readerPins=stockpins,walletFloor=pinned_floor,genesisSha256=genesis_pin,
       sponsorTTLBlocks=12,recipient="alice",starterGrantTEST=25)
pinned_floor["cid"]=stockpins["cid"]
build=d/"public-fixture"
g.render(d/"closed",Path(os.environ["DYNAMIC_MODULE_DIR"]),p,build,disposable=True,disposable_stale_retry=race,disposable_cid_cache=cid_cache)
manifest=g.parse((build/"build.json").read_bytes())["files"]
trusted_assets={name:(build/name).read_bytes() for name in manifest}
assert all(g.sha(b)==manifest[n] for n,b in trusted_assets.items())
lock=threading.Lock()
dropped=[]
counts={}
grant_nonces=[]
arrivals=threading.Lock()
barrier=threading.Barrier(visitors)
proof_bytes=0
def manifest_view():
    feed,objects=feed_for(len(rows))
    return feed,objects

if snapshot_boundary:
    from public_visitor_snapshot import PublicVisitorSnapshot
    from public_visitor_application import raw_cid

    def read_certified():
        # Called under the same fixture mutex that protects native submission.
        captured=parts()
        return {k: v.encode() if k=="profile" else tuple(x.encode() for x in v)
                for k,v in captured.items()}

    reader_path=Path(os.environ["STOCK"])/"candidate"/"web"/"port.py"
    scope_snapshot=dict(mode="disposable-public-snapshot-v1",chain=initial.chain_id,
        witness_pin=pin,genesis_sha256=genesis_pin,
        reader_sha256="d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658",
        floor_height=pinned_floor["height"],floor_tip=pinned_floor["tip"],floor_head=pinned_floor["head"])
    producer=PublicVisitorSnapshot(scope=scope_snapshot,expected_scope_sha256=digest(scope_snapshot),
                                  read_certified=read_certified,stock_reader=reader_path,enabled=True)
    published={}
    current_generation=None
    current_snapshot=None
    retained_cids={}
    renewal_observed=[]

    def start_worker():
        global proof_worker
        proof_worker=subprocess.Popen([sys.executable,str(Path(__file__).with_name("public_proof_worker.py")),
                                       str(reader_path),str(d/"public-proof-only.sqlite")],
                                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        proof_worker.stdin.write(json.dumps(scope_snapshot)+"\n")
        proof_worker.stdin.flush()
        result=json.loads(proof_worker.stdout.readline())
        assert result=={"pid":proof_worker.pid}
        return proof_worker.pid

    def stop_worker():
        proof_worker.stdin.close()
        assert proof_worker.wait(timeout=30)==0
        proof_worker.stdout.close()

    def worker_request(op, obj):
        proof_worker.stdin.write(json.dumps((op,obj),separators=(",",":"))+"\n")
        proof_worker.stdin.flush()
        return json.loads(proof_worker.stdout.readline())

    def historical_cid(cid):
        result=worker_request("resolve",cid)
        if "result" not in result:
            raise KeyError(cid)
        return b64decode(result["result"], validate=True)

    if durable:
        start_worker()

    def manifest_view():
        global current_generation,current_snapshot
        # Proof objects are immutable. One verified snapshot per fixture certificate;
        # the initial inventory and subsequent updates share the native mutation lock.
        generation=(fixture.ledger.height,fixture.ledger.tip,digest(rows[-1][0]))
        if current_generation!=generation:
            if durable:
                result=worker_request("publish",parts())
                assert "result" in result, "archive refused current certified observation"
                f,cas=result["result"]
                feed,objects=b64decode(f,validate=True),{k:b64decode(v,validate=True) for k,v in cas.items()}
            else:
                feed,objects=producer()
            item,=json.loads(feed)["entries"]
            assert (item["height"],item["tip"])==generation[:2]
            assert all(raw_cid(v)==k for k,v in objects.items())
            if renewal and not durable:
                assert all(k not in retained_cids or retained_cids[k]==v for k,v in objects.items())
                retained_cids.update(objects)
                objects=dict(retained_cids)
            elif current_snapshot and not renewal:
                assert current_snapshot[1].items() <= objects.items()
            current_snapshot=feed,objects
            current_generation=generation
            published[item["height"]]=item["cid"]
        return current_snapshot

if renewal:
    def renew_tip_checkpoint():
        global current_generation,app,service
        # Divert no public route: this simulates a direct fresh witness handoff.
        old_feed,old_objects=manifest_view()
        old_entry,=json.loads(old_feed)["entries"]
        old_cp,_=rows[-1]
        stamp=old_cp["statement"]["issued_at"]
        while int(tm.time())<=stamp:
            tm.sleep(0.1)
        now=int(tm.time())
        statement=dict(old_cp["statement"],issued_at=now,valid_until=now+3600)
        cp=history.assemble([history._sign(w,keys[w],statement,wpolicy,crypto) for w in witnesses[:2]])
        head=fixture.ledger
        previous=history.retained_anchor(old_cp["statement"])
        anchor,wkeys=history.authenticate(wpolicy,pin,cp,at_unix=now,
                                          minimum_height=head.height,previous=previous,backend=crypto)
        block=fixture.seals[-1]["native_block"]
        history._observes_history(wkeys,anchor)(head,block)
        body=block["body"]
        receipts=[dict(certificate=block["certificate"],
                       packet=submission.browser_settlement(head,cp,lambda h:body,
                              submission.transaction_id(item),head.height,at_unix=now))
                  for item in body["transactions"]]
        rows[-1]=cp,receipts
        fresh_feed,fresh_objects=manifest_view()
        fresh_entry,=json.loads(fresh_feed)["entries"]
        assert fresh_entry==dict(old_entry,cid=fresh_entry["cid"])
        assert fresh_entry["cid"]!=old_entry["cid"]
        if durable:
            assert old_entry["cid"] not in fresh_objects
            prior=proof_worker.pid
            stop_worker()
            assert start_worker()!=prior
            assert worker_request("resolve",old_entry["cid"])=={"error":True}
            current_generation=None
            assert manifest_view()[0]==fresh_feed
            # Reconstruct the request application and admission journal under
            # the same trusted origin, with no memory of the old callbacks.
            service=open_admission()
            app=open_app(service)
            assert all(service.status(txid)=={"id":txid,"status":"Finalized"} for txid in ids)
            print("PASS application remount and admission journal reopen, both exact payments finalized",flush=True)
        else:
            assert old_objects.items() <= fresh_objects.items()
        for cid in (old_entry["cid"],fresh_entry["cid"]):
            found=app.handle("GET","/ipfs/"+cid+"?format=raw",host=host)
            assert found[0]==200 and raw_cid(found[2])==cid
        (d/"test-prior-public-cid").write_text(old_entry["cid"])
        renewal_observed.append(head.height)

if app_boundary:
    from public_visitor_application import PublicVisitorApplication
    from public_visitor_ui import peer_wallet, visitor_page
    for page in ("index.html","fr.html"):
        trusted_assets[page]=visitor_page(trusted_assets[page],french=page=="fr.html")
        manifest[page]=g.sha(trusted_assets[page])
    trusted_assets["entrance.mjs"]=peer_wallet(trusted_assets["entrance.mjs"])
    manifest["entrance.mjs"]=g.sha(trusted_assets["entrance.mjs"])
    app_profile=dict(mode="disposable-visitor-application-v1",origin=origin,
                     chain=initial.chain_id,room=room,assets_sha256=digest(manifest))
    try:
        PublicVisitorApplication(profile=app_profile,expected_profile_sha256=digest(app_profile),
                                 assets=trusted_assets,admission=service,snapshot=manifest_view)
    except ValueError: pass
    else: raise AssertionError("default disabled application did not close")
    try:
        PublicVisitorApplication(profile=app_profile,expected_profile_sha256=digest(app_profile),
                                 assets=dict(trusted_assets, **{"index.html":b"wrong"}),
                                 admission=service,snapshot=manifest_view,enabled=True)
    except ValueError: pass
    else: raise AssertionError("modified asset manifest accepted")
    profile_pin=digest(app_profile)
    def open_app(admission):
        return PublicVisitorApplication(profile=app_profile,expected_profile_sha256=profile_pin,
                                 assets=trusted_assets,admission=admission,snapshot=manifest_view,
                                 historical_cid=historical_cid if durable else None,enabled=True)
    app=open_app(service)
    assert app.handle("GET","/",host=host)[2]==trusted_assets["index.html"]
    assert app.handle("GET","/fr.html",host=host)[2]==trusted_assets["fr.html"]
    assert app.handle("GET","/feed/"+room,host="localhost")[0]==404
    assert app.handle("GET","/build.json",host=host)[0]==404
    assert app.handle("POST","/operations/grant",host=host,origin="https://localhost",
                      media_type="application/json",body=b"{}")[0]==404
    assert app.handle("POST","/operations/grant",host=host,origin=origin,
                      media_type="application/json",body=b'{"body":1,"body":2}')[0]==409
    if snapshot_boundary:
        # The same bytes the browser will request; no operator routes or asset manifest.
        with lock:
            base=app.handle("GET","/feed/"+room,host=host)
            assert base[0]==200 and base[1]["Cache-Control"]=="no-store"
            entry,=json.loads(base[2])["entries"]
            assert entry["height"]==pinned_floor["height"]
            assert app.handle("GET","/ipfs/"+entry["cid"]+"?format=raw",host=host)[0]==200
        from unittest.mock import patch
        with patch("public_visitor_application.time",return_value=rows[-1][0]["statement"]["valid_until"]):
            assert app.handle("GET","/feed/"+room,host=host)[0]==404
            for operation in ("grant","pay"):
                assert app.handle("POST","/operations/"+operation,host=host,origin=origin,
                                  media_type="application/json",body=b"{}")[0]==503
        print("PASS expired cached witness blocks publication and both operations",flush=True)
        for path in ("/owner","/session","/private","/operator","/admission.sqlite","/build.json"):
            assert app.handle("GET",path,host=host)[0]==404
            assert app.handle("POST",path,host=host,origin=origin,
                              media_type="application/json",body=b"{}")[0]==404
    assert not dispatch

class Visitor(BaseHTTPRequestHandler):
    def reply_app(self,code,headers,body):
        self.send_response(code)
        self.send_header("Content-Length",str(len(body)))
        for k,v in headers.items(): self.send_header(k,v)
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args): pass
    def reply(self,status,body=b"",mime="application/json",csp=None,immutable=False):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","private, max-age=31536000, immutable" if immutable else "no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        if csp: self.send_header("Content-Security-Policy",csp)
        self.end_headers()
        self.wfile.write(body)
    def same_host(self):
        return self.headers.get_all("Host")==[host]
    def do_GET(self):
        global proof_bytes
        if not self.same_host(): return self.reply(404)
        if app_boundary:
            with lock:
                code,headers,body=app.handle("GET",self.path,host=host)
                if code==200 and self.path.startswith(("/ipfs/","/feed/")):
                    proof_bytes+=len(body)
                return self.reply_app(code,headers,body)
        u=urlsplit(self.path)
        if u.scheme or u.netloc or u.fragment: return self.reply(404)
        with lock:
            path=u.path.removeprefix("/")
            if path in trusted_assets and (not u.query or
                    (path.startswith("runtime/") and u.query=="sha256="+manifest[path])):
                mime=("text/javascript" if path.endswith((".js",".mjs")) else
                      "text/html" if path.endswith(".html") else
                      "application/wasm" if path.endswith(".wasm") else "application/octet-stream")
                return self.reply(200,trusted_assets[path],mime,g.BLOB_CSP if path in ("verify.js","local.mjs") else None)
            if path=="feed/"+room and not u.query:
                feed,_=manifest_view()
                proof_bytes+=len(feed)
                return self.reply(200,feed)
            if path.startswith("ipfs/") and u.query=="format=raw":
                _,objects=manifest_view()
                b=objects.get(path[5:].removeprefix("/"))
                if b is not None:
                    proof_bytes+=len(b)
                    return self.reply(200,b,"application/octet-stream",immutable=cid_cache)
            m=re.fullmatch(r"operations/status/([a-f0-9]{64})",path)
            if m and not u.query:
                return self.reply(200,g.canon(service.status(m[1])))
            return self.reply(404)
    def do_POST(self):
        if (not self.same_host() or self.headers.get_all("Origin")!=[origin]
                or self.path not in ("/operations/grant","/operations/pay")
                or self.headers.get("Transfer-Encoding") is not None
                or self.headers.get("Content-Type")!="application/json"): return self.reply(404)
        lengths=self.headers.get_all("Content-Length")
        if not lengths or len(lengths)!=1 or not re.fullmatch(r"[1-9][0-9]{0,5}",lengths[0]):
            return self.reply(404)
        size=int(lengths[0])
        if not 0 < size <= 131072: return self.reply(404)  # existing edge wire envelope
        try:
            wire=self.rfile.read(size)
            if len(wire)!=size: return self.reply(404)
            kind=self.path.rsplit("/",1)[1]
            if race and kind=="grant":
                nonce=g.parse(wire)["body"]["nonce"]
                with arrivals:
                    grant_nonces.append(nonce)
                    pair=len(grant_nonces)<=visitors
                if pair:
                    barrier.wait(timeout=180)
        except (ValueError,KeyError,TypeError,threading.BrokenBarrierError):
            return self.reply(409)
        with lock:
            try:
                counts[kind]=counts.get(kind,0)+1
                if app_boundary:
                    code,headers,body=app.handle("POST",self.path,host=host,origin=origin,
                                                 media_type="application/json",body=wire)
                    if code!=200: return self.reply_app(code,headers,body)
                    txid=g.parse(body)["id"]
                else:
                    txid=service.grant(canonical(g.parse(wire))) if kind=="grant" else service.payment(wire)
                if kind=="pay" and not dropped:
                    dropped.append(txid)
                    self.close_connection=True
                    return
                if renewal and kind=="pay" and counts["pay"]==visitors:
                    renew_tip_checkpoint()
                if app_boundary: return self.reply_app(code,headers,body)
                return self.reply(200,g.canon(service.status(txid)))
            except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
                return self.reply(409)

edge.RequestHandlerClass=Visitor
thread=threading.Thread(target=edge.serve_forever,daemon=True)
thread.start()
started=tm.monotonic()
try:
    subprocess.run(["python",str(Path(__file__).with_name("public_loopback_driver.py")),origin],check=True)
finally:
    edge.shutdown()
    edge.server_close()
    if durable: stop_worker()
if race: assert grant_nonces==[tranche.first_nonce]*visitors + list(range(tranche.first_nonce+1,tranche.first_nonce+visitors))
assert counts=={"grant":2*visitors-1 if race else visitors,"pay":visitors} and dispatch==["sponsor_account"]*visitors+["transfer"]*visitors
assert len(dropped)==1 and len(ids)==visitors and dropped[0] in ids
assert fixture.ledger.state["accounts"]["sponsor"]["balance"]==tranche.reserve
assert sum(a["balance"] for a in fixture.ledger.state["accounts"].values())==10000
if race: print(f"PASS grant race: {visitors} same-nonce attempts; {visitors-1} refusals and explicit fresh-nonce retries")
wallet_label="three bilingual wallets" if triple else "two bilingual wallets"
print(f"PASS disposable public loopback: {wallet_label}, exact native receipts, no duplicate, 10000 TEST; elapsed={tm.monotonic()-started:.2f}s proof_response_bytes={proof_bytes}")
if app_boundary: print("PASS standalone request boundary default disabled; opted-in disposable transport only")
if snapshot_boundary:
    assert len(published)>=3 and min(published)==pinned_floor["height"]
    assert max(published)==fixture.ledger.height and len(set(published.values()))==len(published)
    print(f"PASS stock-verified application snapshot generations={sorted(published)}; atomic source, consistent CID closure, no private routes")
if renewal:
    assert renewal_observed==[fixture.ledger.height]
    print(f"PASS dual-witness same-height renewal H{renewal_observed[0]} retained both verified CID generations and stable native identities")
if durable:
    print("PASS actual proof archive process restart; cold historical lookup refused until freshly verified, uncached old CID served via durable resolver")
