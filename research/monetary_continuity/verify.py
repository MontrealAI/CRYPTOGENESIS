"""Public replay. No source fixture, signing, credential generation or secret inputs."""
import hashlib
import json
from pathlib import Path
import sys
from cryptogenesis import codec, crypto, opening_restoration as recovery
from qualification.chartered_controller import installed_host
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def check(ok, label):
    if not ok:
        raise ValueError(label)


def forbidden(*args, **kwargs):
    raise RuntimeError("public replay only")


def canon(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",",":")).encode()


def digest(domain, value):
    data = b"CRYPTOGENESIS/digest/v1\0" + domain.encode() + b"\0" + canon(value)
    return hashlib.sha384(data).hexdigest() + ":" + hashlib.sha3_384(data).hexdigest()


def signatures(policy, sigs, msg):
    check(set(sigs) == {"ml-dsa-65","slh-dsa-sha2-128f"} and policy["threshold"] == 2, "dual authorization")
    for algorithm, signature in sigs.items():
        check(suite.verify(algorithm, policy["keys"][algorithm], signature, msg), "signature")


def votes(group, sigs, msg):
    check(len(group) == 4 and len(sigs) == 3 and sigs.keys() <= group.keys(), "3 of 4")
    for n in sigs:
        signatures(group[n], sigs[n], msg)


def read(name):
    data = (root / name).read_bytes()
    value = codec.loads(data)
    check(canon(value) == data, "noncanonical record")
    return value


crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = StandardCrypto.sign = forbidden
suite = StandardCrypto()
root = Path(sys.argv[1])
head = read("head.json")
g = read("origin.json")
cfg = g["opening_continuity"]
panels = cfg["panel_recovery"]
plan = panels["restoration"]
origin = digest("genesis", g)
check(head["height"] == 52 and head["origin"] == origin, "checkpoint")
check(head["host"] == cfg["admission_host"] == installed_host(), "installed application")
check(head["profile"] == plan["profile"] == recovery.PROFILE and recovery.PINS == plan["pins"], "edition")
check(g["native_asset"] == dict(symbol="TEST",decimals=9), "TEST only")
check(set(p.name for p in root.iterdir()) ==
      {"origin.json","head.json"} | {f"block-{i:03}.json" for i in range(1,53)}, "inventory")
roles = ["frontier-reserve","network-security","ecosystem","treasury"]
alloc = dict(zip(roles + ["founder"], (500000000,200000000,150000000,97800000,52200000)))
amounts = {n:x["balance"] for n,x in g["accounts"].items()}
check({k:v for k,v in amounts.items() if v} == {k:v*10**9 for k,v in alloc.items()}, "opening")
check(g["founder_authority"]["allocation_accounts"] == {k:k for k in alloc}, "owners")
claims = {}
for j,(role,use) in enumerate(zip(roles,("verified-discovery","operation","builder","continuity"))):
    claims[role] = dict(id="due-"+role, payer=role, recipient=f"service-{j}",
                        purpose=use, rank=1, net=100, fee=9)
    terms = g["founder_authority"]["reserve_mandates"][role]
    check(terms["purpose"] == digest("test-claim",claims[role]), "binding")
    check(terms["total_atoms"] == (218 if role == "treasury" else 109), "funded claim")
