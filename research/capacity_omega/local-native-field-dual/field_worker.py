"""Exact installed native TEST role-host campaign. No network/credentials; public relay via SSM.
Role private keys never leave this dedicated machine-local directory.
"""
import argparse,hashlib,json,os,re,sqlite3,time,zipfile,zlib,sys
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy
HOSTS=("v1","v2","v3","v4","checkpoint1","checkpoint2","checkpoint3")
ASSIGN={"v1":("V1","F","Owner"),"v2":("V2","B","Supplier"),"v3":("V3","Buyer","G1"),
        "v4":("V4","Operator","G2"),"checkpoint1":("W1","R1","G3"),
        "checkpoint2":("W2","R2","G4"),"checkpoint3":("W3","R3","R4","Carrier")}
SEATS=("V1","V2","V3","V4");GOV=("G1","G2","G3","G4");WS=("W1","W2","W3")
R=("R1","R2","R3");A=("F","B","Buyer","Supplier",*R);E=("Buyer","Supplier",*R)
WHEEL="cryptogenesis_omega-3.3.3-py3-none-any.whl"
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def digest_bytes(raw):return hashlib.sha256(raw).hexdigest()
def regular(p):
    need(p.is_file() and not p.is_symlink(),"missing regular source/artifact")
    return p.read_bytes()
def put(p,obj,replace=False):
    raw=canonical(obj)+b"\n"
    if p.exists() and not replace:
        need(regular(p)==raw,"immutable artifact differs");return
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    t=p.with_name(p.name+".tmp-"+str(os.getpid()))
    with t.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def get(p):return json.loads(regular(p))
def install(root,source_hash,manifest_hash):
    mraw=regular(root/"source-manifest.json");need(digest_bytes(mraw)==manifest_hash,"source manifest digest")
    m=json.loads(mraw);raw=regular(root/WHEEL);need(digest_bytes(raw)==m["wheel_sha256"]==source_hash,"exact wheel digest")
    site=root/"pkg"
    if not site.exists():
        t=root/"pkg.incoming";need(not t.exists(),"interrupted source installation; preserve")
        t.mkdir(mode=0o700)
        with zipfile.ZipFile(root/WHEEL) as z:
            need(z.testzip() is None,"wheel CRC")
            for n,h in m["package_files"].items():
                p=Path(n);need(not p.is_absolute() and ".." not in p.parts,"wheel member")
                b=z.read(n);need(digest_bytes(b)==h,"wheel source member")
                dest=t/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
        t.rename(site)
    for n,h in m["package_files"].items():need(digest_bytes(regular(site/n))==h,"installed source member")
    return m
def imports(root):
    global canonical,L,P,wallet,history,sdk,wallet_network,StandardNativeLedger,StandardNativeStore,StandardCrypto,NativeHistory
    global LiveRoutes,Peer,leader,verify_certified,SUSTAINED_SEAL_FORMAT,check_packet,publish,page_name,state_head
    sys.path.insert(0,str(root/"pkg"))
    from cryptogenesis import ledger as L,potential_research as P,wallet,history,sdk,wallet_network
    from cryptogenesis.codec import canonical
    from qualification.unified_rules import StandardNativeLedger,StandardNativeStore
    from qualification.unified_network import StandardCrypto,verify_certified,SUSTAINED_SEAL_FORMAT
    from qualification.native_history import NativeHistory
    from qualification.live_admission import LiveRoutes
    from qualification.distributed_peer import Peer,leader,check_packet
    from qualification.checkpoint_sync import publish,page_name,state_head
    need(Path(L.__file__).resolve().is_relative_to(root/"pkg"),"wrong installed interpreter source")
def crypto():
    return StandardCrypto()
def keys(root,n,c):
    need(n in ASSIGN[get(root/"identity.json")["host"]],"role not local")
    return wallet.load_wallet(root/"private"/(n+".json"),c)
