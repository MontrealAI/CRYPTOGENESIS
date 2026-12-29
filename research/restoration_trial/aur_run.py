"""Installed, signer-local demonstration. Only signed public records leave memory."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from cryptogenesis import codec, ledger as L, node, wallet, wallet_sdk as sdk
from q17 import F, check, read, run
import aurarchy as A
from aurarchy import Companion, E, aur_cases

R = ["review1", "review2", "review3"]
G = ["gov-"+str(i) for i in range(1, 6)]
ALL = G[:4]+R
BASIS = ["founder", "admitter", "provider", "reserve"]
CHARTER = BASIS + ["human"] + G[1:] + R


def summary(chain):
    s = chain.state
    a, b = s["aur"], s["a27"]
    money = {k:v["balance"] for k,v in s["accounts"].items()}
    check(money == dict(human=96, agent=104, provider=17, reserve=83), "balances")
    check(b["mode"] == "G" and b["remaining"] == 3 and b["due"] == 0 and len(b["seats"]) == 5,
          "funding and electorate")
    check(s["a28"]["active"] == "watch1" and a["report"] == "reuse" and a["generation"] == 4
          and not a["permit"] and a["result"]["booked"] == 0 and a["missions"]["horizon"] == G[3]
          and set(a["missions"]) == set(A.MISSIONS), "history")
    return dict(tip=chain.tip, height=chain.height, balances=money, **F.status(b))


def extend(chain, root, trust, keys, refusals, founder, continuation=None):
    c = chain.crypto
    keys["watch1"] = wallet.new_keys(c, L.PQ_ONLY_ALGORITHMS)

    class Store(node.Store):
        class _ledger_type(type(chain)):
            def __init__(self, genesis, crypto=None):
                super().__init__(genesis, trust, crypto)

    def start():
        return Store(root.parent/"observer", read(root/"origin"), validator="v1", keys=keys["v1"], crypto=c)

    store = start()
    for i in range(1, chain.height+1):
        row = read(root/str(i))
        check(store.commit(row["block"]) == row["receipt"], "receipt")
    check(store.ledger.tip == chain.tip, "continuous history")

    def sign(name, msg):
        return wallet.sign_message(c, keys[name], msg)

    def proposal(action, data, roles):
        body = store.ledger.proposal(action, data, store.ledger.height+10)
        if action in E.GOV:
            body["kind"] = "a28"
        def signer(role):
            return data.get("seat", "watch1") if role in ("accept","ready","holder") else role
        return dict(body=body, signatures={r:sign(signer(r), F.message(r, body)) for r in roles})

    def refuse(label, item, reason):
        before = (store.ledger.tip, store.ledger.state)
        try:
            store.ledger.prepare_block([item])
        except L.LedgerError as exc:
            check(label not in refusals and reason in str(exc), (label,str(exc)))
            refusals[label] = str(exc)
        else:
            raise ValueError("accepted "+label)
        check((store.ledger.tip,store.ledger.state) == before, "partial effect")

    def seal(item, restart=False):
        nonlocal store
        body = store.ledger.prepare_block([item])
        vote = store.vote(body)
        if restart:
            store.close()
            store = start()
            check(store.vote(body) == vote, "durable signer lock")
        cert = {v:sign(v,store.ledger.finality_message(body)) for v in ("v2","v3")}
        cert["v1"] = vote["signatures"]
        block = dict(body=body,certificate=cert)
        receipt = store.commit(block)
        h = store.ledger.height
        if "founder" in item["signatures"]:
            founder.append(h)
        (root/str(h)).write_bytes(codec.canonical(
            dict(block=block,receipt=receipt,status=F.status(store.ledger.state["a27"]))))
        check(store.commit(block)["already_committed"], "idempotence")

    def pay(actor, dest, amount):
        ledger = store.ledger
        rev = sdk.prepare(ledger, "transfer", actor, dict(to=dest,amount=amount))
        req, approval = rev["request"], rev["review"]["request_id"]
        parts = [sdk._fragment(ledger,req,approval,key,"authorize") for key in keys[actor].values()]
        return sdk.assemble(ledger,req,approval,parts)["envelope"]

    def assign(i, names):
        seat = G[i]
        data = A.assignment(store.ledger.state,seat,names.split())
        return proposal("aur-assign",data,["founder","accept"]+R+[g for g in G if g != seat])

    def mandate(duration=20):
        return proposal("aur-charter",A.charter(store.ledger.state,store.ledger.height+duration),CHARTER)

    def simulation(n):
        return proposal("aur-run",dict(version=n,output=aur_cases.solar()),["agent"])

    try:
        initial = assign(0,"noesis")
        bad = deepcopy(initial)
        bad["signatures"]["gov-1"] = sign("gov-1", F.message("gov-1",bad["body"]))
        refuse("own appointment vote",bad,"recused")
        bad = deepcopy(initial)
        del bad["signatures"]["gov-2"]
        refuse("shrinking denominator",bad,"Governor quorum")
        bad = deepcopy(initial)
        bad["signatures"]["founder"] = sign("agent",F.message("founder",bad["body"]))
        refuse("forged establishment",bad,"signature")
        bad = deepcopy(initial)
        bad["body"]["data"]["scope"] = "spend"
        refuse("power from title",bad,"assignment scope")
        refuse("author as verifier",assign(0,"noesis veritas"),"compatibility")
        refuse("duplicate label",assign(0,"axiom axiom"),"compatibility")
        bad = deepcopy(initial)
        bad["body"]["data"]["control"] = "agent"
        refuse("inconsistent controller",bad,"assignment scope")
        bad = deepcopy(initial)
        bad["body"]["data"]["consent"] = False
        refuse("no portfolio consent",bad,"assignment scope")
        bad = deepcopy(initial)
        del bad["signatures"]["accept"]
        refuse("holder assent absent",bad,"capacity")
        seal(initial)
        refuse("obsolete portfolio",initial,"stale")
        seal(assign(0,"noesis horizon"))
        seal(assign(1,"plenum"))
        seal(assign(2,"veritas"))
        seal(assign(3,"praxis aeon"))
        seal(assign(4,"axiom concord"))
        refuse("take occupied lead",assign(3,"praxis aeon horizon"),"incumbent")
        refuse("no mandate",simulation(1),"stopped")
        plan = E.plan(1,"watch1","")
        refuse("software creates office",proposal("establish",plan,["agent"]),"capacity")
        seal(proposal("establish",plan,BASIS+ALL))
        holder = dict(office="watch1",control="fixture-watch1",voluntary=True,conflict=False,
                      policy=L.make_policy(keys["watch1"].values()),evidence="exam-watch1")
        seal(proposal("enroll",holder,["founder","accept"]+ALL))
        seal(proposal("activate",dict(office="watch1"),["ready","admitter"]+ALL))
        first = mandate(3)
        for role in ("human","reserve","provider","admitter","review1","gov-2"):
            bad = deepcopy(first)
            del bad["signatures"][role]
            refuse("mandate missing "+role,bad,"quorum" if role in ("review1","gov-2") else "capacity")
        bad = deepcopy(first)
        bad["signatures"]["gov-2"] = bad["signatures"]["gov-3"]
        refuse("single voter counted twice",bad,"signature")
        bad = deepcopy(first)
        bad["signatures"]["gov-1"] = sign("gov-1",F.message("gov-1",bad["body"]))
        refuse("inventor conflict",bad,"recused")
        bad = deepcopy(first)
        bad["body"]["data"]["limits"]["purchase"] = True
        refuse("purchase disguised as research",bad,"case terms")
        bad = deepcopy(first)
        bad["body"]["data"]["route"] = "A"
        refuse("material scope called routine",bad,"case terms")
        seal(first)
        store.ledger.prepare_block([simulation(1)])  # executable before veto
        scope = dict(case="wing",version=1)
        seal(proposal("aur-veto",scope,["founder"]))
        check(store.ledger.height+1 <= first["body"]["data"]["expires"], "veto test too late")
        refuse("execution under veto",simulation(1),"stopped")
        seal(pay("human","agent",1))
        seal(proposal("aur-withdraw",scope,["founder"]))
        check(not store.ledger.state["aur"]["permit"], "expired reservation released")
        seal(mandate())
        seal(proposal("aur-suspend",dict(case="wing",version=2),["founder"]))
        refuse("suspended",simulation(2),"stopped")
        seal(mandate())
        seal(proposal("aur-revoke",dict(case="wing",version=3),["human"]))
        refuse("principal revoked",simulation(3),"stopped")
        seal(mandate())
        refuse("retired permit",simulation(1),"outside simulation")
        refuse("subdelegation",proposal("aur-run",dict(version=4,delegate="clone"),["agent"]),"outside simulation")
        refuse("agent elevates scope",proposal("aur-run",dict(version=4,output=dict(
            aur_cases.solar(),purchase=True)),["agent"]),"outside simulation")
        seal(simulation(4),restart=True)
        refuse("clone repeats run",simulation(4),"exhausted")
        seal(assign(0,"noesis"))
        seal(assign(3,"praxis aeon horizon"))
        check(store.ledger.state["a27"]["due"] == 5, "unpaid commitments")
        refuse("overdraw",proposal("commit",dict(capacity="G",amount=4,purpose=F.SCOPE),
                                    ["reserve","provider"]+ALL),"integer")
        study = aur_cases.governance()
        seal(proposal("aur-recommend",study,["agent"]))
        change = dict(study=A.commitment(study),change="one report, two judgments",fallback="unchanged")
        refuse("AI self approval",proposal("aur-reuse",change,["agent"]),"capacity")
        refuse("remove scrutiny",proposal("aur-reuse",dict(change,change="no review"),ALL+["admitter"]),"protection")
        refuse("redundant office",proposal("aur-reuse",dict(change,change="new office"),
                                           ALL+["admitter"]),"protection")
        refuse("reuse missing review",proposal("aur-reuse",change,G[:4]+["admitter"]),"review quorum")
        seal(proposal("aur-reuse",change,ALL+["admitter"]))
        due = pay("reserve","provider",5)
        seal(due)
        refuse("repeated settlement",due,"accrued")
        check(store.db.execute("PRAGMA integrity_check").fetchone()==("ok",), "store")
        observed = summary(store.ledger)
        if continuation:
            observed = continuation(lambda: store.ledger, proposal, seal, refuse, pay, assign, sign)
            check(store.db.execute("PRAGMA integrity_check").fetchone()==("ok",), "successor store")
        return dict(result=observed,founder_blocks=founder,refusals=refusals,
                    scope="one operator, synthetic identities and obligations",formal="HOLD")
    finally:
        store.close()


def cold(root, trust, n, ledger_type=Companion, report=summary):
    chain = ledger_type(read(root/"origin"), trust)
    history, decisions = [], []
    for i in range(1,n+1):
        row = read(root/str(i))
        block = row["block"]
        receipt = chain.commit(block)
        state = chain.state
        a,b = state["aur"], state["a27"]
        check(receipt == row["receipt"] and row["status"] == F.status(b), "receipt")
        item, = block["body"]["transactions"]
        tx = item["body"]
        action = tx.get("action",tx["kind"])
        history.append(dict(height=i,action=action,founder="founder" in item["signatures"],
                            mode=b["mode"],seats=len(b["seats"]),due=b["due"],missions=a["missions"]))
        if "action" in tx:
            detail = tx["data"]
            decisions.append(dict(height=i,action=action,roles=sorted(item["signatures"]),
                                  leads=detail.get("leads",{}),detail=detail))
    return report(chain), history, decisions


if __name__ == "__main__":
    mode, wheel, path = sys.argv[1:]
    root = Path(path)
    check(sha256(Path(wheel).read_bytes()).hexdigest() == A.WHEEL, "R3.8 wheel")
    with ZipFile(wheel) as z:
        site = Path(E.__file__).resolve().parents[1]
        for name in z.namelist():
            check((site/name).read_bytes() == z.read(name), "installed "+name)
    manifest = A.manifest()
    build = A.commitment(manifest)
    if mode == "run":
        (root.parent/"companion.json").write_bytes(codec.canonical(manifest))
        result = run(root,build,Companion,extend)
    elif mode == "replay":
        trust = read(root/"trust")
        check(read(root.parent/"companion.json") == manifest and trust["build"] == build, "binding")
        observed = json.loads((root.parent/"run.json").read_text())["observation"]
        result,history,decisions = cold(root,trust,observed["result"]["height"])
        check(result == observed["result"], "reconstruction")
        viewer = dict(history=history,decisions=decisions,refusals=observed["refusals"],
                      origin=trust["origin"],tip=result["tip"],build=build,source=A.BASE,
                      proposal=A.REFERENCE,solar=aur_cases.solar(),governance=aur_cases.governance())
        (root.parent/"viewer.json").write_text(json.dumps(viewer,indent=2))
    else:
        raise ValueError("command")
    print(json.dumps(dict(observation=result),indent=2))
