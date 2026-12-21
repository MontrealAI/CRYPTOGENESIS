"""Inactive, one-unlock, local-owner TEST courier. No network entrypoints."""
import argparse, ast, getpass, hashlib, json, os, re, runpy, signal, stat, sys, time, warnings
from pathlib import Path

H=lambda x:hashlib.sha256(x).hexdigest()
RT="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
GEN="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
H2="4574b6d480538fbf0c32ac081fafd19ca4863600a737bb69097464de3b7e621c1e91e6bc8421cd56147b456888ddbfef:d450b50634d8447d70f2ad718d810b8d3ffc6106fd0154c322e7675e0b75cebaa887fd5506a93419829245b7a58fcb52"
UNLOCK_SHA="1acf915e613b15fb5e6c20e57bf39245abe77c9aa08e6e6e799d35fa2639d2f6"
CHECKPOINT_SHA="2ea181214399beb7496a159ebdfaf75574efa32207e179f563478b9fd30380c1"
DEPS={
    "operator_vault_binding.py":"82d7a0b0554249a2576baaccb2609811df6d51d2b7f8f81af8a659de78caca8f",
    "operator_grant_courier.py":"5fb8682f0b4259a0a170564e1fe9bb143aae1d73f7b23fc387eeab7c55896958",
    "operator_sponsor_handoff.py":"d27688a778f365ffebcf5b104d1255d1499374d86f8c9ed8c8369748febaf558",
    "trial_grants.py":"e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b",
    "adapter.py":"4036b56c839a7b803411e5ca89c44b3bcfd0470d66423b42b1fdf8d3b96db0db",
}
WIT=("witness-1","witness-2")
X=re.compile(r"[0-9a-f]{64}")
SCOPE_FIELDS={"schema","run_id","not_before","stop","genesis_sha256","public_profile_sha256",
              "seal1_sha256","seal2_sha256","checkpoint2_sha256","h2_tip","sponsor_scope","sponsor_scope_sha256"}

def check(ok):
    if not ok: raise ValueError("private owner scope stopped")
def hex64(s):return type(s) is str and bool(X.fullmatch(s))
def private(p):
    q=p.lstat();check(p.is_absolute() and p.resolve()==p and stat.S_ISDIR(q.st_mode)
        and q.st_uid==os.geteuid() and stat.S_IMODE(q.st_mode)==0o700)
    return p
def parts(witness_source,checkpoint_source):
    unlock_code=witness_source.read_bytes()
    source=checkpoint_source.read_bytes()
    check(H(unlock_code)==UNLOCK_SHA and H(source)==CHECKPOINT_SHA)
    w={"__name__":"owner_unlock_source","__file__":str(witness_source)}
    exec(compile(unlock_code,str(witness_source),"exec"),w)
    check(tuple(w["WIT"])==WIT)
    body=[x for x in ast.parse(source).body if isinstance(x,ast.FunctionDef) and x.name=="checkpoint"]
    check(len(body)==1)
    ns={"w":{"WIT":WIT}}
    exec(compile(ast.Module(body=body,type_ignores=[]),str(checkpoint_source),"exec"),ns)
    return w,ns["checkpoint"]

def native(kit):
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    entry=kit/"candidate/service.py"
    old=sys.argv
    try:
        sys.argv=[str(entry),RT,"check","disabled"]
        return runpy.run_path(str(entry),run_name="owner_native_readback")
    finally:
        sys.argv=old

def deps(directory):
    check(directory.is_absolute() and directory.resolve()==directory)
    for path,pin in DEPS.items():
        candidate=directory/path
        check(candidate.is_file() and not candidate.is_symlink() and H(candidate.read_bytes())==pin)
    # Ignore ambient module paths in isolated stock Python and import only measured sources.
    sys.path.insert(0,str(directory))
    try:
        from operator_vault_binding import bind_sponsor
        from operator_grant_courier import operator_package,hold_locally
        from operator_sponsor_handoff import SponsorHandoff
    finally:
        sys.path.pop(0)
    return bind_sponsor,operator_package,hold_locally,SponsorHandoff

def load_private(a,root,name,cap,pin=None):
    p=root/name
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        st=os.fstat(f.fileno())
        check(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and not st.st_mode&0o077 and 0<st.st_size<=cap)
        b=f.read(cap+1)
    check(len(b)==st.st_size and (pin is None or H(b)==pin))
    data=json.loads(b)
    c=a["canonical"](data,max_bytes=cap)
    check(b in (c,c+b"\n"))
    return data

class Window:
    def __init__(self,root,scope):
        self.root=root;self.stop=scope["stop"]
        start=scope["not_before"]
        check(type(self.stop) is int and type(start) is int and start<=time.time()<self.stop)
        self.until=time.monotonic()+self.stop-time.time()
    def active(self):
        return (time.time()<self.stop and time.monotonic()<self.until
            and not os.path.lexists(self.root/"STOP"))
    def need(self): check(self.active())
    def wait(self,name):
        while self.active():
            if os.path.lexists(self.root/name): return
            time.sleep(.3)
        raise TimeoutError("owner scope expired or stopped")