def create_role(root,host,run,mode):
    p=root/"identity.json"
    if p.exists():
        need(get(p)==dict(host=host,run=run,mode=mode) and (root/"policies.json").exists(),"partial key creation; preserve")
        return
    priv=root/"private";need(not priv.exists(),"partial key creation; preserve")
    priv.mkdir(mode=0o700);put(p,dict(host=host,run=run,mode=mode))
    c=crypto();pol={}
    for n in ASSIGN[host]:
        k=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS);wallet.save_wallet(priv/(n+".json"),k)
        pol[n]=L.make_policy(k.values())
    put(root/"policies.json",pol)
def draft(root,run,mode):
    pol=get(root/"all-policies.json")
    need(set(pol)==set().union(*map(set,ASSIGN.values())),"complete role roster")
    g=L.make_genesis({n:{"balance":P.OPEN if n=="Owner" else 0,"policy":pol[n]} for n in sorted(P.ROLES)},
        {n:pol[n] for n in SEATS},"Combined isolated TEST "+run+" "+mode,
        pq_only=True,validator_replacement=True,native_rounds=True,sustained_rounds=True,
        native_asset={"symbol":"TEST","decimals":9},native_fees={"collector":"Carrier","transfer":1,"registration":0},
        governors={n:pol[n] for n in GOV})
    g[P.FIELD]=P.policy();l=StandardNativeLedger(g,crypto())
    wp=dict(schema=history.POLICY,chain_id=l.chain_id,version=1,witness_threshold=2,
            witnesses={n:{k:v for k,v in pol[n].items() if k!="version"} for n in WS},
            minimum_height=1,maximum_age_seconds=3600)
    put(root/"profile.json",dict(schema=wallet_network.PROFILE,chain_id=l.chain_id,genesis=g,
        witness_policy=wp,witness_pin=history.policy_digest(wp),minimum_height=1))
def profile(root,run,mode):
    p=get(root/"profile.json");need(p["genesis"]["name"]=="Combined isolated TEST "+run+" "+mode,"other experiment")
    need(wallet_network.inspect_profile(p,wallet_network.profile_pin(p))=="research","not valueless profile")
    local=get(root/"policies.json") if (root/"policies.json").exists() else {}
    for n,v in local.items():
        q=p["genesis"]["validators"].get(n) or p["genesis"]["governors"].get(n) or p["genesis"]["accounts"].get(n,{}).get("policy")
        if q is None:q=dict(p["witness_policy"]["witnesses"][n],version=1)
        need(v==q,"local role not bound")
    return p
def seal_path(root,n):return root/"seals"/f"{n:03d}.json"
def ledger_at(root,p,h):
    H=NativeHistory(p["genesis"],p["chain_id"],lambda n:get(seal_path(root,n)))
    if h:
        H.advance(h,L.block_id(get(seal_path(root,h))["native_block"]["body"]))
    return H.ledger
def height(root):
    p=root/"seals"
    if not p.exists():return 0
    rows=sorted(p.glob("[0-9][0-9][0-9].json"))
    need([int(x.stem) for x in rows]==list(range(1,len(rows)+1)),"seal gap")
    return len(rows)
def phases(mode):
    base=[("activate",None)]
    if mode=="fallback":
        return base+[("reserve","AB"),("earn","AB"),("measure","AB"),("reserve","SEC"),("earn","SEC"),("settle","SEC"),("transfer","Buyer"),("optional-reapproval","ECO"),("reserve","ECO"),("earn","ECO"),("settle","ECO"),("settle","AB")]
    need(mode=="early","unknown mode")
    return base+[("reserve","SEC"),("earn","SEC"),("settle","SEC"),("transfer","Buyer"),("reserve","ECO"),("earn","ECO"),("reserve","AB"),("earn","AB"),("measure","AB"),("settle","AB"),("settle","ECO")]
