"""Disposable edge tests; no AWS, signer, live inputs or credential output."""
import base64, hashlib, http.client, json, os, secrets, ssl, subprocess, tempfile, threading, time
from http.server import ThreadingHTTPServer
from pathlib import Path
import gateway as g

def cid(b):return "b"+base64.b32encode(b"\x01\x55\x12\x20"+hashlib.sha256(b).digest()).decode().lower().rstrip("=")
def put(p,o):p.write_bytes(g.canon(o))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    stock=Path(os.environ["STOCK"])
    base=Path(os.environ["BASE_SOURCE_DIR"])
    reader=Path(os.environ["READER_SITE_DIR"])
    mods=Path(os.environ["DYNAMIC_MODULE_DIR"])
    closed=d/"closed"
    subprocess.run(["python","-ISB",base/"research/genesis_test/browser_return/stage_ui.py",reader,stock,closed],check=True,stdout=subprocess.DEVNULL)
    sock=ThreadingHTTPServer(("127.0.0.1",0),None,bind_and_activate=False)
    sock.server_bind(); sock.server_activate()
    origin="https://127.0.0.1:"+str(sock.server_port)
    now=int(time.time())
    h1=dict(chain="1"*96+":"+"2"*96,pin="3"*96+":"+"4"*96,height=1,head="5"*64,tip="6"*96+":"+"7"*96,cid=cid(b"test anchor"))
    h2=dict(h1,height=2,tip="8"*96+":"+"9"*96,head="6"*64)
    p=dict(origin=origin,room="0"*64,readerPins=h1,walletFloor=h2,genesisSha256="1"*64,sponsorTTLBlocks=12,recipient="alice")
    amount = 25 if os.environ.get("DISPOSABLE_STARTER_25")=="1" else 100
    if amount == 25:
        p["starterGrantTEST"]=25
        for invalid, disposable in [(p,False),(dict(p,starterGrantTEST=True),True),
                (dict(p,genesisSha256=g.GENESIS),True)]:
            try: g.profile(invalid,disposable)
            except ValueError: pass
            else: raise AssertionError("unscoped starter offer")
    build=d/"build"
    b_sha=g.render(closed,mods,p,build,disposable=True)
    assert b_sha==g.render(closed,mods,p,d/"same",disposable=True)
    for name in ['verify.js','local.mjs','entrance.mjs','journey.mjs','wallet.mjs']:
        subprocess.run(['node','--check',build/name],check=True)
    if "HISTORICAL_PINS" in os.environ:
        hp=g.parse(Path(os.environ["HISTORICAL_PINS"]).read_bytes())
        locked=dict(p,readerPins=hp["readerPins"],walletFloor=hp["walletFloor"],genesisSha256=g.GENESIS)
        g.render(closed,mods,locked,d/"exact-operating-render-only")
        subprocess.run(['node','--check',d/"exact-operating-render-only"/'verify.js'],check=True)
    proofs=d/"proofs"; (proofs/"snapshots").mkdir(parents=True)
    mail=d/"mail"; (mail/"status").mkdir(parents=True,mode=0o700);mail.chmod(0o700)
    def publish(info):
        staged=d/"staged";(staged/"objects").mkdir(parents=True)
        block=b"disposable TEST CID object"
        x=cid(block); (staged/"objects"/x).write_bytes(block)
        write=dict(schema="node-native-feed-2",entries=[dict(chain=h1["chain"],height=2,cid=x,tip=h2["tip"],ids=[])])
        put(staged/"feed.json",write)
        put(staged/"pins.json",info)
        manifest="".join(g.sha((staged/p).read_bytes())+"  "+p+"\n" for p in ["pins.json","feed.json","objects/"+x])
        (staged/"SHA256SUMS").write_text(manifest)
        digest=g.sha(manifest.encode())
        staged.rename(proofs/"snapshots"/digest)
        put(proofs/"new.json",{"snapshot":digest});(proofs/"new.json").replace(proofs/"current.json")
        return x
    info=dict(readerPins=h1,walletFloor=h2,height=2,fresh=False,witnessIssuedAt=now-1,witnessValidUntil=now+120)
    publish(info)
    access=secrets.token_urlsafe(32)
    c=dict(scope=secrets.token_hex(32),accessDigest=g.sha(access.encode()),cookieKey=secrets.token_hex(32),expires=now+120,
      build=str(build),buildSha256=b_sha,proofs=str(proofs),mailbox=str(mail))
    app=g.App(c,disposable=True);sock.RequestHandlerClass=g.handler(app)
    cert=d/"tls.pem";key=d/"tls.key"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-keyout",key,"-out",cert,
        "-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1"],check=True,stderr=subprocess.DEVNULL)
    served=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);served.load_cert_chain(cert,key)
    sock.socket=served.wrap_socket(sock.socket,server_side=True)
    threading.Thread(target=sock.serve_forever,daemon=True).start()
    trusted=ssl.create_default_context(cafile=str(cert))
    cookie=None
    def request(path,method="GET",value=None,origin_header=origin,authenticated=False):
        dest=http.client.HTTPSConnection("127.0.0.1",sock.server_port,context=trusted,timeout=5)
        headers={"Origin":origin_header}
        if authenticated:headers["Cookie"]=cookie
        body=value if isinstance(value,bytes) else g.canon(value) if value is not None else None
        dest.request(method,path,body,headers)
        res=dest.getresponse(); data=res.read(); out=(res.status,res.headers,data);dest.close()
        return out
    assert request("/start")[0]==200
    assert request("/index.html")[0]==404
    assert request("/session","POST",{"code":access})[0]==404
    assert request("/operations/grant","POST",{})[0]==404
    x=publish(dict(info,fresh=True))
    status,headers,data=request("/session","POST",{"code":access})
    assert status==200 and access not in str(headers) and data==b"{}"
    cookie=headers["Set-Cookie"].split(";",1)[0]
    assert "HttpOnly; Secure; SameSite=Strict" in headers["Set-Cookie"]
    assert request("/session","POST",{"code":access},origin_header="https://else.invalid")[0]==404
    assert request("/index.html",authenticated=True)[0]==200
    js=request("/verify.js",authenticated=True)
    assert js[0]==200 and "blob:" in js[1]["Content-Security-Policy"] and b"credentials:'same-origin'" in js[2]
    pq=app.files["runtime/pq.js"]
    assert request("/runtime/pq.js?sha256="+pq,authenticated=True)[1]["Cache-Control"].find("immutable")>=0
    assert request("/runtime/pq.js?sha256="+"1"*64,authenticated=True)[0]==404
    assert request("/ipfs/"+x+"?format=raw",authenticated=True)[0]==200
    assert request("/feed/"+p["room"],authenticated=True)[0]==200
    pol=dict(keys={"ml-dsa-65":"fixture-a","slh-dsa-sha2-128f":"fixture-b"},threshold=2,version=1)
    acct="wallet-"+g.sha(g.canon(pol))[:40]
    sig={name:base64.b64encode(b"X"*n).decode() for name,n in (("ml-dsa-65",3309),("slh-dsa-sha2-128f",17088))}
    base=dict(protocol=1,chain_id=h1["chain"],policy_version=1,nonce=0,valid_until=20)
    grant=dict(body=dict(base,kind="sponsor_account",actor="sponsor",payload=dict(account=acct,policy=pol,amount=amount,fee=14)),proof=sig)
    tx=dict(body=dict(base,kind="transfer",actor=acct,payload=dict(to="alice",amount=7,fee=9)),signatures=sig,proof={},approvals={})
    assert request("/operations/pay","POST",tx,authenticated=True)[0]==404
    for wrong in (dict(amount=25 if amount==100 else 100),dict(fee=9)):
        bad=dict(grant,body=dict(grant["body"],payload=dict(grant["body"]["payload"],**wrong)))
        assert request("/operations/grant","POST",bad,authenticated=True)[0]==404
        assert not (mail/"grant-request.json").exists()
    st,_,r=request("/operations/grant","POST",grant,authenticated=True)
    id=g.sha(g.canon(grant)); assert st==200 and json.loads(r)=={"id":id,"status":"Pending"}
    path=mail/"grant-request.json"; original=path.read_bytes(); assert g.parse(original)==dict(grant,id=id)
    assert request("/operations/grant","POST",grant,authenticated=True)[2]==r and path.read_bytes()==original
    other=dict(grant,body=dict(grant["body"],nonce=1))
    assert request("/operations/grant","POST",other,authenticated=True)[0]==409
    put(mail/"status"/(id+".json"),{"id":id,"status":"Finalized","nativeTxId":"strip-controller-internal-value"})
    assert request("/operations/status/"+id,authenticated=True)[2]==g.canon({"id":id,"status":"Finalized"})
    assert request("/operations/pay","POST",dict(tx,body=dict(tx["body"],payload={"to":"alice","amount":9,"fee":9})),authenticated=True)[0]==404
    st,_,r=request("/operations/pay","POST",tx,authenticated=True)
    tid=g.sha(g.canon(tx));assert st==200 and json.loads(r)=={"id":tid,"status":"Pending"}
    assert (mail/"payment.wire.json").read_bytes()==g.canon(tx)
    assert request("/operations/pay","POST",tx,authenticated=True)[2]==r
    put(mail/"status"/(tid+".json"),{"id":tid,"status":"Finalized"})
    assert request("/operations/status/"+tid,authenticated=True)[2]==g.canon({"id":tid,"status":"Finalized"})
    assert request("/operations/status/"+"8"*64,authenticated=True)[0]==404
    publish(dict(info,fresh=True,witnessIssuedAt=now-100,witnessValidUntil=now-1))
    assert request("/feed/"+p["room"],authenticated=True)[0]==404
    assert request("/operations/pay","POST",tx,authenticated=True)[0]==404
    c["expires"]=now-1
    assert request("/index.html",authenticated=True)[0]==404
    sock.shutdown();sock.server_close()
    assert sock.fileno()==-1
print("PASS: deterministic renderer; private TLS/owner session; exact fresh feed/CID; scoped WebKit CSP; digest cache; grant/payment idempotency; plan and stale guards; no status leakage.")

