"""Private signer-free Community TEST gateway. Imports stdlib only; no implicit serving."""
import argparse, base64, hashlib, hmac, http.cookies, json, math, mimetypes, os, re
import secrets, socket, ssl, stat, tempfile, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

GENESIS="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
CHAIN2="4574b6d480538fbf0c32ac081fafd19ca4863600a737bb69097464de3b7e621c1e91e6bc8421cd56147b456888ddbfef:d450b50634d8447d70f2ad718d810b8d3ffc6106fd0154c322e7675e0b75cebaa887fd5506a93419829245b7a58fcb52"
H=re.compile(r"[0-9a-f]{64}")
ID_CHAIN=re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
CID=re.compile(r"bafkrei[a-z2-7]{52}")
ACCOUNT=re.compile(r"wallet-[0-9a-f]{40}")
FAMILY={"ml-dsa-65","slh-dsa-sha2-128f"}
SLOTS={"grant":"grant-request.json","pay":"payment.wire.json"}
BORING={"index.html","fr.html","verify.js","local.mjs","entrance.mjs","journey.mjs","wallet.mjs"}
BLOB_CSP="default-src 'none'; script-src 'self' blob: 'wasm-unsafe-eval'; connect-src 'self'; object-src 'none'"
ENTRY_CSP="default-src 'none'; script-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
PINS={
"index.html":"47a6b055c6a549664ced334bc314a9a0d113d6857eb0fa234f615dd162f91ce1",
"fr.html":"1e1a38f61d1389d4ae74f7385fc8fc4f7514c96da04dcdba0419b592381ac457",
"verify.js":"093631f8e4d9abe28158ff6927984d70e5e408fa57bf98284ce6b6988891bf19",
"local.mjs":"cecf06e5b915529adbe65e4e1a9722500c87b7f60ef92dcc3e4808eece4e8b0d",
"entrance.mjs":"c6c5072aad92a0603fc320732f7313ae821063a841193990c42738ea8328be1d",
"journey.mjs":"7b974d3b788b7ecf77a47b2403c6e4922fd9f95051c7c0008a6651670d65697f",
"wallet.mjs":"f67d5e3fc070f584d31e4501e23b825fc4525e517a2c1e957b2cc31017352e47",
}
PAGE=b"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Community TEST</title><main><h1>Private Community TEST / TEST communautaire prive</h1><p>Open the private wallet / Ouvrir le portefeuille prive</p><label>Access code / Code d'acces <input id="code" autocomplete="off" type="password"></label><button id="open">Open / Ouvrir</button><p id="status" role="status"></p><script src="/entry.js"></script></main>"""
ENTRY=b"""'use strict';
const box=document.getElementById('code'), note=document.getElementById('status');
const lang=location.pathname==='/start/fr'?'fr':'en';
const code=location.hash.slice(1);
history.replaceState(null,'',location.pathname);
async function open(secret){box.value=''; if(!/^[A-Za-z0-9_-]{43}$/.test(secret))return;
 try{const r=await fetch('/session',{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',body:JSON.stringify({code:secret})});
 if(!r.ok) throw Error(); location.replace(lang==='fr'?'/fr.html':'/index.html');}
 catch {note.textContent=lang==='fr'?'Acces indisponible.':'Access unavailable.';}
}
document.getElementById('open').onclick=()=>open(box.value.trim());
if(code) open(code);"""
MSG="""function validOperation(o){return o && /^[0-9a-f]{64}$/.test(o.id) &&
    ['Pending','Finalized','Rejected','Unknown'].includes(o.status)}
  async function browserOperation(kind,body){
    const r=await fetch('/operations/'+kind,{method:'POST',credentials:'same-origin',cache:'no-store',
      redirect:'error',headers:{'Content-Type':'application/json'},body})
    if(!r.ok)throw Error('Operation unavailable')
    const o=await r.json()
    if(!validOperation(o))throw Error('Operation unavailable')
    return o
  }
  async function grantBrowser(proof){
    let o=await browserOperation('grant',JSON.stringify(proof))
    while(o.status==='Pending'||o.status==='Unknown'){
      await new Promise(resolve=>setTimeout(resolve,1250))
      const r=await fetch('/operations/status/'+o.id,{credentials:'same-origin',cache:'no-store',redirect:'error'})
      if(!r.ok)throw Error('Operation unavailable')
      const got=await r.json()
      if(!validOperation(got)||got.id!==o.id)throw Error('Operation unavailable')
      o=got
    }
    if(o.status!=='Finalized')throw Error('Grant unavailable')
    // Refresh and independently verify the native grant using the stock wrapped reader.
  }
  async function payBrowser(wire){
    const o=await browserOperation('pay',wire)
    if(o.id!==await sha(new TextEncoder().encode(wire)))throw Error('Unknown payment')
    // The caller has already retained the transaction ID; never resend automatically.
  }
  """

