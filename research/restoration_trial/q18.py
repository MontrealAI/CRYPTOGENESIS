"""Q17 and Q18 on one installed native chain, with local custody fixtures."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import time
from zipfile import ZipFile
from cryptogenesis import codec, ledger as L, wallet, wallet_sdk as sdk, node, evolution38 as E
from q17 import F, check, read, replay, run

R = ["review1", "review2", "review3"]
G = ["gov-"+str(i) for i in range(1, 5)]
CREATE = ["founder", "reserve", "provider", "admitter"] + G + R
ENROLL = ["founder", "accept"] + G + R
DEPLOY = ["ready", "admitter"] + G + R


def summary(chain):
    s = chain.state
    a, b = s["a28"], s["a27"]
    balances = {k: v["balance"] for k, v in s["accounts"].items()}
    check(balances == dict(reserve=80, provider=20, human=96, agent=104), "settlement")
    stages = {k: v["stage"] for k,v in a["offices"].items()}
    check(stages == {"watch1": "retired", "watch2": "active"} and a["active"] == "watch2"
          and not a["dispute"] and not a["pending"] and b["mode"] == "G"
          and b["remaining"] == b["due"] == 0 and len(b["seats"]) == 5, "lifecycle")
    return dict(height=chain.height, tip=chain.tip, offices=stages, balances=balances, **F.status(b))


def extend(chain, root, trust, keys, refusals, founder):
    check([E.select(E.compare(1, absent=n)) for n in range(3)] ==
          ["reuse", "candidate", "hold"], "comparison must preserve simpler alternatives")
    c = chain.crypto
    for name in ("watch1", "watch2"):
        keys[name] = wallet.new_keys(c, L.PQ_ONLY_ALGORITHMS)
    origin = read(root/"origin")

    class Installed(node.Store):
        class _ledger_type(E.Evolution):
            def __init__(self, genesis, crypto=None):
                super().__init__(genesis, trust, crypto)

    def start():
        return Installed(root.parent/"node", origin, validator="v1", keys=keys["v1"], crypto=c)

    store = start()
    for i in range(1, 16):
        row = read(root/str(i))
        check(store.commit(row["block"]) == row["receipt"], "node history")
    check(store.ledger.tip == chain.tip, "opening tip")

    def sign(name, msg):
        return wallet.sign_message(c, keys[name], msg)

    def proposal(action, data, roles):
        body = store.ledger.office(action, data, store.ledger.height+2)
        def identity(role):
            if role in ("ready", "accept", "holder"):
                return data["office"]
            if role == "outgoing":
                return data["predecessor"]
            return role
        return dict(body=body, signatures={r: sign(identity(r), F.message(r, body)) for r in roles})

    def payment(actor, dest, value):
        ledger = store.ledger
        review = sdk.prepare(ledger, "transfer", actor, dict(to=dest, amount=value))
        req, approval = review["request"], review["review"]["request_id"]
        fragments = [sdk._fragment(ledger, req, approval, k, "authorize") for k in keys[actor].values()]
        return sdk.assemble(ledger, req, approval, fragments)["envelope"]

    def refuse(label, item, reason):
        before = store.ledger.state
        try:
            store.ledger.prepare_block([item])
        except L.LedgerError as exc:
            check(reason in str(exc), (label, str(exc)))
            refusals[label] = str(exc)
        else:
            raise ValueError(label)
        check(store.ledger.state == before, "partial effect")

    def seal(item, restart=False):
        nonlocal store
        body = store.ledger.prepare_block([item])
        vote = store.vote(body)
        if restart:
            store.close()
            store = start()
            check(store.vote(body) == vote, "durable vote")
        cert = {v: sign(v, store.ledger.finality_message(body)) for v in ["v2", "v3"]}
        cert["v1"] = vote["signatures"]
        block = dict(body=body, certificate=cert)
        receipt = store.commit(block)
        h = store.ledger.height
        if "founder" in item["signatures"]:
            founder.append(h)
        (root/str(h)).write_bytes(codec.canonical(dict(block=block, receipt=receipt,
            status=F.status(store.ledger.state["a27"]))))
        check(store.commit(block)["already_committed"], "idempotent recovery")

    try:
        for level, name, previous in [(1, "watch1", ""), (2, "watch2", "watch1")]:
            plan = E.plan(level, name, previous)
            roles = CREATE + (["outgoing"] if previous else [])
            establish = proposal("establish", plan, roles)
            if not previous:
                for role in ("founder", "reserve", "provider", "admitter", "review1", "gov-1"):
                    bad = deepcopy(establish)
                    del bad["signatures"][role]
                    refuse("absent "+role, bad, "quorum" if role in ("review1", "gov-1") else "capacity")
                bad = deepcopy(establish)
                bad["signatures"]["founder"] = sign("agent", F.message("founder", bad["body"]))
                refuse("agent as Founder", bad, "signature")
                refuse("redundant design", proposal("establish", dict(plan, comparison={}), roles), "design")
                refuse("expand by label", proposal("establish", dict(plan, purpose="custody"), roles), "design")
                refuse("unestablished", proposal("activate", dict(office=name), DEPLOY), "pending")
            else:
                refuse("outgoing consent", proposal("establish", plan, CREATE), "capacity")
            seal(establish)
            refuse(name+" replay", establish, "stale")
            refuse(name+" no enrollment", proposal("activate", dict(office=name), DEPLOY), "enrolled")
            data = dict(office=name, control="lab-"+name, voluntary=True, conflict=False,
                        policy=L.make_policy(keys[name].values()), evidence="exam-"+name)
            for key, val, msg in [("control", "review1", "control"), ("voluntary", False, "eligibility"),
                                  ("conflict", True, "eligibility")]:
                refuse(name+" "+key, proposal("enroll", dict(data, **{key:val}), ENROLL), msg)
            seal(proposal("enroll", data, ENROLL))
            finding = dict(office=name, finding="disputed-"+name)
            refuse(name+" premature", proposal("contest", finding, ["holder"]), "inactive")
            seal(proposal("activate", dict(office=name), DEPLOY), restart=bool(previous))
            if previous:
                refuse("retired", proposal("contest", dict(finding, office=previous), ["holder"]), "inactive")
            seal(proposal("contest", finding, ["holder"]))
            refuse(name+" remove during refusal", proposal("establish", plan, roles), "pending")
            body = store.ledger.proposal("commit", dict(amount=1, purpose=F.SCOPE, capacity="G"))
            refuse(name+" scoped hold", dict(body=body, signatures={}), "under review")
            remedy = dict(finding, decision="corrected")
            refuse(name+" self-review", proposal("resolve", remedy, ["holder"]), "capacity")
            if not previous:
                seal(payment("human", "agent", 1))
            else:
                check(store.ledger.state["a27"]["due"] == 8, "accrued rights")
                seal(payment("reserve", "provider", 8))
            seal(proposal("resolve", remedy, R+G))
        check(store.db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "node database")
        blocks = [read(root/str(h))["block"] for h in range(1, store.ledger.height+1)]
        activity = sdk.activity(reversed(blocks), "human")["entries"]
        check([r["height"] for r in activity] == [20,14,13,12,10,2], "wallet history")
        for record in activity:
            cert = sdk.certify(blocks, record["id"])
            check(cert["block_id"] == record["block_id"] and cert["chain_id"] == store.ledger.chain_id,
                  "wallet receipt")
        return dict(wallet=activity, result=summary(store.ledger), founder_blocks=founder, refusals=refusals,
                    scope="single operator, synthetic observations, unsigned TEST only", formal="HOLD")
    finally:
        store.close()


if __name__ == "__main__":
    start = time.monotonic()
    mode, wheel, path = sys.argv[1:]
    root = Path(path)
    build = hashlib.sha256(Path(wheel).read_bytes()).hexdigest()
    with ZipFile(wheel) as z:
        site = Path(E.__file__).resolve().parents[1]
        for name in z.namelist():
            check((site/name).read_bytes() == z.read(name), "installed "+name)
    if mode == "run":
        result = run(root, build, E.Evolution, extend)
    elif mode == "replay":
        trust = read(root/"trust")
        check(trust["build"] == build, "different wheel")
        result = summary(replay(root, trust, 27, E.Evolution))
    else:
        raise ValueError(mode)
    print(json.dumps(dict(observation=result, seconds=time.monotonic()-start), indent=2))
