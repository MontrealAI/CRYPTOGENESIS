"""Monetary Genesis, private laboratory only. No network, keys, real signatures or live permissions."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3

ATOM = 10**9
CEILING = 10**18
OWNER = "personal"
C = dict(frontier=500_000_000*ATOM, security=200_000_000*ATOM,
         ecosystem=150_000_000*ATOM, treasury=97_800_000*ATOM,
         personal=52_200_000*ATOM)
PURPOSE = dict(frontier="incremental_net_delivery", security="delivered_service",
               ecosystem="qualified_adoption", treasury="continuity_delivered")
MODELS = ("issued", "direct", "hybrid")
RECOGNIZED = ("worker1", "worker2", "worker3", "worker4")
VOTES = {b: [b+str(n) for n in range(1,8 if b=="V" else 5)] for b in ["G","R","V"]}
# Explicit normative identity. The executable is separately committed into every origin.
PIN = "c6b00236b322b766f5582ee017d8be2e59818f3313294feaa810bc57c57943e7"
POLICY = "research-exact-order-1 / post-G only / whole indivisible jobs / TEST only"

class Refusal(Exception):
    pass

class LostReply(Exception):
    pass

def check(condition, why):
    if not condition:
        raise Refusal(why)

def encode(a):
    return json.dumps(a,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=True)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def identity(a):
    return sha(encode(a).encode())

def fields(obj, keys):
    check(type(obj) is dict and set(obj)==set(keys.split()),"schema")

def nat(x):
    return type(x) is int and 0<=x<=CEILING

def text_id(x):
    return type(x) is str and 0<len(x)<=128 and x.isascii() and x.isprintable()

def zeros():
    return {b:0 for b in C}

def new(model, run, registry, conflicts=None, stricter=None):
    """Registry and finality witnesses are fixed, synthetic external test premises."""
    check(model in MODELS and text_id(run),"isolation")
    check(sha(Path(__file__).with_name("reference.json").read_bytes())==PIN,"reference")
    check(type(registry) is dict and all(text_id(k) for k in registry),"catalogue")
    quota={b:max(len(v)*2//3+1,(stricter or {}).get(b,0)) for b,v in VOTES.items()}
    exclusions=sorted(set(conflicts or []) | {"G4"})  # fixture recusal, never denominator
    prem=dict(model=model,run=run,registry=registry,policy=POLICY,pin=PIN,
              code=sha(Path(__file__).read_bytes()),rosters=VOTES,threshold=quota,
              excluded=exclusions,limits=C,network="PRIVATE-TEST/NO-VALUE")
    units=zeros()
    units[OWNER]=C[OWNER]
    if model=="issued":
        units=C.copy()
    st=dict(origin=identity(prem),premises=copy.deepcopy(prem),version=0,
            authority=1,custody=1,office="first-holder",lost=False,jobs={},
            payments=[],transfers={},paidfees=0,debited=zeros(),issued=units,
            wallets={OWNER:C[OWNER],"fee-recipient":0,**{k:0 for k in RECOGNIZED}},
            locks=zeros(),held=zeros(),fees_locked=0,matched_locked=0)
    invariant(st)
    return st

def amounts(st):
    """All amounts are atoms. Outstanding includes unspent funded balances and actual escrow."""
    offered=st["premises"]["model"]=="issued"
    free=zeros()
    inventory=zeros()
    for b in PURPOSE:
        free[b]=C[b]-st["debited"][b]-st["locks"][b]-st["held"][b]
        inventory[b]=free[b]+st["locks"][b]+st["held"][b] if offered else 0
    return dict(free=free,unissued={b:C[b]-st["issued"][b] for b in C},
                institutional_inventory=inventory,issued=dict(st["issued"]),
                outstanding=sum(st["issued"].values()),retired=0,
                committed=dict(st["locks"]),earned=dict(st["held"]),
                fee_escrow=st["fees_locked"],matching_escrow=st["matched_locked"],
                cumulative_cancelled=sum(z["net"] for z in st["jobs"].values() if z["status"]=="cancelled"),
                aggregate_unpaid_gross=sum(z["terms"]["gross"] for z in st["jobs"].values() if z["status"]=="earned"))

def invariant(st):
    """Reconstruct every book from unique accepted records, also on cold replay."""
    a=amounts(st)
    d,c,e,exposure=(zeros() for _ in range(4))
    esc=fee=paidfees=0
    used=set()
    proofs=set()
    wallets={OWNER:C[OWNER],"fee-recipient":0,**{k:0 for k in RECOGNIZED}}
    for key,job in st["jobs"].items():
        t=job["terms"]
        b=t["bucket"]
        z=job["status"]
        check(z in ("committed","delivered","earned","paid","cancelled"),"stage")
        check(t["lot"] not in used and t["evidence"] not in proofs,"repeat")
        used.add(t["lot"])
        proofs.add(t["evidence"])
        check(job["net"]==t["gross"]-t["matched"] and nat(job["net"]),"net")
        if z=="cancelled":
            continue
        exposure[b]+=t["gross"]+t["fee"]
        wallets[t["sponsor"]]-=t["fee"]+t["matched"]
        if z=="paid":
            d[b]+=job["net"]
            wallets[t["recipient"]]+=t["gross"]
            wallets["fee-recipient"]+=t["fee"]
            paidfees+=t["fee"]
        else:
            (e if z=="earned" else c)[b]+=job["net"]
            esc+=t["matched"]
            fee+=t["fee"]
    for pay in st["payments"]:
        wallets[pay["from"]]-=pay["amount"]
        wallets[pay["to"]]+=pay["amount"]
    check(wallets==st["wallets"] and all(nat(v) for v in wallets.values()),"wallet reconstruction")
    check([c,e,d]==[st["locks"],st["held"],st["debited"]],"liability reconstruction")
    check((esc,fee,paidfees)==(st["matched_locked"],st["fees_locked"],st["paidfees"]),"escrow")
    for b in C:
        i=st["issued"][b]
        check(nat(i) and nat(a["free"][b]) and i<=C[b] and exposure[b]<=C[b],"ceiling")
        check(i==(C[b] if b==OWNER or st["premises"]["model"]=="issued" else d[b]),"issuance")
        if b!=OWNER:
            check(C[b]==a["free"][b]+d[b]+e[b]+c[b],"allocation")
    check(sum(C.values())==CEILING==sum(a["unissued"].values())+a["outstanding"],"lifetime")
    check(sum(wallets.values())+esc+fee+sum(a["institutional_inventory"].values())==a["outstanding"],"supply")
    check(set(st["transfers"])=={k for k,v in st["jobs"].items() if v["status"]=="paid"},"receipts")

def retirement_stress(issued,retired,burn,new_units,cap):
    """Arithmetic lemma only. No state transition authorizes burning or retirement."""
    check(all(nat(x) for x in (issued,retired,burn,new_units,cap)),"noninteger")
    check(retired+burn<=issued and issued+new_units<=cap,"burn cannot reopen")
    return dict(issued=issued+new_units,retired=retired+burn,
                outstanding=issued+new_units-retired-burn,unissued=cap-issued-new_units)

def required(st,act):
    """Fixture capacities. Explicitly refuse any extension of this route."""
    kind=act["kind"]
    bodies=[]  # finality checked by the RC9 pre-state quorum in commit
    roles=["operator"]
    if kind in ("book","settle","cancel"):
        bodies.extend(["G","R"])
        roles.append("F/"+st["office"])
        if act["key"] in st["premises"]["registry"]:
            t=st["premises"]["registry"][act["key"]]
            b=t["bucket"]
            if st["premises"]["model"]=="issued":
                roles+=["owner/"+b,"custody/"+b]
            if kind in ("book","cancel"):
                roles.append("beneficiary/"+str(t["recipient"]))
                if t["fee"] or t["matched"]:
                    roles.append("sponsor/"+str(t["sponsor"]))
    elif kind=="deliver":
        t=st["premises"]["registry"].get(act["key"],{})
        roles.append("beneficiary/"+str(t.get("recipient")))
    elif kind in ("accept","resolve"):
        bodies.append("R")
        if kind=="resolve":
            roles.append("competent-resolution")
    elif kind in ("succeed","recover"):
        # External succession / identity decisions are intentionally exogenous here.
        bodies.append("R")
        roles.extend(["independent-record-1","independent-record-2",kind+"-determination"])
    elif kind in ("loss","contest"):
        roles.append("verified-ground")
    else:
        raise Refusal("unsupported action")
    return bodies,roles

def compare_auth(st,env):
    """Assents are bound labels, NOT real signatures. Only appropriate for comparing policy logic."""
    data=env["data"]
    roles=env["assents"]
    check(type(roles) is dict and all(text_id(k) and v==identity([k,data]) for k,v in roles.items()),"unbound")
    bodies,required_roles=required(st,data["action"])
    allowed=set(required_roles)
    for b in bodies:
        roster=st["premises"]["rosters"][b]
        allowed.update(roster)
        yes=set(roster)&set(roles)
        check(len(roster)>0 and len(yes)>=st["premises"]["threshold"][b],"quorum "+b)
    check(set(required_roles)<=roles.keys()<=allowed,"wrong role")
    check(not set(roles).intersection(st["premises"]["excluded"]),"conflict")

def projection(st,tip,action):
    """Internal projection of verified roles only. Never accept these labels on the wire."""
    bodies,roles=required(st,action)
    data=dict(origin=st["origin"],predecessor=tip,authority=st["authority"],
              custody=st["custody"],boundary=st["version"]+1,action=action)
    for b in bodies:
        roles.extend([r for r in st["premises"]["rosters"][b] if r not in st["premises"]["excluded"]])
    return dict(data=data,assents={r:identity([r,data]) for r in roles})

def validate_terms(st,key):
    check(key in st["premises"]["registry"],"not enrolled")
    t=st["premises"]["registry"][key]
    fields(t,"lot evidence bucket purpose recipient sponsor gross fee matched benchmark value required_delta "
             "per_effect authority_to accepted_units duties_covered external_cost asset finality_policy "
             "challenger cancellation priority independent_bids verified_need")
    check(all(text_id(t[k]) for k in ("lot","evidence","bucket","recipient","sponsor")),"identity")
    b=t["bucket"]
    check(b in PURPOSE and t["purpose"]==PURPOSE[b],"purpose")
    check(t["recipient"] in RECOGNIZED and t["sponsor"] in RECOGNIZED
          and t["sponsor"]!=t["recipient"],"independent natural parties")
    check(all(nat(t[x]) for x in ("gross","fee","matched","benchmark","value","required_delta",
                                  "per_effect","authority_to","external_cost","independent_bids")),"noninteger")
    check(t["accepted_units"] is True and t["asset"]=="LAB-TEST" and t["external_cost"]==0 and
          t["duties_covered"] is True,"coverage")
    check(t["finality_policy"]=="isolated-v1" and t["challenger"]=="review-10" and
          t["cancellation"]=="mutual-before-delivery" and t["priority"]=="fully-segregated","terms")
    check(t["verified_need"] is True and t["independent_bids"]>=2,"unsupported need")
    check(st["version"]+1<=t["authority_to"],"authorization expired")
    check(0<t["gross"]<=t["benchmark"] and t["gross"]+t["fee"]<=t["per_effect"]<=C[b],"price")
    check(t["value"]>=t["gross"]+t["fee"]+t["required_delta"],"insufficient benefit")
    check(t["matched"]<=t["gross"] and (not t["matched"] or st["premises"]["model"] in ("issued","hybrid")),"unsupported offset")
    return t

def transition(old,tip,env):
    """Pure transition. All writes are private to this copy until commit."""
    fields(env,"data assents")
    d=env["data"]
    fields(d,"origin predecessor authority custody boundary action")
    check(d["origin"]==old["origin"] and d["predecessor"]==tip,"predecessor")
    check(all(type(d[k]) is int and d[k]==old[k] for k in ("authority","custody"))
          and type(d["boundary"]) is int and d["boundary"]==old["version"]+1,"epoch")
    a=d["action"]
    check(type(a) is dict and text_id(a.get("kind")),"action")
    kind=a["kind"]
    keys={"book":"key","deliver":"key evidence","accept":"key evidence measured units",
          "settle":"key instruction","cancel":"key","contest":"key cause","resolve":"key cause",
          "loss":"","recover":"","succeed":"holder"}
    check(kind in keys,"unsupported action")
    fields(a,"kind "+keys[kind])
    k=a.get("key")
    if "key" in a:
        check(text_id(k),"work id")
    compare_auth(old,env)
    st=copy.deepcopy(old)
    if kind=="book":
        check(not st["lost"],"authority unavailable")
        t=validate_terms(st,k)
        check(k not in st["jobs"] and all(t["lot"]!=v["terms"]["lot"] and t["evidence"]!=v["terms"]["evidence"]
              for v in st["jobs"].values()),"duplicate economic lot or proof")
        b=t["bucket"]
        exposure=sum(x["terms"]["gross"]+x["terms"]["fee"] for x in st["jobs"].values()
                     if x["terms"]["bucket"]==b and x["status"]!="cancelled")
        net=t["gross"]-t["matched"]
        check(net<=amounts(st)["free"][b],"allocation exhausted")
        check(exposure+t["gross"]+t["fee"]<=C[b],"all-in mandate limit")
        funding=t["matched"]+t["fee"]
        check(funding<=st["wallets"][t["sponsor"]],"unsettled funding")
        st["wallets"][t["sponsor"]]-=funding
        st["matched_locked"]+=t["matched"]
        st["fees_locked"]+=t["fee"]
        st["locks"][b]+=net
        st["jobs"][k]=dict(terms=t,net=net,status="committed",holds=[],order=d["boundary"],
                             instruction=identity([st["origin"],k,t,net]))
    elif kind=="loss":
        check(not st["lost"],"already frozen")
        st["lost"]=True
        st["custody"]+=1
    elif kind=="recover":
        check(st["lost"],"no restoration")
        st["custody"]+=1
        st["lost"]=False
    elif kind=="succeed":
        check(text_id(a["holder"]) and a["holder"]=="authorized-successor" and
              st["office"]=="first-holder","not designated")
        st["office"]=a["holder"]
        st["authority"]+=1
    else:
        check(k in st["jobs"],"unbooked")
        j=st["jobs"][k]
        t=j["terms"]
        b=t["bucket"]
        net=j["net"]
        check(j["status"] not in ("paid","cancelled"),"terminal")
        if kind=="contest":
            check(text_id(a["cause"]) and a["cause"] not in j["holds"],"ground")
            j["holds"].append(a["cause"])
        elif kind=="resolve":
            check(a["cause"] in j["holds"],"no such ground")
            j["holds"].remove(a["cause"])
        elif kind=="deliver":
            check(j["status"]=="committed" and a["evidence"]==t["evidence"],"delivery")
            j["status"]="delivered"
        elif kind=="accept":
            check(j["status"]=="delivered" and a["evidence"]==t["evidence"],"not delivered")
            check(nat(a["measured"]) and a["measured"]>=t["gross"]+t["fee"]+t["required_delta"]
                  and nat(a["units"]) and a["units"]==t["gross"],"performance")
            st["locks"][b]-=net
            st["held"][b]+=net
            j["status"]="earned"
        else:
            check(not j["holds"],"contested")
            check(not st["lost"],"authority unavailable")
            st["matched_locked"]-=t["matched"]
            st["fees_locked"]-=t["fee"]
            if kind=="cancel":
                check(j["status"]=="committed","accrued or delivered")
                st["locks"][b]-=net
                st["wallets"][t["sponsor"]]+=t["matched"]+t["fee"]
                j["status"]="cancelled"
            elif kind=="settle":
                check(j["status"]=="earned" and a["instruction"]==j["instruction"],"entitlement")
                # Recheck immutable terms. Each settlement has a new current exact decision.
                check(t==st["premises"]["registry"][k],"terms changed")
                st["held"][b]-=net
                st["debited"][b]+=net
                if st["premises"]["model"]!="issued":
                    st["issued"][b]+=net
                st["wallets"][t["recipient"]]+=t["gross"]
                st["wallets"]["fee-recipient"]+=t["fee"]
                st["paidfees"]+=t["fee"]
                j["status"]="paid"
                st["transfers"][k]=dict(instruction=j["instruction"],height=d["boundary"],
                    gross=t["gross"],from_escrow=t["matched"],from_bucket=net,
                    created=0 if st["premises"]["model"]=="issued" else net,fee=t["fee"])
    st["version"]+=1
    invariant(st)
    return st

def replay(start,events,anchor):
    """Use a separately retained expected tip, never trust the recovered files alone."""
    st=copy.deepcopy(start)
    invariant(st)
    tip=identity(st)
    for e in events:
        st=transition(st,tip,e["env"])
        receipt=dict(prior=tip,height=st["version"],command=identity(e["env"]),after=identity(st))
        check(receipt==e["receipt"] and e["tip"]==identity(receipt),"receipt mismatch")
        tip=e["tip"]
    check(tip==anchor,"anchor")
    return st

class Journal:
    """Serialized local CAS, one command per transaction. No inference of distributed consensus."""
    def __init__(self,path,start):
        self.db=sqlite3.connect(path,isolation_level=None,timeout=8)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS state (i INTEGER PRIMARY KEY,tip TEXT,s TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS hist (h INTEGER PRIMARY KEY,call TEXT UNIQUE,e TEXT)")
        self.db.execute("INSERT OR IGNORE INTO state VALUES (1,?,?)",(identity(start),encode(start)))
        check(self.read()[0]["origin"]==start["origin"],"origin mismatch")

    def close(self):
        self.db.close()

    def read(self):
        t,s=self.db.execute("SELECT tip,s FROM state WHERE i=1").fetchone()
        return json.loads(s),t

    def history(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT e FROM hist ORDER BY h")]

    def lookup(self,key,instruction):
        st,tip=self.read()
        check(key in st["transfers"] and st["transfers"][key]["instruction"]==instruction,"unknown outcome")
        event=self.db.execute("SELECT e FROM hist WHERE h=?",(st["transfers"][key]["height"],)).fetchone()
        check(event and json.loads(event[0])["env"]["data"]["action"]==
              dict(kind="settle",key=key,instruction=instruction),"unknown outcome")
        return json.loads(event[0])

    def append(self,env,fault=""):
        call=identity(env)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            hit=self.db.execute("SELECT e FROM hist WHERE call=?",(call,)).fetchone()
            if hit:
                self.db.execute("COMMIT")
                return json.loads(hit[0])
            st,tip=self.read()
            after=transition(st,tip,env)
            receipt=dict(prior=tip,height=after["version"],command=call,after=identity(after))
            e=dict(env=env,receipt=receipt,tip=identity(receipt))
            self.db.execute("INSERT INTO hist VALUES (?,?,?)",(after["version"],call,encode(e)))
            if fault=="before":
                raise LostReply()
            self.db.execute("UPDATE state SET tip=?,s=? WHERE i=1",(e["tip"],encode(after)))
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        if fault=="after":
            raise LostReply()
        return e