def require(ok): 
    if not ok: raise ValueError("invalid private TEST configuration or request")
def canon(o): return json.dumps(o,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")
def sha(b): return hashlib.sha256(b).hexdigest()
def parse(b):
    def keys(pairs):
        d={}
        for k,v in pairs:
            require(k not in d)
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=keys,parse_constant=lambda x:require(False))
def full(r,s): return type(s) is str and bool(r.fullmatch(s))
def integer(x): return type(x) is int
def signatures(values):
    if type(values) is not dict or set(values)!=FAMILY: return False
    try:
        return all(type(values[k]) is str and len(base64.b64decode(values[k],validate=True))==n
                   for k,n in (("ml-dsa-65",3309),("slh-dsa-sha2-128f",17088)))
    except ValueError: return False
def digest_bytes(path):
    require(path.is_file() and not path.is_symlink())
    return path.read_bytes()
def absolute_origin(s):
    u=urlsplit(s)
    require(u.scheme=="https" and u.hostname and not u.username and not u.password and not u.path
            and not u.query and not u.fragment and s=="https://"+u.netloc and len(u.netloc)<=253)
    require(re.fullmatch(r"[a-zA-Z0-9.\-]+(?::[0-9]{1,5})?",u.netloc))
    return s

def profile(d,disposable=False):
    base={"origin","room","readerPins","walletFloor","genesisSha256","sponsorTTLBlocks","recipient"}
    require(set(d)==base or (disposable and set(d)==base|{"starterGrantTEST"}
        and integer(d["starterGrantTEST"]) and d["starterGrantTEST"]==25
        and d["genesisSha256"]!=GENESIS))
    absolute_origin(d["origin"])
    require(full(H,d["room"]) and full(H,d["genesisSha256"]) and (disposable or d["genesisSha256"]==GENESIS))
    r,f=d["readerPins"],d["walletFloor"]
    require(set(r)=={"chain","pin","height","head","tip","cid"})
    require(set(f) in ({"chain","height","head","tip"},{"chain","pin","height","head","tip","cid"}))
    require(r["height"]==1 and f["height"]==2 and r["chain"]==f["chain"]
       and full(ID_CHAIN,r["chain"]) and full(ID_CHAIN,r["tip"]) and full(ID_CHAIN,f["tip"])
       and r["tip"]!=f["tip"] and (disposable or f["tip"]==CHAIN2)
       and full(ID_CHAIN,r["pin"]) and full(H,r["head"]) and full(H,f["head"]) and full(CID,r["cid"]))
    require("pin" not in f or f["pin"]==r["pin"])
    require("cid" not in f or f["cid"]==r["cid"])
    require(integer(d["sponsorTTLBlocks"]) and d["sponsorTTLBlocks"]>0 and d["recipient"]=="alice")
    return d

def replace(s,find,repl):
    require(s.count(find)==1)
    return s.replace(find,repl)