def intent(l,mode,h,probe=False):
    need(h==l.height+1,"wrong retained predecessor")
    a,r=("reserve","ECO") if probe else phases(mode)[h-1]
    if probe:need(mode=="fallback" and h==9,"probe only exact over-cap new ECO")
    if a=="transfer":return l.transaction("transfer","Supplier",dict(to="Buyer",amount=1500),valid_for=1),()
    d={"activate":lambda:dict(profile=P.PROFILE,book=P.BOOK_SHA),"reserve":lambda:deepcopy(P.BOOK[r]["order"]),
       "earn":lambda:P.delivery(r),"settle":lambda:deepcopy(P.BOOK[r]["receipt"]),"measure":P.measure,
       "optional-reapproval":lambda:P.reapproval_terms(l.state[P.FIELD]["progress"])}[a]()
    roles=(*A,*GOV[:3]) if a=="activate" else A if a in ("reserve","optional-reapproval") else E if a=="earn" else R
    return l.transaction(P.KIND,"Operator",dict(action=a,parent=l.tip,height=h,input=d),valid_for=1),roles
def stage(root,h,probe=False):
    d=root/"stages"/(f"{h:03d}"+("-probe" if probe else ""));d.mkdir(mode=0o700,parents=True,exist_ok=True);return d
def request(root,p,mode,h,probe):
    l=ledger_at(root,p,h-1);b,roles=intent(l,mode,h,probe)
    put(stage(root,h,probe)/"request.json",dict(body=b,roles=list(roles)))
def sign_request(root,p,mode,h,probe):
    st=stage(root,h,probe);doc=get(st/"request.json");l=ledger_at(root,p,h-1);b,roles=intent(l,mode,h,probe)
    need(doc==dict(body=b,roles=list(roles)),"request not independently reconstructed")
    c=crypto();local_names=set((b["actor"],*roles)) & set(ASSIGN[get(root/"identity.json")["host"]])
    # Existing immutable output returned on retry; no re-signing needed.
    if (st/"signatures.json").exists():
        old=get(st/"signatures.json");need(set(old)==local_names,"signature role differs")
        for n,s in old.items():
            pol=l.state["governors"].get(n) or l.state["accounts"][n]["policy"]
            l._authorize(pol,s,L.tx_message(b),l.state["retired_families"],all_keys=True)
        return
    own={n:wallet.sign_message(c,keys(root,n,c),L.tx_message(b)) for n in sorted(local_names)}
    put(st/"signatures.json",own)
def assemble(root,p,mode,h,probe):
    st=stage(root,h,probe);l=ledger_at(root,p,h-1);b,roles=intent(l,mode,h,probe)
    sig=get(st/"all-signatures.json");need(set(sig)=={b["actor"],*roles},"incomplete approval roster")
    tx=L.envelope(b,sig[b["actor"]],approvals={n:sig[n] for n in roles})
    if probe:
        before=state_head(l)
        try:l.prepare_block([tx])
        except L.LedgerError as e:need("optional prospective ceiling" in str(e),"unexpected refusal "+str(e));reason=str(e)
        else:raise RuntimeError("late optional order admitted without fallback")
        need(state_head(l)==before,"negative mutated state")
        put(st/"probe-result.json",{"refused":True,"reason":reason,"head":before});return
    l.prepare_block([tx]);put(st/"transaction.json",tx)
def open_store(root,p,role):
    c=crypto()
    def resolve(policy,retired):
        k=keys(root,role,c)
        need(L.make_policy(k.values())==policy,"native Store signing policy differs")
        return k
    return StandardNativeStore(root/"native",p["genesis"],crypto=c,validator=role,wallet_resolver=resolve)
