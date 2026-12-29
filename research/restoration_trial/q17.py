"""Disposable Q17 history. Public certificates only. Keep outputs private."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from zipfile import ZipFile
from cryptogenesis import codec, crypto, ledger as L, wallet, founding37 as F


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    raw = path.read_bytes()
    data = codec.loads(raw)
    check(codec.canonical(data) == raw, "noncanonical evidence")
    return data


def replay(root, trust, height, ledger_type=F.TrialLedger):
    chain = ledger_type(read(root/"origin"), trust)
    for i in range(1, height+1):
        record = read(root/str(i))
        receipt = chain.commit(record["block"])
        check(receipt == record["receipt"] and F.status(chain.state["a27"]) == record["status"],
              "receipt or roster mismatch")
    return chain


def report(chain):
    balances = {k: a["balance"] for k, a in chain.state["accounts"].items()}
    check(balances == dict(human=97, agent=103, reserve=88, provider=12), "balances")
    b = chain.state["a27"]
    check((b["mode"], b["epoch"], len(b["seats"]), b["remaining"], b["due"]) ==
          ("G", 6, 5, 8, 0), "history")
    return dict(height=chain.height, tip=chain.tip, balances=balances, **F.status(b))


def run(root, build, ledger_type=F.TrialLedger, extend=None):
    root.mkdir()
    c = crypto.OpenSSLCrypto()
    people = ["human", "agent", "reserve", "provider"]
    validators = ["v1", "v2", "v3", "v4"]
    governors = ["gov-"+str(i) for i in range(1, 7)]
    keys = {n: wallet.new_keys(c, L.PQ_ONLY_ALGORITHMS)
            for n in people + validators + list(F.ROLES) + governors + ["backup", "fresh"]}
    policies = {n: L.make_policy(k.values()) for n, k in keys.items()}
    reviewers = ["review1", "review2", "review3"]
    owners = ["reserve", "provider"]

    def sign(n, m):
        return wallet.sign_message(c, keys[n], m)

    def approved(record, names):
        return {r: sign(record["data"]["seat"] if r == "accept" else r, F.message(r, record))
                for r in names}

    gen = L.make_genesis({n: dict(policy=policies[n], balance=0 if n == "provider" else 100)
                          for n in people}, {n: policies[n] for n in validators}, F.PROFILE, pq_only=True)
    x = dict(genesis=gen, roles={n: policies[n] for n in F.ROLES}, opening=4, budget=20,
             expiry=8, profile=F.PROFILE, scope=F.SCOPE, pins=F.opening.PINS, build=build)
    trust = dict(build=build, admitter=policies["admitter"], origin=codec.digest("instrument37", x))
    origin = dict(instrument=x, signatures=approved(x, ["admitter", "founder", "reserve"]+reviewers))
    (root/"origin").write_bytes(codec.canonical(origin))
    (root/"trust").write_bytes(codec.canonical(trust))
    chain = ledger_type(origin, trust, c)
    failures = {}
    founder = []

    def refuse(name, fn):
        before = (chain.tip, chain.state)
        try:
            fn()
        except L.LedgerError as e:
            failures[name] = str(e)
        else:
            raise ValueError("accepted "+name)
        check(before == (chain.tip, chain.state), "changed after refusal")

    def reject(name, item):
        refuse(name, lambda: chain.prepare_block([item]))

    def decision(action, data, names, until=None):
        body = chain.proposal(action, data, until)
        return dict(body=body, signatures=approved(body, names+reviewers))

    def appoint(i, until=None):
        seat = governors[i]
        return decision("appoint", dict(seat=seat, policy=policies[seat], control="group-"+seat,
            terms=F.TERMS, evidence="fixture-"+seat, eligible=True, voluntary=True,
            conflict=False, unlinked=True), ["founder", "accept"], until)

    def commit(amount, voters=None):
        return decision("commit", dict(amount=amount, capacity="B" if voters is None else "G",
                        purpose=F.SCOPE), owners + (["founder"] if voters is None else voters))

    def transfer(a, b, amount):
        body = chain.transaction("transfer", a, {"to": b, "amount": amount})
        return L.envelope(body, sign(a, L.tx_message(body)))

    def seal(item, interrupt=False):
        nonlocal chain
        body = chain.prepare_block([item])
        block = dict(body=body, certificate={v: sign(v, chain.finality_message(body))
                                             for v in validators[:3]})
        if interrupt:
            partial = deepcopy(block)
            del partial["certificate"]["v3"]
            refuse("interrupted finality", lambda: chain.commit(partial))
            chain = replay(root, trust, chain.height, ledger_type)
        receipt = chain.commit(block)
        if "founder" in item["signatures"]:
            founder.append(chain.height)
        (root/str(chain.height)).write_bytes(codec.canonical(
            dict(block=block, receipt=receipt, status=F.status(chain.state["a27"]))))

    refuse("foreign origin", lambda: F.TrialLedger(origin, dict(trust, origin="bad"), c))
    first = commit(4)
    for role in ["founder", "review1", "reserve", "provider"]:
        bad = deepcopy(first)
        del bad["signatures"][role]
        reject("missing "+role, bad)
    reject("over budget", commit(21))
    reject("unapproved reserve", transfer("reserve", "human", 1))
    for action in ["amend", "financial", "succession", "owner-override", "light", "adopt"]:
        reject(action, dict(body=chain.proposal(action, {}), signatures={}))
    seal(first)
    reject("duplicate", first)
    a = appoint(0, until=3)
    seal(transfer("human", "agent", 3))
    for field, value in [("voluntary", False), ("eligible", False), ("conflict", True),
                         ("unlinked", False), ("control", "review2"), ("remove", "gov-1")]:
        bad = deepcopy(a)
        bad["body"]["data"][field] = value
        reject(field, bad)
    bad = deepcopy(a)
    bad["signatures"]["accept"] = bad["signatures"]["founder"]
    reject("false acceptance", bad)
    seal(a)
    reject("partial constitution", decision("constitute", {}, governors[:1]))
    seal(commit(5))
    for i in range(1, 4):
        seal(appoint(i))
    unused = commit(1)
    # Separate expiry fixture. Never vote for two successors of the same parent.
    short = dict(x, expiry=1)
    short_origin = dict(instrument=short, signatures=approved(short, ["admitter", "founder", "reserve"]+reviewers))
    short_trust = dict(trust, origin=codec.digest("instrument37", short))
    probe = ledger_type(short_origin, short_trust, c)
    payment = probe.transaction("transfer", "agent", dict(to="human", amount=1))
    block = probe.prepare_block([L.envelope(payment, sign("agent", L.tx_message(payment)))])
    cert = {v: sign(v, probe.finality_message(block)) for v in validators[:3]}
    probe.commit(dict(body=block, certificate=cert))
    expired = probe.proposal("commit", unused["body"]["data"])
    refuse("expired B", lambda: probe.prepare_block([dict(body=expired, signatures=approved(
        expired, owners + ["founder"] + reviewers))]))
    reject("insufficient readiness", decision("constitute", {}, governors[:2]))
    transition = decision("constitute", {}, governors[:3])
    seal(transition, True)
    reject("repeated transition", transition)
    reject("unexecuted permit", unused)
    reject("retired B", commit(1))
    pending = commit(3, governors[:3])
    seal(appoint(4))
    reject("previous electorate", pending)
    reject("quorum loss", commit(3, governors[:3]))
    reject("duplicate vote", commit(3, governors[:3]+governors[:1]))
    reject("no revival", commit(3))
    seal(transfer("agent", "human", 1))
    seal(commit(3, governors[:4]))
    chain = replay(root, trust, chain.height, ledger_type)
    body = chain.transaction("set_recovery", "human", {"policy": policies["backup"]})
    seal(L.envelope(body, sign("human", L.tx_message(body)), sign("backup", L.proof_message(body))))
    body = chain.transaction("recover", "human", {"policy": dict(policies["fresh"], version=2)})
    seal(L.envelope(body, sign("backup", L.tx_message(body)), sign("fresh", L.proof_message(body))))
    reject("former signer", transfer("human", "agent", 1))
    keys["human"] = keys["fresh"]
    seal(transfer("human", "agent", 1))
    seal(transfer("reserve", "provider", 12))
    reject("repeat settlement", transfer("reserve", "provider", 12))
    initial = report(chain)
    if extend is not None:
        return extend(chain, root, trust, keys, failures, founder)
    return dict(result=initial, refusals=failures, founder_blocks=founder,
                founder_origin=True, external_independence="HOLD", adoption="HOLD")


if __name__ == "__main__":
    start = time.monotonic()
    mode, wheel, output = sys.argv[1:]
    root = Path(output)
    build = sha256(Path(wheel).read_bytes()).hexdigest()
    with ZipFile(wheel) as z:
        site = Path(F.__file__).resolve().parents[1]
        for name in z.namelist():
            check((site/name).read_bytes() == z.read(name), "installed "+name)
    if mode == "run":
        result = run(root, build)
    elif mode == "replay":
        trust = read(root/"trust")
        check(trust["build"] == build, "wrong build")
        result = report(replay(root, trust, 15))
    else:
        raise ValueError(mode)
    print(json.dumps(dict(observation=result, seconds=time.monotonic()-start), indent=2))