def render(closed,modules,d,out,disposable=False,*,disposable_stale_retry=False,disposable_cid_cache=False):
    require(not (disposable_stale_retry or disposable_cid_cache) or (disposable is True and d.get('starterGrantTEST')==25 and d.get('genesisSha256')!=GENESIS))
    profile(d,disposable)
    require(not out.exists())
    names={n:digest_bytes((modules if n in ("wallet.mjs","journey.mjs","entrance.mjs") else closed)/n) for n in BORING}
    require(all(sha(names[n])==PINS[n] for n in BORING))
    js=names["verify.js"].decode()
    inv,_=json.JSONDecoder().raw_decode(js.split("const INVENTORY = ",1)[1])
    require(len(inv)==15)
    runtime={}
    for rel,(n,pin) in inv.items():
        require(re.fullmatch(r"[A-Za-z0-9_./-]+",rel) and all(v not in ("",".","..") for v in rel.split("/")))
        b=digest_bytes(closed/"runtime"/rel)
        require(len(b)==n and sha(b)==pin)
        runtime["runtime/"+rel]=b
    p=dict(mode="certified-history",readMode="private-single-test",origins=[d["origin"]],room=d["room"],
           pins=d["readerPins"],floor=d["walletFloor"],privateRecipient=d["recipient"],funding={"ttlBlocks":d["sponsorTTLBlocks"]})
    if "starterGrantTEST" in d: p["funding"]["starterGrantTEST"]=d["starterGrantTEST"]
    js=replace(js,'const PROFILE = null','const PROFILE = '+canon(p).decode())
    js=replace(js,'PROFILE.origins.length>=2&&PROFILE.origins.length<=4','PROFILE.origins.length===1')
    js=replace(js,"credentials:'omit'","credentials:'same-origin'")
    js=replace(js,"  import('./entrance.mjs').then(({mount})=>{",MSG+"import('./entrance.mjs').then(({mount})=>{")
    js=replace(js,"PROFILE,recover,payment,null)",'''({...PROFILE,wallet:'visitor-disposable-1',
      pins:{...PROFILE.pins,...PROFILE.floor}}),recover,payment,{
      chain:PROFILE.floor.chain,head:PROFILE.floor.head,funding:PROFILE.funding,
      privateRecipient:PROFILE.privateRecipient,grant:grantBrowser,submit:payBrowser})''')
    js=replace(js,"    const res=await fetch(new URL('runtime/'+path,base),request(signal))",
       """    const pinned=new URL('runtime/'+path,base)
    pinned.searchParams.set('sha256',pin)
    const res=await fetch(pinned,{...request(signal),cache:'force-cache'})""")
    def sri(b): return "sha384-"+base64.b64encode(hashlib.sha384(b).digest()).decode()
    if disposable_cid_cache:
        # Only immutable, re-hashed CIDs; fetch the current feed no-store on every read.
        js=replace(js,"const res=await fetch(origin+path,request(deadline))",
                   "const res=await fetch(origin+path,path.startsWith('/ipfs/') ? "
                   "{...request(deadline),cache:'force-cache'} : request(deadline))")
    output=dict(names,**runtime)
    output["verify.js"]=js.encode()
    if "starterGrantTEST" in d:
        # Transform the authenticated inputs only for the reviewed disposable offer.
        # No browser-supplied amount: only these manifest-pinned bytes can sign 25.
        wallet=names["wallet.mjs"].decode()
        wallet=replace(wallet,"state.sponsorBalance >= 114","state.sponsorBalance >= 39")
        wallet=replace(wallet,"valid_until: state.height + ttlBlocks, payload: {account, policy, amount: 100, fee: 14}",
            "valid_until: state.height + ttlBlocks, payload: {account, policy, amount: 25, fee: 14}")
        journey=names["journey.mjs"].decode()
        journey=replace(journey,"Request 100 valueless TEST","Request 25 valueless TEST")
        journey=replace(journey,"Demandez 100 TEST","Demandez 25 TEST")
        journey=replace(journey,"body.payload.amount === 100",
            "(body.payload.amount === 100 || body.payload.amount === 25)")
        output["wallet.mjs"]=wallet.encode()
        output["journey.mjs"]=journey.encode()
    if disposable_stale_retry:
        # Fixture-only opt-in. A remote failure cannot release a browser hold.
        entrance=output["entrance.mjs"].decode()
        old="""    const s=certifiedState(await read(),profile.pins,identity.account)
    requireThat(!s.owner && (visitor || bindings.roster?.[s.sponsorNonce]===identity.account))
    const key='test-grant-v1:'+chain+':'+identity.account
    await navigator.locks.request(key,async()=>{
      requireThat(localStorage.getItem(key)===null)
      const secret=await reauthenticate()
      try {
        localStorage.setItem(key,'hold')
        requireThat(localStorage.getItem(key)==='hold')"""
        new="""    requireThat(visitor)
    const account=identity.account
    const key='test-grant-v1:'+chain+':'+account
    await navigator.locks.request(key,async()=>{
      requireThat(identity?.account===account)
      const s=certifiedState(await read(),profile.pins,account)
      const prior=localStorage.getItem(key)
      requireThat(!s.owner && Number.isSafeInteger(s.sponsorNonce) &&
        (prior===null || (/^nonce:(0|[1-9][0-9]*)$/.test(prior) &&
          Number.isSafeInteger(Number(prior.slice(6))) && s.sponsorNonce>Number(prior.slice(6)))))
      const secret=await reauthenticate()
      try {
        const marker='nonce:'+s.sponsorNonce
        localStorage.setItem(key,marker)
        requireThat(localStorage.getItem(key)===marker)"""
        entrance=replace(entrance,old,new)
        entrance=replace(entrance,"  const refresh=async()=>{", """  let grantReady=null
  const grantStatus=add(get,'p')
  grantStatus.setAttribute('aria-live','polite')
  grantStatus.setAttribute('aria-atomic','true')
  grantStatus.setAttribute('data-grant-status','')
  const waitingGrant=()=>t(
    'Waiting for verified funding. Refresh certified blocks before requesting again.',
    'En attente du financement vérifié. Actualisez les blocs certifiés avant de refaire la demande.')
  function showGrantState(s) {
    const marker=localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)
    const nonce=marker && /^nonce:(0|[1-9][0-9]*)$/.test(marker) ? Number(marker.slice(6)) : NaN
    const advanced=Number.isSafeInteger(nonce) && s.sponsorNonce>nonce
    grantReady=!s.owner && (marker===null || advanced)
    grantStatus.textContent=s.owner ? t('Funding verified.','Financement vérifié.')
      : marker===null ? '' : advanced
      ? t('Ready to request TEST again. No request was sent automatically.',
          'Vous pouvez redemander des TEST. Aucune demande n’a été envoyée automatiquement.')
      : waitingGrant()
  }
  const refresh=async()=>{
    grantReady=null
    if (identity && localStorage.getItem('test-grant-v1:'+chain+':'+identity.account)!==null)
      grantStatus.textContent=waitingGrant()""")
        entrance=replace(entrance,"    if (identity) display(certifiedState(h,profile.pins,identity.account))", """    if (identity) {
      const state=certifiedState(h,profile.pins,identity.account)
      display(state)
      showGrantState(state)
    }""")
        entrance=replace(entrance,"    display(s)\n    note.textContent=s.owner", """    display(s)
    showGrantState(s)
    note.textContent=s.owner""")
        entrance=replace(entrance,"        requireThat(localStorage.getItem(key)===marker)", """        requireThat(localStorage.getItem(key)===marker)
        grantReady=null
        grantStatus.textContent=waitingGrant()""")
        entrance=replace(entrance,"    grant.disabled=prepare.disabled=!identity || uncertain", """    prepare.disabled=!identity || uncertain
    grant.disabled=!identity || uncertain || grantReady!==true""")
        entrance=replace(entrance,"  function clearWallet() {\n    draft=null", """  function clearWallet() {
    grantReady=null
    grantStatus.textContent=''
    draft=null""")
        output["entrance.mjs"]=entrance.encode()
    output["local.mjs"]=replace(names["local.mjs"].decode(),"credentials: 'omit'","credentials: 'same-origin'").encode()
    for n in ("index.html","fr.html"): output[n]=replace(names[n].decode(),sri(names["verify.js"]),sri(output["verify.js"])).encode()
    out.mkdir(mode=0o700)
    for n,data in output.items():
        dst=out/n
        dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        dst.write_bytes(data)
    manifest=dict(schema="omega-private-field-public-1",profile=d,files={n:sha(data) for n,data in output.items()})
    (out/"build.json").write_bytes(canon(manifest))
    return sha(canon(manifest))