def phase(root,p,mode,h,role,wait):
    need(role in SEATS,"not validator")
    st=stage(root,h);l=ledger_at(root,p,h-1);tx=get(st/"transaction.json")
    b,roles=intent(l,mode,h);need(tx["body"]==b and set(tx["approvals"])==set(roles),"candidate schedule mismatch")
    body=l.prepare_block([tx]);rules=LiveRoutes(l,governed=True);rules.add(body)
    inbox=get(st/"inbox.json") if (st/"inbox.json").exists() else []
    store=open_store(root,p,role)
    db=sqlite3.connect(st/"private-round.sqlite3",isolation_level=None);db.execute("PRAGMA synchronous=FULL")
    (st/"private-round.sqlite3").chmod(0o600)
    try:
        need(store.ledger.height in (h-1,h),"native store height differs")
        server=SimpleNamespace(wire=b"[]")
        peer=Peer(role,store,db,rules,[body],keys(root,role,l.crypto),server,None,round_wait=wait)
        boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        clock=st/"private-clock.json"
        if clock.exists():
            prev=get(clock)
            need(prev["boot"]==boot and prev["round"]==peer.number,"role boot or round changed; preserve")
            peer.started=prev["started_ns"]/1e9
        else:
            put(clock,dict(boot=boot,round=peer.number,started_ns=int(peer.started*1e9)))
            time.sleep(0.7)  # actual elapsed native leader wait, no fabricated clock
        # Preserve exact native proof algorithm; only authenticated packets are accepted.
        for item in inbox:peer.receive(item)
        peer.consensus();peer.apply();peer.publish()
        if peer.number!=0:raise RuntimeError("field round advanced; preserve exact evidence rather than relabel")
        put(st/"round-packets.json",list(peer.own.values()),replace=True)
        put(st/"status.json",dict(role=role,height=store.ledger.height,round=peer.number,completed=peer.completed,
             proof_count=len(peer.own),tip=store.ledger.tip),replace=True)
    finally:db.close();store.close()
def seal(root,p,mode,h):
    st=stage(root,h);l=ledger_at(root,p,h-1);tx=get(st/"transaction.json")
    b=l.prepare_block([tx]);rules=LiveRoutes(l,governed=True);commitment=rules.add(b)
    packets=get(st/"inbox.json");d={}
    for q in packets:
        check_packet(rules,q,{commitment:b});k=(q["kind"],q["validator"])
        need(k not in d or d[k]==q,"conflicting packet")
        d[k]=q
    who=leader(SEATS,0,h)
    proposal=d["proposal",who]
    def votes(kind):
        result={n:d[(kind,n)]["signatures"] for n in SEATS if (kind,n) in d}
        need(len(result)>=l.quorum,"insufficient native proof "+kind)
        return dict(list(result.items())[:l.quorum])
    phases={k+"s":dict(round=0,phase=k,proposal=commitment,signatures=votes(k)) for k in ("prevote","precommit")}
    block=dict(body=b,certificate=votes("application"))
    cert=dict(format=SUSTAINED_SEAL_FORMAT,anchor=rules.anchor,proposal=proposal,**phases,timeouts=[],
              prior_prevotes=None,native_block=block,candidates=[b],lock_observations=[])
    verified=verify_certified(l,cert);need(verified.height==h,"native seal replay")
    # Exact public transport compactness: candidates[0] duplicates native body;
    # restore it byte-for-byte before native verifier, no protocol alteration.
    compact={k:v for k,v in cert.items() if k!="candidates"}
    put(st/"compact-seal.json",compact)
def install_seal(root,p,h,host):
    st=stage(root,h);raw=get(st/"compact-seal.json")
    seal={**raw,"candidates":[raw["native_block"]["body"]]}
    l=ledger_at(root,p,h-1);advanced=verify_certified(l,seal);need(advanced.height==h,"native seal")
    if host.startswith("v"):
        role=ASSIGN[host][0];store=open_store(root,p,role)
        try:
            if store.ledger.height==h-1:store.commit(seal["native_block"])
            need(state_head(store.ledger)==state_head(advanced),"native store differs on restart")
        finally:store.close()
    put(seal_path(root,h),seal)
    put(st/"installed.json",dict(host=host,head=state_head(advanced),supply=sdk.native_supply(advanced)))
