"""Separate fixed-history check of certificates, capacities and accounting.
Use the installed replay for state roots and full ledger semantics.
Run with Python 3.12 and OpenSSL 3.5, from the extracted evidence directory.
"""
import base64, csv, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from collections import Counter

def must(ok):
    if not ok:
        raise ValueError("unexpected fixture evidence")

def raw(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':')).encode()

def read(name):
    data = (Path("history")/str(name)).read_bytes()
    v = json.loads(data)
    must(raw(v) == data)
    return v

def digest(tag, x):
    b = b"CRYPTOGENESIS/digest/v1\0"+tag.encode()+b"\0"+raw(x)
    return hashlib.sha384(b).hexdigest()+":"+hashlib.sha3_384(b).hexdigest()

count = Counter()
def verify(policy, sig, msg):
    must(set(sig) == set(policy["keys"]) == {"ml-dsa-65","slh-dsa-sha2-128f"})
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p/"message").write_bytes(msg)
        for alg in sig:
            (p/"key").write_bytes(base64.b64decode(policy["keys"][alg],validate=True))
            (p/"signature").write_bytes(base64.b64decode(sig[alg],validate=True))
            subprocess.run(["openssl","pkeyutl","-verify","-rawin","-pkeyopt","context-string:CRYPTOGENESIS-v1","-pubin","-keyform","DER",
                            "-inkey","key","-sigfile","signature","-in","message"],cwd=p,
                           check=True,stdout=subprocess.DEVNULL)
            count[alg] += 1

o = read("origin")
x = o["instrument"]
tip = origin = digest("instrument37",x)
must(tip == read("trust")["origin"] == sys.argv[1])
g = x["genesis"]
money = {k:v["balance"] for k,v in g["accounts"].items()}
policies = dict(x["roles"], **{k:v["policy"] for k,v in g["accounts"].items()})
def roles(sigs, body, required):
    must(set(sigs) == required | {"review1","review2","review3"})
    for role, sig in sigs.items():
        verify(policies[role],sig,b"R37/TEST/1\0"+raw([role,body]))
roles(o["signatures"],x,{"founder","admitter","reserve"})
seats = []
active = pending = dispute = ""
stages = {}
mode, due, epoch, remaining = "B", 0, 0, 20
rows = []
for h in range(1,28):
    entry = read(h)
    block = entry["block"]
    b = block["body"]
    must((b["height"], b["parent_hash"], b["chain_id"]) == (h,tip,origin))
    tip = digest("block",b)
    must(entry["receipt"] == dict(block_hash=tip,height=h,state_root=b["state_root"],transactions=1))
    must(len(block["certificate"]) == 3)
    for v,sig in block["certificate"].items():
        verify(g["validators"][v],sig,b"CRYPTOGENESIS/finality/v1\0"+raw(b))
    t, = b["transactions"]
    body, sigs = t["body"], t["signatures"]
    act = body.get("action",body["kind"])
    if body["kind"] == "a27":
        must((body["origin"],body["mode"],body["epoch"]) == (origin,mode,epoch) and h <= body["until"])
        data = body["data"]
        if act == "appoint":
            name = data["seat"]
            must(name not in seats)
            policies["accept"] = policies[name] = data["policy"]
            roles(sigs,body,{"founder","accept"})
            seats.append(name)
            epoch += 1
        elif act == "constitute":
            must(mode == "B" and len(seats)==4)
            roles(sigs,body,set(seats[:3]))
            mode = "G"
            epoch += 1
        else:
            must(act=="commit" and data["capacity"]==mode)
            roles(sigs,body,{"provider","reserve"} | ({"founder"} if mode=="B" else set(seats[:4])))
            due += data["amount"]
            remaining -= data["amount"]
    elif body["kind"] == "a28":
        must(mode=="G" and body["mode"]==mode and body["origin"]==origin and body["epoch"]==epoch and h<=body["until"])
        data = body["data"]
        name = data["office"]
        quorum = set(seats[:2*len(seats)//3+1])
        if act=="establish":
            must(not pending and not dispute and name not in stages and data["predecessor"]==active)
            auth = {"founder","admitter","provider","reserve"}
            if active:
                policies["outgoing"] = policies[active]
                auth.add("outgoing")
            roles(sigs,body,auth|quorum)
            pending, stages[name] = name, "established"
            cost = sum(data["comparison"]["candidate"]["incremental"].values())
            must(cost==4 and remaining>=cost)
            due += cost
            remaining -= cost
        elif act=="enroll":
            must(name==pending and stages[name]=="established" and data["voluntary"] and not data["conflict"])
            policies["accept"] = policies[name] = data["policy"]
            roles(sigs,body,quorum|{"founder","accept"})
            stages[name]="enrolled"
        elif act=="activate":
            must(name==pending and stages[name]=="enrolled" and not dispute)
            policies["ready"] = policies[name]
            roles(sigs,body,quorum|{"admitter","ready"})
            if active:
                stages[active]="retired"
            active, pending, stages[name]=name, "", "active"
        elif act=="contest":
            must(name==active and not dispute and set(sigs)=={"holder"})
            verify(policies[name],sigs["holder"],b"R37/TEST/1\0"+raw(["holder",body]))
            dispute=data["finding"]
        else:
            must(act=="resolve" and name==active and dispute and dispute==data["finding"])
            roles(sigs,body,quorum)
            dispute=""
    else:
        actor, pay = body["actor"], body["payload"]
        verify(policies["backup" if act=="recover" else actor],sigs,b"CRYPTOGENESIS/transaction/v1\0"+raw(body))
        if act == "transfer":
            money[actor] -= pay["amount"]
            money[pay["to"]] += pay["amount"]
            if actor == "reserve":
                must(pay == dict(to="provider",amount=due))
                due = 0
        else:
            must(act in {"set_recovery","recover"})
            verify(pay["policy"],t["proof"],b"CRYPTOGENESIS/possession/v1\0"+raw(body))
            policies["backup" if act=="set_recovery" else actor] = pay["policy"]
    n = len(seats)
    must(entry["status"] == dict(mode=mode,enrolled=n,required=2*n//3+1 if n else None,
         epoch=epoch,opening=4,due=due,unused=remaining))
    must(sum(money.values())==300 and min(money.values())>=0 and money["reserve"]>=due)
    rows.append(dict(height=h,action=act,mode=mode,seats=n,office=active,pending=pending,dispute=dispute,founder="founder" in sigs,due=due,**money))
must(stages=={"watch1":"retired","watch2":"active"} and not dispute and due==remaining==0)
must(tip==json.loads(Path("replay.json").read_text())["observation"]["tip"])
with open("timeline.csv","w") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(json.dumps(dict(verified=count,tip=tip,balances=money,certificates=len(rows)),indent=2))
