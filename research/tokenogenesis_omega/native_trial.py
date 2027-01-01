"""Prospective review liquidity on disposable native TEST. See native-plan.md."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest
from qualification.native_history import NativeHistory, seal_reader
from qualification.tokenogenesis import evolution_native as base
from qualification.tokenogenesis.productive_native import config
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native, native_jobs, native_sdk

SOURCE = "e182f87cda44834c68e74d972fd1a9135703f575"
P, R, H, A, C = "client", "reviewer", "supporter", "arbiter", "network"
PRICES = (53, 56, 51, 47)
W = tuple(f"worker-{i}" for i in range(4))
RUNS = {"self": (12, 12), "advance": (2, 13), "cosign12": (2, 12),
        "cosign13": (2, 13), "withhold": (2, 12)}
FEE = 3
AMOUNT = sum(PRICES)
N = "tokenogenesis-review-financing-v1"


def need(test, message):
    if not test:
        raise ValueError(message)


def funding(method, reviewer, helper, consent=False, held=0):
    """Read-only four-Job comparison. Inputs are free TEST, never spending authority."""
    need(all(type(x) is int and x >= 0 for x in (reviewer, helper, held)), "invalid balances")
    need(method in ("self", "advance", "cosign") and type(consent) is bool, "unknown funding")
    gap = max(0, 4*FEE-reviewer)
    if not gap:
        cost, decisions, route = 0, 0, "self"
    elif method == "self":
        return {"decision": "HOLD", "reason": "reviewer cash", "gap": gap}
    elif method == "advance":
        cost, decisions, route = gap+FEE, 1, method
    else:
        decisions = (gap+FEE-1)//FEE
        cost, route = decisions*FEE, method
    cash = helper >= cost + held
    status = "HOLD" if cost and (not consent or not cash) else "COVERED_ONLY"
    return dict(decision=status, route=route, helper_debit=cost, helper_signatures=decisions,
                verdict_dependent=route == "cosign", network_fees=60+FEE*(route=="advance"))


def initial(case):
    review, support = RUNS[case]
    return {P: 231, R: review, H: support, A: 15, C: 0, **dict.fromkeys(W, 6)}


def terms(chain_id, i):
    slot = digest(N+"-slot", [chain_id, i])[:64]
    record = dict(job=native_jobs.bound_id(P, slot), capture_slot=slot, worker=W[i], reviewer=R,
                  arbiter=A, amount=PRICES[i], expires=60)
    return dict(record, spec=digest(N+"-spec", [record, "return certified commission seal", i]))


def proof(root, record, ordinal):
    seal = wallet.read_json(root/"seals"/f"{ordinal:08}.json")
    return dict(job=record["job"], spec=record["spec"], evidence=digest(N+"-retrieval", [record, seal]))


def produce(root, case):
    root.mkdir()
    (root/"seals").mkdir()
    crypto = StandardCrypto()
    balances = initial(case)
    roles = (*balances, *base.SEATS, *base.GOVERNORS)
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in roles}
    def policy(name):
        return ledger.make_policy(keys[name].values())
    genesis = ledger.make_genesis(
        {name: {"balance": amount, "policy": policy(name)} for name, amount in balances.items()},
        {name: policy(name) for name in base.SEATS}, N+"-"+case, pq_only=True,
        native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policy(name) for name in base.GOVERNORS},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": C, "registration": FEE, "transfer": FEE},
        native_compute={**config(), "fee_sponsorship": native.FEE_SPONSORSHIP})
    session = SealingFixture(StandardNativeLedger(genesis, crypto), base.SEATS, keys)
    wallet.write_json(root/"genesis.json", genesis)
    def sign(name, msg):
        return wallet.sign_message(crypto, keys[name], msg)
    def send(actor, action, data, payer=None, stop=False):
        chain = session.ledger
        if action == "transfer":
            tx = chain.transaction(action, actor, data)
        else:
            info = native_sdk.proposal(chain, actor, action, data, fee_sponsor=payer)
            tx = chain.transaction("compute", actor, info["payload"])
        need(tx["payload"]["fee"] == FEE, "unexpected fee")
        packet = ledger.envelope(tx, sign(actor, ledger.tx_message(tx)),
                                 proof=sign(payer, ledger.fee_sponsor_message(tx)) if payer and not stop else {})
        before = chain.state_commitment()
        if stop:
            try:
                session.include(packet)
            except ledger.LedgerError as error:
                need(before == session.ledger.state_commitment() and chain.tip == session.ledger.tip,
                     "refused co-signature changed state")
                print("withheld proof refused", str(error), file=sys.stderr)
                return
            raise ValueError("fee payment without approval")
        session.include(packet)
        wallet.write_json(root/"seals"/f"{session.ledger.height:08}.json", session.seals[-1])

    route = case if case in ("advance", "self") else "cosign"
    need(funding(route, balances[R], balances[H], consent=True)["decision"] == "COVERED_ONLY", "uncovered")
    if case == "advance":
        send(H, "transfer", {"to": R, "amount": 10})
    records = [terms(session.ledger.chain_id, i) for i in range(4)]
    for record in records:
        send(P, "job_commission", record)
    for i, record in enumerate(records):
        ordinal = i+1+(case=="advance")
        claim = proof(root, record, ordinal)
        send(W[i], "job_submit", claim)
        need(claim == proof(root, record, ordinal), "unreproduced seal")
        verdict = {**claim, "verdict": digest(N+"-accepted", claim)}
        send(R, "job_review", {**verdict, "approve": True}, H if route=="cosign" else None, case=="withhold")
        if case == "withhold":
            break
        send(P, "job_accept", verdict)
        send(W[i], "job_settle", {"job": record["job"]})
    final = session.ledger
    wallet.write_json(root/"pin.json", dict(source=SOURCE, chain_id=final.chain_id, tip=final.tip,
                                             state_root=final.state_commitment(), height=final.height))


def verify(root, case):
    """Use fresh keyless replay plus a separate event-accounting model."""
    genesis = wallet.read_json(root/"genesis.json")
    pin = wallet.read_json(root/"pin.json")
    need(pin["source"] == SOURCE and genesis["name"] == N+"-"+case and
         genesis["native_asset"] == {"symbol":"TEST", "decimals":0} and "financial_authority" not in genesis,
         "out of scope")
    read = seal_reader(root/"seals")
    cash = initial(case)
    supply = sum(cash.values())
    need({k:v["balance"] for k,v in genesis["accounts"].items()} == cash, "genesis balances")
    expect = []
    if case=="advance":
        expect.append(("transfer", H, H, {"amount":10, "to":R}, 0))
    records = [terms(pin["chain_id"], i) for i in range(4)]
    expect.extend(("job_commission",P,P,rec,rec["amount"]) for rec in records)
    for i, rec in enumerate(records):
        claim = proof(root, rec, i+1+(case=="advance"))
        approved = {**claim, "verdict":digest(N+"-accepted", claim)}
        expect.append(("job_submit", W[i], W[i], claim, 0))
        if case=="withhold":
            break
        expect.extend([("job_review",R,H if case.startswith("cosign") else R,{**approved,"approve":True},0),
                       ("job_accept",P,P,approved,0),
                       ("job_settle",W[i],W[i],{"job":rec["job"]},-PRICES[i])])
    escrow = peak = paid = 0
    need(len(expect)==pin["height"]==len(list((root/"seals").glob("*.json"))), "history length")
    with closing(NativeHistory(genesis,pin["chain_id"],read,backend=base.KeylessCrypto())) as history:
        for h,(kind,actor,payer,item,delta) in enumerate(expect,1):
            block=read(h)["native_block"]
            tx, = block["body"]["transactions"]
            body=tx["body"]
            data=body["payload"]
            need(body["actor"]==actor and data["fee"]==FEE and
                 data.get("fee_sponsor",{}).get("account",actor)==payer, "payer or fee")
            cash[payer]-=FEE
            cash[C]+=FEE
            if kind=="transfer":
                need(body["kind"]==kind and all(data[k]==v for k,v in item.items()), "advance")
                cash[H]-=10
                cash[R]+=10
            else:
                need(body["kind"]=="compute" and data["action"]==kind and data["input"]==item, "changed duty")
                if delta>0:
                    cash[P]-=delta
                elif delta<0:
                    cash[actor]-=delta
                    paid-=delta
                escrow+=delta
                peak=max(peak,escrow)
            chain,_=history.advance(h, ledger.block_id(block["body"]))
            state=chain.state
            need(chain.quorum==3 and len(block["certificate"])==3 and
                 cash=={k:v["balance"] for k,v in state["accounts"].items()} and
                 all(v["policy"]==genesis["accounts"][k]["policy"] for k,v in state["accounts"].items()) and
                 min(cash.values())>=0 and sum(cash.values())+escrow==supply and
                 sum(v["escrow"] for v in state["compute"]["jobs"].values())==escrow,"balance or ownership")
        need(chain.tip==pin["tip"] and chain.state_commitment()==pin["state_root"], "wrong terminal state")
        settled = sum(v["status"]=="settled" for v in state["compute"]["jobs"].values())
        need((settled,paid,escrow)==((0,0,207) if case=="withhold" else (4,207,0)), "service reconciliation")
    return dict(case=case, height=len(expect), settled=settled, fees=cash[C], gross=paid, escrow=escrow,
                peak_escrow=peak, cash=cash, supply=supply, helper_signatures=1 if case=="advance" else
                (4 if case.startswith("cosign") else 0), keyless=True, pin_sha256=sha256((root/"pin.json").read_bytes()).hexdigest(),
                certified_bytes=sum(f.stat().st_size for f in (root/"seals").glob("*.json")))


if __name__=="__main__":
    need(subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip()==SOURCE, "wrong checkout")
    path=Path(sys.argv[2])
    case=sys.argv[3]
    need(case in RUNS and sys.argv[1] in ("produce","verify"), "choose produce/verify and a declared case")
    if sys.argv[1]=="produce":
        produce(path,case)
    print(json.dumps(verify(path,case),sort_keys=True))