def witness(root,p,h,role):
    l=ledger_at(root,p,h);st=stage(root,h)
    # Coordinator proposes a single public statement; every witness independently
    # replays the exact same native prefix before signing.
    statement=get(st/"witness-statement.json")
    head=state_head(l);need(all(statement[k]==v for k,v in head.items()),"witness head mismatch")
    history.validate_statement(statement,p["witness_policy"],p["witness_pin"],at_unix=int(time.time()),minimum_height=h)
    if (st/"witness-fragment.json").exists():
        prior=get(st/"witness-fragment.json");need(prior["statement"]==statement and prior["witness"]==role,"witness fragment differs")
        return
    out=history._sign(role,keys(root,role,l.crypto),statement,p["witness_policy"],l.crypto)
    put(st/"witness-fragment.json",out)
def statement(root,p,h):
    l=ledger_at(root,p,h);now=int(time.time());dest=stage(root,h)/"witness-statement.json"
    if dest.exists():
        old=get(dest);need(all(old[k]==v for k,v in state_head(l).items()),"prior witness statement differs");return
    put(dest,dict(schema=history.STATEMENT,policy_digest=p["witness_pin"],
        policy_version=1,issued_at=now,valid_until=now+1800,**state_head(l)))
def witness_bundle(root,p,h):
    st=stage(root,h);b=history.assemble(get(st/"witness-fragments.json"))
    history.authenticate(p["witness_policy"],p["witness_pin"],b,at_unix=int(time.time()),minimum_height=h)
    put(st/"witness-bundle.json",b)
def reader(root,p,h):
    # Actual keyless follower state is separate; no private wallet loaded.
    d=root/"keyless-reader";net=wallet_network.WalletNetwork(d,allow_valueless_loopback=True)
    if net.profile is None:net.configure(p,wallet_network.profile_pin(p),"http://127.0.0.1:54321")
    with net.follower() as f:
        if f.ledger.height==0:
            need(h==1,"reader must bootstrap actual H1 before suffix")
            l=ledger_at(root,p,1);sp=root/"reader-snapshot"
            snapshot=get(sp/"manifest.json") if sp.exists() else publish(l,sp)
            need(snapshot["head"]==state_head(l),"reader snapshot differs")
            f.bootstrap(get(stage(root,1)/"witness-bundle.json"),snapshot,
                        lambda key:get(root/"reader-snapshot/pages"/page_name(key)))
        elif f.ledger.height==h-1:f.apply(get(seal_path(root,h)))
        need(f.ledger.height==h,"reader suffix gap")
        l=ledger_at(root,p,h);head=state_head(l);need(state_head(f.ledger)==head,"wallet head differs")
        proof=sdk.balance_proof(f.ledger,"Supplier")
        balance=sdk.verify_balance_proof(proof,chain_id=l.chain_id,height=h,tip=l.tip,state_root=l.state_commitment(),account="Supplier")
        put(stage(root,h)/"reader-result.json",dict(head=head,supplier_balance=balance,monetary=l.state[P.FIELD],supply=sdk.native_supply(l)))
def summary(root,p,h,mode):
    l=ledger_at(root,p,h);m=l.state[P.FIELD]
    need(h==len(phases(mode)) and l.state["accounts"]["Owner"]["balance"]==P.OPEN,"incomplete or founder altered")
    need(m["issued"]==dict(FRONTIER=10_000_000,SECURITY=4000,ECOSYSTEM=3000,TREASURY=0),"monetary mismatch")
    need(P.optional_cap(m["progress"])==187 and (mode=="early" and m["optional_reapproval"] is None or
         mode=="fallback" and m["optional_reapproval"]["consumed"]),"decay/fallback differs")
    if mode=="fallback":
        before=ledger_at(root,p,8);marker=ledger_at(root,p,9)
        def money(x):return ({n:a["balance"] for n,a in x.state["accounts"].items()},
                            {k:x.state[P.FIELD][k] for k in ("issued","reserved","escrow","claims")})
        need(money(before)==money(marker),"fallback marker monetary effects")
    else:
        early=ledger_at(root,p,7);late=ledger_at(root,p,10)
        need(early.state[P.FIELD]["claims"]["ECO"]==late.state[P.FIELD]["claims"]["ECO"],"earned claim changed")
    put(stage(root,h)/"summary.json",dict(scope="actual isolated TEST SSM relay; common administration",
        source=p["genesis"][P.FIELD]["candidate_source_sha256"],head=state_head(l),monetary=m,supply=sdk.native_supply(l)))