def folder(p,private=False):
    require(p.is_absolute() and p.is_dir() and p.resolve()==p)
    if private: require(stat.S_IMODE(p.stat().st_mode)&0o077==0)
    return p
def safe_read(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and 0<st.st_size<=cap)
        with os.fdopen(fd,"rb",closefd=False) as f: data=f.read(cap+1)
        require(len(data)==st.st_size)
        return data
    finally: os.close(fd)
def durable_write(path,data):
    # First accepted operation wins. Exact-byte replay reuses the existing immutable input.
    fd,name=tempfile.mkstemp(prefix=".pending-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        try:
            os.link(name,path,follow_symlinks=False)
            dr=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try: os.fsync(dr)
            finally: os.close(dr)
        except FileExistsError:
            if not hmac.compare_digest(safe_read(path,131072),data): return False
        return True
    finally: os.unlink(name)

class App:
    def __init__(self,c,disposable=False):
        require(set(c)=={"scope","accessDigest","cookieKey","expires","build","buildSha256","proofs","mailbox"})
        require(full(H,c["accessDigest"]) and full(H,c["cookieKey"]) and full(H,c["buildSha256"])
           and full(H,c["scope"]) and integer(c["expires"]) and c["expires"]>time.time())
        self.c=c
        self.build=folder(Path(c["build"]))
        self.proofs=folder(Path(c["proofs"]))
        self.mailbox=folder(Path(c["mailbox"]),True)
        self.status_dir=folder(self.mailbox/"status",True)
        self.snapshots=folder(self.proofs/"snapshots")
        require(not any(a==b or a in b.parents for a in (self.mailbox,self.build,self.proofs) for b in (self.mailbox,self.build,self.proofs) if a is not b))
        raw=safe_read(self.build/"build.json",16384)
        require(hmac.compare_digest(sha(raw),c["buildSha256"]))
        manifest=parse(raw)
        require(manifest["schema"]=="omega-private-field-public-1")
        self.p=profile(manifest["profile"],disposable)
        self.files=manifest["files"]
        require(set(n for n in self.files if not n.startswith("runtime/"))==BORING)
        require(all(full(H,x) for x in self.files.values()) and len(self.files)==22)
        self.origin=self.p["origin"]
        self.host=urlsplit(self.origin).netloc
        self.tag=hmac.new(bytes.fromhex(c["cookieKey"]),canon([c["scope"],self.origin,c["expires"]]),hashlib.sha256).hexdigest()
    def active(self): return time.time()<self.c["expires"]
    def snapshot(self):
        # The trusted controller promotes only independently verified snapshots.
        # Neither a browser nor the gateway can promote a snapshot.
        active=parse(safe_read(self.proofs/"current.json",1024))
        require(set(active)=={"snapshot"} and full(H,active["snapshot"]))
        out=folder(self.snapshots/active["snapshot"])
        raw_manifest=safe_read(out/"SHA256SUMS",131072)
        require(hmac.compare_digest(sha(raw_manifest),active["snapshot"]))
        index={}
        for row in raw_manifest.decode("ascii").splitlines():
            digest,name=row.split("  ",1)
            require(full(H,digest) and name not in index and
                    (name in ("pins.json","feed.json") or (name.startswith("objects/") and full(CID,name[8:]))))
            index[name]=digest
        pin_bytes=safe_read(out/"pins.json",16384)
        require(hmac.compare_digest(sha(pin_bytes),index["pins.json"]))
        info=parse(pin_bytes)
        require(info["readerPins"]==self.p["readerPins"] and info["walletFloor"]["height"]==2
                and info["walletFloor"]["chain"]==self.p["walletFloor"]["chain"]
                and info["walletFloor"]["tip"]==self.p["walletFloor"]["tip"]
                and integer(info["height"]) and info["height"]>=2 and info["fresh"] is True
                and integer(info["witnessIssuedAt"]) and integer(info["witnessValidUntil"])
                and info["witnessIssuedAt"]<=time.time()<info["witnessValidUntil"])
        return out,info["height"],index
    def status(self,id):
        try: raw=parse(safe_read(self.status_dir/(id+".json"),2048))
        except FileNotFoundError: return {"id":id,"status":"Pending"}
        require(type(raw) is dict and raw.get("id")==id and raw.get("status") in ("Pending","Finalized","Rejected","Unknown"))
        return {"id":id,"status":raw["status"]}
    def operation(self,kind,wire):
        self.snapshot()
        value=parse(wire)
        b=value["body"]
        require(set(b)=={"protocol","chain_id","policy_version","kind","actor","nonce","valid_until","payload"}
          and b["protocol"]==1 and b["policy_version"]==1 and b["chain_id"]==self.p["readerPins"]["chain"]
          and integer(b["nonce"]) and b["nonce"]>=0 and integer(b["valid_until"]))
        p=b["payload"]
        if kind=="grant":
            require(set(value)=={"body","proof"} and b["kind"]=="sponsor_account" and b["actor"]=="sponsor"
                and set(p)=={"account","amount","fee","policy"} and integer(p["amount"]) and p["amount"]==self.p.get("starterGrantTEST",100)
                and integer(p["fee"]) and p["fee"]==14
                and full(ACCOUNT,p["account"]) and signatures(value["proof"])
                and set(p["policy"])=={"keys","version","threshold"} and set(p["policy"]["keys"])==FAMILY
                and p["policy"]["threshold"]==2 and p["policy"]["version"]==1
                and p["account"]=="wallet-"+sha(canon(p["policy"]))[:40])
            id=sha(canon(value))
            staged=canon(dict(value,id=id))
        else:
            require(set(value)=={"body","signatures","proof","approvals"} and value["proof"]==value["approvals"]=={}
               and signatures(value["signatures"]) and b["kind"]=="transfer" and full(ACCOUNT,b["actor"])
               and p=={"to":self.p["recipient"],"amount":7,"fee":9} and canon(value)==wire)
            # If an acknowledged grant exists, the same wallet alone may occupy the payment slot.
            g=parse(safe_read(self.mailbox/SLOTS["grant"],131072))
            require(g["body"]["payload"]["account"]==b["actor"] and self.status(g["id"])["status"]=="Finalized")
            id=sha(wire);staged=wire
        if not durable_write(self.mailbox/SLOTS[kind],staged): return None
        return self.status(id)
    def known(self,id):
        for kind,slot in SLOTS.items():
            try: raw=safe_read(self.mailbox/slot,131072)
            except FileNotFoundError: continue
            if hmac.compare_digest(parse(raw)["id"] if kind=="grant" else sha(raw),id): return True
        return False
    
def handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.0"
        def setup(self):
            super().setup()
            self.connection.settimeout(15)
        def log_message(self,*args): pass
        def respond(self,status,body=b"",mime="application/json",headers=None):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Cache-Control",(headers or {}).get("Cache-Control","no-store"))
            for k,v in (headers or {}).items():
                if k!="Cache-Control": self.send_header(k,v)
            self.end_headers()
            self.close_connection=True
            if self.command!="HEAD" and body: self.wfile.write(body)
        def allowed(self):
            return app.active() and self.headers.get_all("Host")==[app.host]
        def session(self):
            try:
                cookies=http.cookies.SimpleCookie(self.headers.get("Cookie",""))
                return hmac.compare_digest(cookies["omega_private"].value,app.tag)
            except (KeyError,http.cookies.CookieError): return False
        def file(self,rel,query):
            pin=app.files.get(rel)
            if pin is None: return self.respond(404)
            runtime=rel.startswith("runtime/")
            if query and (not runtime or query!="sha256="+pin): return self.respond(404)
            b=safe_read(app.build/rel,25*1024*1024)
            require(sha(b)==pin)
            mime=("text/javascript; charset=utf-8" if rel.endswith((".js",".mjs")) else
                  "application/wasm" if rel.endswith(".wasm") else
                  "text/html; charset=utf-8" if rel.endswith(".html") else
                  mimetypes.guess_type(rel)[0] or "application/octet-stream")
            hs={}
            if query: hs["Cache-Control"]="private, max-age=31536000, immutable"
            if rel in ("verify.js","local.mjs"): hs["Content-Security-Policy"]=BLOB_CSP
            return self.respond(200,b,mime,hs)
        def do_GET(self):
            try:
                if not self.allowed(): return self.respond(404)
                # No query, file listing or path traversal, ever. Requests are never logged.
                u=urlsplit(self.path)
                require(not u.netloc and not u.scheme and not u.fragment and "%" not in u.path and not self.path.startswith("//"))
                if u.path in ("/start","/start/fr") and not u.query: return self.respond(200,PAGE,"text/html; charset=utf-8",{"Content-Security-Policy":ENTRY_CSP})
                if u.path=="/entry.js" and not u.query: return self.respond(200,ENTRY,"text/javascript; charset=utf-8")
                if not self.session(): return self.respond(404)
                path=u.path
                if path=="/feed/"+app.p["room"] and not u.query:
                    out,height,index=app.snapshot()
                    b=safe_read(out/"feed.json",16384)
                    require(hmac.compare_digest(sha(b),index["feed.json"]))
                    f=parse(b)
                    require(f["schema"]=="node-native-feed-2" and len(f["entries"])==1 and
                            f["entries"][0]["chain"]==app.p["readerPins"]["chain"] and f["entries"][0]["height"]==height)
                    return self.respond(200,b)
                if path.startswith("/ipfs/") and u.query=="format=raw":
                    cid=path[6:];require(full(CID,cid))
                    out,_,index=app.snapshot()
                    b=safe_read(folder(out/"objects")/cid,1048576)
                    require(hmac.compare_digest(sha(b),index["objects/"+cid]))
                    rawcid="b"+base64.b32encode(b"\x01\x55\x12\x20"+hashlib.sha256(b).digest()).decode().lower().rstrip("=")
                    require(hmac.compare_digest(rawcid,cid))
                    return self.respond(200,b,"application/octet-stream")
                if path.startswith("/operations/status/") and not u.query:
                    id=path.split("/")[-1]
                    if not full(H,id) or not app.known(id): return self.respond(404)
                    return self.respond(200,canon(app.status(id)))
                return self.file(path.removeprefix("/"),u.query)
            except (OSError,ValueError,TypeError,KeyError,IndexError,RecursionError,OverflowError): return self.respond(404)
        do_HEAD=do_GET
        def do_POST(self):
            try:
                if not self.allowed() or self.headers.get_all("Origin")!=[app.origin]: return self.respond(404)
                if self.path not in ("/session","/operations/grant","/operations/pay"): return self.respond(404)
                if self.path!="/session" and not self.session(): return self.respond(404)
                vals=self.headers.get_all("Content-Length")
                require(self.headers.get("Transfer-Encoding") is None and len(vals or ())==1 and re.fullmatch(r"[0-9]{1,6}",vals[0]))
                n=int(vals[0]); require(0<n<=(256 if self.path=="/session" else 131072))
                b=self.rfile.read(n);require(len(b)==n and app.active())
                if self.path=="/session":
                    p=parse(b); require(set(p)=={"code"} and re.fullmatch(r"[A-Za-z0-9_-]{43}",p["code"]))
                    if not hmac.compare_digest(sha(p["code"].encode("ascii")),app.c["accessDigest"]): return self.respond(404)
                    app.snapshot()
                    age=max(0,math.floor(app.c["expires"]-time.time()))
                    return self.respond(200,b"{}",headers={"Set-Cookie":"omega_private="+app.tag+"; Path=/; Max-Age="+str(age)+"; HttpOnly; Secure; SameSite=Strict"})
                result=app.operation(self.path.rsplit("/",1)[1],b)
                return self.respond(200,canon(result)) if result else self.respond(409)
            except (OSError,ValueError,TypeError,KeyError,IndexError,RecursionError,OverflowError): return self.respond(404)
    return Handler

class EdgeServer(ThreadingHTTPServer):
    def __init__(self,address,request_handler,tls):
        self.tls=tls
        super().__init__(address,request_handler)
    def process_request_thread(self,request,address):
        # Keep TLS negotiation out of the accept loop. Header reads use a socket deadline.
        try:
            request.settimeout(12)
            secured=self.tls.wrap_socket(request,server_side=True)
        except (OSError, ssl.SSLError):
            request.close()
            return
        super().process_request_thread(secured,address)

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest="mode",required=True)
    r=sub.add_parser("render")
    for key in ["closed","modules","profile","out"]: r.add_argument("--"+key,required=True,type=Path)
    s=sub.add_parser("serve")
    for key in ["config","cert","key"]: s.add_argument("--"+key,required=True,type=Path)
    s.add_argument("--bind",required=True); s.add_argument("--port",type=int,required=True)
    s.add_argument("--authorized-private-test",action="store_true",required=True)
    a=p.parse_args()
    if a.mode=="render":
        print(render(a.closed,a.modules,parse(safe_read(a.profile,16384)),a.out))
        return
    require(stat.S_IMODE(a.config.stat().st_mode)&0o077==0)
    app=App(parse(safe_read(a.config,16384)))
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.minimum_version=ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(a.cert,a.key)
    srv=EdgeServer((a.bind,a.port),handler(app),tls)
    srv.timeout=.5
    try:
        while app.active(): srv.handle_request()
    finally: srv.server_close()
if __name__=="__main__":
    try: main()
    except Exception: raise SystemExit("Private TEST configuration or local service unavailable.")