gov = dict(g["governors"])
review = dict(panels["review"]["authorities"])
policies = {k:g["accounts"][k]["policy"] for k in alloc}
backups = {}
spent = dict.fromkeys(roles,0)
tip = origin
chain = StandardNativeLedger(g,suite)
fraction = cursor = 0
retired = set()
discharged = {}
for i in range(1,53):
    block = read(f"block-{i:03}.json")
    b = block["body"]
    check((b["height"],b["parent_hash"],b["chain_id"]) == (i,tip,origin), "ancestry")
    votes(g["validators"], block["certificate"], b"CRYPTOGENESIS/finality/v1\0"+canon(b))
    tx, = b["transactions"]
    x = tx["body"]
    q = x["payload"]
    actor = x["actor"]
    kind = x["kind"]
    decision = q.get("decision",kind)
    def message(role):
        return b"SOVEREIGN/TEST/panels/v1\0"+canon([role,x])
    m = b"CRYPTOGENESIS/transaction/v1\0"+canon(x)
    def personal(label):
        return b"SOVEREIGN/TEST/r31/v1\0"+canon([x,label])
    if i == 11:
        for purpose, sig in (("pause",tx["signatures"]), ("restore",tx["proof"]["restore"])):
            signatures(g["founder_authority"]["policy"],sig,message(purpose))
        signatures(policies["founder"],tx["proof"]["wallet_mandate"],
                   message("personal-custody-and-appointment-only"))
        votes(gov,tx["approvals"],message("governors"))
        votes(review,tx["proof"]["reviewers"],message("reviewers"))
    if i == 12:
        check(q["sender"] == "worker", "community sender")
        signatures(g["accounts"]["worker"]["policy"],tx["signatures"],personal("request"))
        votes(plan["identity"],tx["proof"],message("receipt"))
    if i == 13:
        votes(plan["identity"],tx["approvals"],message("identity"))
        votes(plan["custody"],tx["proof"],message("custody-review"))
    if i in (14,15,19,20,21,22,23,24,25):
        for role in ("certification","confirmation"):
            votes(plan[role],tx["approvals"][role],message(role))
        signatures(g["founder_authority"]["continuity_book"]["plans"][2]["witness_policy"],
                   tx["signatures"],message("event"))
    if i in (15,20,22,24):
        notice = b["timestamp"]
        appointment = q["appointment"]
    if i in (19,21,23,25):
        old,new = q["appointment"]
        j = (i-19)//2
        slot = ("governors","governors1","governors2","reviewers")[j]
        check([old,new] == appointment == [f"governor-{j}" if j<3 else "reader-a","next-"+slot],"order")
        margin = g["certified_time"]["max_staleness"]
        check(b["timestamp"]-margin >= ((notice+margin)//86400+15)*86400, "notice")
        group = gov if j<3 else review
        del group[old]
        group[new] = plan["reserves"][slot]["policy"]
        signatures(group[new],tx["proof"]["possession"],message("possession"))
        votes(plan["custody"],tx["proof"]["owners"]["founder"],message("appointment-only"))
        for court in ("hearing","appeal"):
            votes(panels["adjudication"][court],tx["proof"][court],message("appointment-clear-"+court))
    if decision == "authorize":
        votes(review,tx["proof"],message("custody-change"))
        check("reader-b" not in tx["proof"] or i<11, "vacant reviewer")
        permitted = q["action"]
    if kind in ("recover","set_recovery","transfer"):
        if actor in roles:
            votes(gov,tx["approvals"],m)
            check("governor-3" not in tx["approvals"] or i<11, "vacant governor")
            if kind != "transfer":
                check(permitted == x, "permit")
                permitted = None
        if kind in ("recover","set_recovery"):
            signatures(q["policy"],tx["proof"],b"CRYPTOGENESIS/possession/v1\0"+canon(x))
        if kind == "recover":
            for policy in (policies[actor],backups[actor]):
                retired.update(digest("retired-money-key",k) for k in policy["keys"].values())
        signatures(backups.pop(actor) if kind == "recover" else policies[actor],tx["signatures"],m)
        if kind == "set_recovery":
            backups[actor] = q["policy"]
        elif kind == "recover":
            policies[actor] = q["policy"]
        else:
            if i == 2:
                expected = ("treasury","payee-0",100,9)
            elif i == 51:
                expected = ("founder","payee-0",1,9)
            else:
                check(47 <= i <= 50 and actor == roles[i-47], "one payment per reserve")
                claim = claims.pop(actor)
                discharged[actor] = dict(height=i,payment=digest("claim-payment",x))
                expected = (actor,claim["recipient"],claim["net"],claim["fee"])
            check((actor,q["to"],q["amount"],q["fee"]) == expected,"settlement")
            if actor in roles:
                spent[actor] += 109
            amounts[actor] -= q["amount"] + 9
            amounts[q["to"]] += q["amount"]
            reward,fraction = divmod(fraction + 9*3333,10000)
            amounts["fees"] += 9-reward
            for _ in range(reward):
                amounts[f"payee-{cursor}"] += 1
                cursor = (cursor+1)%4
    if i == 28:
        check(decision == "r31-wallet", "separate owner")
        signatures(q["replacement"],tx["proof"]["possession"],personal("wallet-possession"))
        signatures(g["founder_authority"]["continuity_book"]["plans"][2]["policy"],
                   tx["signatures"],personal("holder"))
        votes(gov,tx["approvals"],personal("governors"))
        for group in ("identity","custody"):
            votes(plan[group],tx["proof"][group],message("wallet-"+group))
        retired.update(digest("retired-money-key",k) for k in policies["founder"]["keys"].values())
        policies["founder"] = q["replacement"]
    chain.commit(block)
    s = chain.state
    a = s["founder_authority"]
    check(s["r31"]["retired_credentials"] == sorted(retired), "retirement history")
    check(s["r31"]["discharged"] == discharged, "once-only claims")
    check({k:v["balance"] for k,v in s["accounts"].items()} == amounts and sum(amounts.values()) == 10**18, "all balances")
    check(all(s["accounts"][k]["policy"] == v and s["accounts"][k].get("recovery") == backups.get(k)
              for k,v in policies.items()),"independent custody")
    if i == 1:
        vetoes = a["vetoes"]
        mandates = a["reserve_mandates"]
    for k in roles:
        check(a["reserve_mandates"][k] == dict(mandates[k],spent_atoms=spent[k]), "mandate continuity")
    check(vetoes and a["vetoes"] == vetoes and a["identity"] == g["founder_authority"]["identity"]
          and a["generation"] == (1 if i<27 else 2), "office")
    check(s["governors"] == gov and (s["fee_fraction"],s["reward_cursor"]) == (fraction,cursor),"roster and fees")
    tip = digest("block", b)
    print(i,decision,actor,"outstanding",len(claims),chain.state_commitment())
check(head["tip"] == chain.tip == tip and head["state"] == chain.state_commitment(), "terminal receipt")
check(len(retired)==18 and not claims and len(backups)==5 and s["r31"]["stopped"] and not a["permits"],"closure")
check(all(v["version"]==2 for v in policies.values()),"five distinct rekeys")
print("PASS", recovery.PROFILE, "52 certificates, 5 rekeys, 4 funded claims, 10^18 TEST atoms", spent)
print("CHECKPOINT",hashlib.sha256((root/"head.json").read_bytes()).hexdigest())