def cold(root,p,h):
    need(not (root/"private").exists(),"key material in cold reader")
    l=ledger_at(root,p,h)
    b=get(stage(root,h)/"witness-bundle.json")
    anchor,ks=history.authenticate(p["witness_policy"],p["witness_pin"],b,at_unix=int(time.time()),minimum_height=h)
    need(all(anchor[k]==v for k,v in state_head(l).items()),"cold witness head differs")
    history._check_no_role_overlap(l.state,ks)
    proof=sdk.balance_proof(l,"Supplier")
    balance=sdk.verify_balance_proof(proof,chain_id=l.chain_id,height=h,tip=l.tip,state_root=l.state_commitment(),account="Supplier")
    print(json.dumps(dict(head=state_head(l),scope="keyless OS-identity detached exact native archive",
        supplier_balance=balance,supply=sdk.native_supply(l),witnesses=len(b["approvals"]))))
def main():
    a=argparse.ArgumentParser();a.add_argument("op");a.add_argument("root",type=Path);a.add_argument("--host",choices=HOSTS+("keyless",),required=True)
    a.add_argument("--run",required=True);a.add_argument("--mode",choices=("fallback","early"),required=True);a.add_argument("--height",type=int,default=0)
    a.add_argument("--wheel-sha",required=True);a.add_argument("--manifest-sha",required=True);a.add_argument("--wait",type=int,default=1800);a.add_argument("--probe",action="store_true")
    x=a.parse_args();root=x.root.resolve()
    need(re.fullmatch(r"[a-f0-9]{32}",x.run) and root.name=="combined-field-"+x.run+("-cold" if x.host=="keyless" else "") and root.parent==Path("/var/tmp")
         and root.is_dir() and not x.root.is_symlink() and root.stat().st_mode&0o077==0,"unsafe field root")
    os.umask(0o077)
    m=install(root,x.wheel_sha,x.manifest_sha);imports(root)
    if x.op=="preflight":
        c=crypto();k=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS);msg=b"isolated source backend self-check"
        sig=wallet.sign_message(c,k,msg)
        need(set(sig)==set(L.PQ_ONLY_ALGORITHMS) and all(c.verify(n,k[n].public_key,s,msg) for n,s in sig.items()),"dual-PQ backend self-check")
        print(json.dumps({"source":m["source"],"members":len(m["package_files"]),"pq":len(sig)}));return
    if x.op=="init":create_role(root,x.host,x.run,x.mode);print(json.dumps({"source":m["source"],"members":len(m["package_files"])}));return
    if x.op=="draft":draft(root,x.run,x.mode);return
    p=profile(root,x.run,x.mode);h=x.height
    if x.host=="keyless":need(x.op=="cold","keyless operation only");cold(root,p,h);return
    ops={"request":lambda:request(root,p,x.mode,h,x.probe),"sign":lambda:sign_request(root,p,x.mode,h,x.probe),
         "assemble":lambda:assemble(root,p,x.mode,h,x.probe),"phase":lambda:phase(root,p,x.mode,h,ASSIGN[x.host][0],x.wait),
         "seal":lambda:seal(root,p,x.mode,h),"install":lambda:install_seal(root,p,h,x.host),
         "statement":lambda:statement(root,p,h),"witness":lambda:witness(root,p,h,ASSIGN[x.host][0]),
         "witness-bundle":lambda:witness_bundle(root,p,h),"reader":lambda:reader(root,p,h),
         "summary":lambda:summary(root,p,h,x.mode)}
    if x.op=="status":print(json.dumps({"installed_height":height(root),"source":m["source"]}));return
    need(x.op in ops and 1<=h<=len(phases(x.mode)),"unknown operation/height")
    ops[x.op]()
if __name__=="__main__":main()