class Owner:
    def __init__(self,a,w,checkpoint,dependencies,root,scope,disposable=False):
        require=check
        require(set(scope)==SCOPE_FIELDS and scope["schema"]=="community-00001-private-witness-owner-v1"
            and all(hex64(scope[k]) for k in ("run_id","genesis_sha256","public_profile_sha256","seal1_sha256",
                    "seal2_sha256","checkpoint2_sha256","sponsor_scope_sha256"))
            and (disposable or scope["genesis_sha256"]==GEN and scope["h2_tip"]==H2))
        self.root=private(root); self.a=a; self.w=w; self.make_checkpoint=checkpoint
        self.s=scope;self.window=Window(root,scope)
        self.bind_sponsor,self.operator_package,self.hold_locally,self.SponsorHandoff=dependencies
        cfg=load_private(a,root,"public-profile.json",262144,scope["public_profile_sha256"])
        require(set(cfg)=={"genesis","chain","policy","pin"} and a["digest"](cfg["genesis"])==scope["genesis_sha256"])
        self.cfg=cfg; self.hist=a["history"];self.crypto=a["c"]
        self.hist.require_dual_family_witnesses(cfg["policy"])
        bank=scope["sponsor_scope"]
        require(bank["chain"]==cfg["chain"] and bank["floor_height"]==2 and bank["floor_tip"]==scope["h2_tip"]
           and bank["sponsor"]=="sponsor" and bank["grants"]==1 and bank["amount"]==100 and bank["registration_fee"]==14
           and H(a["canonical"](bank))==scope["sponsor_scope_sha256"])
        state=a["StandardNativeLedger"](cfg["genesis"],self.crypto)
        self.tip={}
        for height in (1,2):
            seal=load_private(a,root,f"retained-seal-{height}.json",state.round_envelope_budget,scope[f"seal{height}_sha256"])
            state=a["verify_certified"](state,seal)
            require(state.height==height and state.chain_id==cfg["chain"])
            self.tip[height]=state.tip
        retained=load_private(a,root,"retained-checkpoint-2.json",3145728,scope["checkpoint2_sha256"])
        self.anchor,keys=self.hist.authenticate(cfg["policy"],cfg["pin"],retained,
           at_unix=retained["statement"]["issued_at"],minimum_height=2,backend=self.crypto)
        require(self.anchor["height"]==2 and state.tip==scope["h2_tip"] and state.tip==self.anchor["block_id"]
            and self.anchor["state_root"]==state.state_commitment())
        self.hist._observes_history(keys,self.anchor)(state,seal["native_block"])
        sponsor=state.state["accounts"]["sponsor"]
        require(H(a["canonical"](sponsor["policy"]))==bank["sponsor_policy_sha256"] and sponsor["nonce"]==bank["first_nonce"]
            and state.genesis["native_asset"]=={"symbol":"TEST","decimals":0}
            and state.genesis["native_fees"]=={"collector":"fees","transfer":9,"registration":14}
            and sum(row["balance"] for row in state.state["accounts"].values())==10000)
        self.head=state;self.last_seal=seal; self.account=None
        self.signed_grant=None
    def write(self,name,value):
        self.window.need()
        self.w["atomic"](self.root/name,self.a["canonical"](value,max_bytes=3145728)+b"\n")
    def bind(self,unlocked):
        self.window.need()
        check(unlocked["schema"]=="community-00001-ubuntu-wallets/1")
        wallets=unlocked["wallets"]
        # Real enrolled vault accounts/witnesses are nested; expose only a transient
        # sponsor projection to the previously qualified signer closure.
        projection={"wallets":{"sponsor":wallets["accounts"]["sponsor"]}}
        bank=self.s["sponsor_scope"]
        signer=self.bind_sponsor(projection,self.crypto,bank["sponsor_policy_sha256"])
        del projection
        self.keys={}
        for name in WIT:
            keys=self.a["wallet"].validate_wallet(wallets["witnesses"][name],self.crypto)
            policy=self.a["ledger"].make_policy(keys.values())
            check({k:policy[k] for k in ("keys","threshold")}==self.cfg["policy"]["witnesses"][name])
            self.keys[name]=keys
        del wallets,unlocked
        self.handoff=self.SponsorHandoff(self.root/"sponsor-journal",scope=bank,
           expected_scope_sha256=self.s["sponsor_scope_sha256"],verified_view=lambda:self.head,
           tip_at=lambda h:self.tip[h],enqueue_once=self.hold_locally,
           verify_receipt=lambda id:None,sign_sponsor=signer)
    def witness(self,expected=None,request_id=None):
        self.window.need()
        state=self.head
        now=int(time.time())
        if state.height==2: check(now>self.anchor["issued_at"])
        cp,fr=self.make_checkpoint(self.a,self.crypto,self.cfg,state,self.keys,now)
        anchor,keys=self.hist.authenticate(self.cfg["policy"],self.cfg["pin"],cp,at_unix=now,
            minimum_height=state.height,previous=self.anchor,backend=self.crypto)
        check(anchor["height"]==state.height and anchor["block_id"]==state.tip and anchor["state_root"]==state.state_commitment())
        self.hist._observes_history(keys,anchor)(state,self.last_seal["native_block"])
        check(sum(row["balance"] for row in state.state["accounts"].values())==10000)
        self.anchor=anchor
        self.write(f"witnessed-{state.height}.json",dict(schema="community-00001-owner-proof/1",
            run_id=self.s["run_id"],height=state.height,tip=state.tip,txid=expected,request_id=request_id,
            checkpoint=cp,witness_fragments=fr))
        return cp
    def grant(self):
        self.window.wait("grant-request-id.json")
        cid=load_private(self.a,self.root,"grant-request-id.json",4096)
        check(set(cid)=={"run_id","request_id"} and cid["run_id"]==self.s["run_id"] and hex64(cid["request_id"]))
        self.window.wait("grant-request.json")
        self.window.need()
        path=self.root/"signed-grant-response.json"
        result=self.operator_package(self.handoff,self.root/"grant-request.json",cid["request_id"],path)
        self.window.need()
        out=load_private(self.a,self.root,"signed-grant-response.json",262144)
        check(out["request_id"]==cid["request_id"] and result["id"]==out["txid"])
        self.signed_grant=out["envelope"]
        self.account=out["envelope"]["body"]["payload"]["account"]
        return out["txid"]
    def advance(self,height):
        self.window.wait(f"witness-{height}-request.json")
        r=load_private(self.a,self.root,f"witness-{height}-request.json",8192)
        fields={"run_id","height","before_tip","seal_sha256","txid","request_id"}
        check(set(r)==fields and r["run_id"]==self.s["run_id"] and r["height"]==height and self.head.height==height-1
             and r["before_tip"]==self.head.tip and all(hex64(r[x]) for x in ("seal_sha256","txid","request_id")))
        check(H(self.a["canonical"]({k:v for k,v in r.items() if k!="request_id"}))==r["request_id"])
        self.window.wait(f"seal-{height}.json")
        seal=load_private(self.a,self.root,f"seal-{height}.json",self.head.round_envelope_budget,r["seal_sha256"])
        native=seal["native_block"]; txs=native["body"]["transactions"]
        check(len(native["certificate"])==3 and len(txs)==1 and self.a["transaction_id"](txs[0])==r["txid"])
        if height==3: check(txs[0]==self.signed_grant)
        else:
            pay=txs[0];b=pay["body"]
            check(b["kind"]=="transfer" and b["actor"]==self.account and not pay["approvals"] and not pay["proof"]
               and b["payload"]=={"to":"alice","amount":7,"fee":9})
        after=self.a["verify_certified"](self.head,seal)
        check(after.height==height and after.chain_id==self.cfg["chain"])
        if height==3: check(after.state["accounts"][self.account]["balance"]==100)
        else: check(after.state["accounts"][self.account]["balance"]==84)
        self.window.need()
        self.head=after;self.tip[height]=after.tip;self.last_seal=seal
        return self.witness(r["txid"],r["request_id"])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--owner-session",action="store_true",required=True)
    for x in ("kit","stage","witness-source","checkpoint-source","deps","vault"):
        p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--expected-scope-sha256",required=True)
    opts=p.parse_args()
    os.umask(0o077)
    root=private(opts.stage)
    check(sys.stdin.isatty() and hex64(opts.expected_scope_sha256))
    cgroup=next(x.split(":",2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0:"))
    check((Path("/sys/fs/cgroup")/cgroup.lstrip("/")/"memory.swap.max").read_text().strip()=="0")
    w,checkpoint=parts(opts.witness_source,opts.checkpoint_source)
    a=native(opts.kit)
    scope=load_private(a,root,"scope.json",16384,opts.expected_scope_sha256)
    local=Owner(a,w,checkpoint,deps(opts.deps),root,scope)
    local.write("owner-unlock-claimed.json",{"run_id":scope["run_id"],"stop":scope["stop"]})
    gpg=root/"gpg";gpg.mkdir(mode=0o700)
    local.window.need()
    vp=opts.vault
    check(vp.is_absolute() and vp.resolve()==vp and vp.lstat().st_uid==os.geteuid() and not vp.lstat().st_mode&0o077)
    signal.signal(signal.SIGALRM,lambda *_:local.window.need())
    signal.setitimer(signal.ITIMER_REAL,.25,.25)
    try:
        local.bind(w["unlock"](w["raw"](vp,524288),gpg))
        local.witness()
        print("Local TEST roles verified; checkpoint renewed. Waiting for the exact authorized requests.",flush=True)
        local.grant()
        local.advance(3)
        local.advance(4)
    finally: signal.setitimer(signal.ITIMER_REAL,0)
    del local
    print("Local TEST handoff finished. Relocking.",flush=True)

if __name__=="__main__":
    try: main()
    except (Exception,KeyboardInterrupt):
        print("Local TEST helper stopped. Reconcile the exact staged operations; do not rerun or resubmit.",file=sys.stderr)
        raise SystemExit(1) from None

