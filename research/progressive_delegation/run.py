"""Run disposable TEST histories and compare normalized state and refusals."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from research.progressive_delegation import reader, policy as P, recovery_run as R
from cryptogenesis import ledger as L, crypto, wallet, codec
from pathlib import Path


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    raw = path.read_bytes()
    value = codec.loads(raw)
    check(codec.canonical(value) == raw, "noncanonical evidence")
    return value


def replay(path, origin, height, tip):
    chain = P.Trial(read(path/"origin"), origin, P.AMENDMENT)
    for h in range(1, height+1):
        record = read(path/str(h))
        receipt = chain.commit(record["block"])
        check(codec.canonical(dict(block=record["block"], state=chain.state, receipt=receipt))
              == codec.canonical(record), "unreproducible receipt or state")
    check(chain.tip == tip, "unexpected terminal certificate")
    return chain


def effects(state):
    """Compare roles, scopes, versions, accounting and obligations across different keys."""
    state = deepcopy(state)
    pd = state["pd"]
    pd["used_keys"] = len(pd["used_keys"])
    if pd["recovery"]["case"]:
        pd["recovery"]["case"] = "bound-case"

    def strip(value):
        if isinstance(value, dict):
            if set(value) == {"threshold", "keys", "version"}:
                value["keys"] = sorted(value["keys"])
            else:
                for v in value.values():
                    strip(v)
    strip(state)
    return sha256(codec.canonical(state)).hexdigest()


PERSONAL = dict(amount=1, fee=9, recipient="provider")


class Exercise:
    def __init__(self, root, profile):
        self.root = root
        root.mkdir(mode=0o700)
        self.keys, self.failures, self.events = {}, {}, []
        self.reviews, self.votes = list(P.REVIEWS[:3]), ["gov1", "gov2", "gov3"]
        self.c = crypto.OpenSSLCrypto()
        accounts = {n: dict(balance=amount, policy=self.new(n)) for n, amount in P.OPENING.items()}
        validators = {n: self.new(n) for n in P.VALIDATORS}
        x = dict(genesis=L.make_genesis(accounts, validators, profile, pq_only=True),
                 profile=profile, terms=P.TERMS, roles={n: self.new(n) for n in P.ROLES},
                 build=P.build(), edition=P.EDITION, amendment=P.AMENDMENT)
        self.origin = codec.digest("instrument-pd", x)
        origin = dict(instrument=x, signatures=self.approve(x, list(P.SIGNERS)+self.reviews))
        (root/"origin").write_bytes(codec.canonical(origin))
        self.chain = P.Trial(origin, self.origin, P.AMENDMENT, self.c)
        self.refuse("incorrect review commitment", lambda: P.Trial(origin, self.origin, "wrong"))
        self.refuse("incorrect origin", lambda: P.Trial(origin, "wrong", P.AMENDMENT))

    def new(self, name, version=1):
        check(name not in self.keys, "duplicate test signer "+name)
        self.keys[name] = wallet.new_keys(self.c, L.PQ_ONLY_ALGORITHMS)
        return L.make_policy(self.keys[name].values(), version=version)

    def approve(self, body, names):
        check(len(names) == len(set(names)), "duplicate fixture request")
        return {n: wallet.sign_message(self.c, self.keys[n], P.message(n, body)) for n in names}

    def item(self, action, data, names):
        body = self.chain.proposal(action, data)
        return dict(body=body, signatures=self.approve(body, names))

    def refuse(self, label, call):
        check(label not in self.failures, "duplicate refusal label")
        prior = (self.chain.height, self.chain.tip, self.chain.state)
        try:
            call()
        except L.LedgerError as exc:
            check(prior == (self.chain.height, self.chain.tip, self.chain.state), "partial commit")
            self.failures[label] = [self.chain.height, str(exc)]
            return str(exc)
        raise ValueError("unexpected approval of "+label)

    def reject(self, label, item):
        return self.refuse(label, lambda: self.chain.prepare_block([item]))

    def no(self, label, action, data, names):
        return self.reject(label, self.item(action, data, names))

    def restart(self):
        self.chain = replay(self.root, self.origin, self.chain.height, self.chain.tip)

    def do(self, action, data, names, interrupt=False):
        item = self.item(action, data, names)
        body = self.chain.prepare_block([item])
        votes = {v: wallet.sign_message(self.c, self.keys[v], self.chain.finality_message(body))
                 for v in P.VALIDATORS[:3]}
        if interrupt:
            self.refuse("incomplete finality", lambda: self.chain.commit(
                dict(body=body, certificate={n: votes[n] for n in ("v1", "v2")})))
            self.restart()
        block = dict(body=body, certificate=votes)
        receipt = self.chain.commit(block)
        state, h = self.chain.state, self.chain.height
        record = dict(block=block, receipt=receipt, state=state)
        (self.root/str(h)).write_bytes(codec.canonical(record))
        pd = state["pd"]
        self.events.append(dict(height=h, action=action, roles=sorted(names), mode=pd["mode"],
                                capacity=item["body"]["capacity"], seats=len(pd["seats"]), active=pd["recovery"]["active"],
                                frozen=pd["recovery"]["frozen"], effects=effects(state)))
        print(self.root.name, h, action, flush=True)
        return item

    def check_frozen(self):
        for name in ("founder", "personal", "treasury"):
            self.new(name)
        check(self.no("inactive strategic authority", "strategy", {"direction": "usurp"},
                      ["founder"]) == "Founder unavailable", "wrong refusal")
        check(self.no("blocked personal access", "personal", PERSONAL, ["personal"])
              == "custody unavailable", "wrong refusal")
        check(self.no("blocked institutional access", "pay", {"claim": "treasury-due"},
                      ["operator", "treasury"]+self.votes) == "custody unavailable", "wrong refusal")
        for name in ("founder", "personal", "treasury"):
            del self.keys[name]

    def appoint(self, i):
        data = dict(seat=f"gov{i}", policy=self.new("accept"), control=f"council-{i}",
                    eligible=True, voluntary=True, conflict=False, evidence=f"verified-{i}")
        roles = ["founder", "accept"] + self.reviews
        if i == 2:
            self.no("common control", "appoint", dict(data, control="council-1"), roles)
            self.no("interested nominee", "appoint", dict(data, conflict=True), roles)
            self.no("no holder consent", "appoint", data, ["founder"]+self.reviews)
            self.no("silent reviewer", "appoint", data, roles[:-1])
            self.no("duplicate seat", "appoint", dict(data, seat="gov1"), roles)
        self.do("appoint", data, roles)
        self.keys[data["seat"]] = self.keys.pop("accept")

    def assign(self, office, replacement=False):
        data = dict(office=office, control="service-"+str(self.chain.height), policy=self.new("accept"))
        roles = self.protected()+["accept"]
        if replacement:
            self.no("replacement without departure authority", "assign", data, roles)
            roles.append("holder")
        self.do("assign", data, roles)
        if replacement:
            self.keys["former"] = self.keys.pop("holder")
        self.keys["holder"] = self.keys.pop("accept")

    def protected(self):
        return ["founder", "operator"]+self.reviews+(self.votes if self.chain.state["pd"]["mode"] == "G" else [])

    def setup(self, payer, ref, cap, replace=False):
        name, purpose = "office-"+payer, P.PURPOSE[payer]
        if not replace:
            self.do("create", dict(office=name, purpose=purpose), self.protected())
        self.assign(name, replace)
        data = dict(id=ref, office=name, payer=payer, purpose=purpose, recipient="provider",
                    limit=120, cap=cap, until=75, report="certified-receipt", exit="preserve-earned")
        roles = self.protected()+[payer, "provider", "holder"]
        if ref == "initial":
            self.no("title cannot grant itself funds", "mandate", data, ["holder"])
            self.no("personal allocation excluded", "mandate", dict(data, payer="personal"), roles)
            self.no("wrong purpose", "mandate", dict(data, purpose="builders"), roles)
            self.no("no added delegation", "mandate", dict(data, delegate=True), roles)
            self.no("missing lawful custody", "mandate", data, [n for n in roles if n != payer])
        if ref == "second":
            self.no("aggregate funding reused", "mandate", dict(data, cap=2000), roles)
        self.do("mandate", data, roles)
        if ref in ("initial", "frontier"):
            more = dict(data, id=ref+"-expansion", cap=cap+1)
            self.no(ref+" Founder-only expansion", "mandate", more, ["founder"])
            self.no(ref+" holder-only expansion", "mandate", more, ["holder"])
            self.no(ref+" mandate rollover", "mandate", dict(data, until=76), roles)

    def invoice(self, ref, claim, amount=100):
        terms = self.chain.state["pd"]["mandates"][ref]["terms"]
        data = dict(id=ref, claim=claim, amount=amount, fee=9, recipient="provider", purpose=terms["purpose"])
        names = ["holder", "provider", terms["payer"]]+self.reviews
        names += self.votes if self.chain.state["pd"]["mode"] == "G" else ["founder"]
        return data, names


def exercise(root, profile, short=False):
    path = root/profile
    t = Exercise(path, profile)
    t.no("no fictional vote", "constitute", {}, ["operator"]+t.reviews)
    t.no("office cannot spend personal funds", "personal", PERSONAL, ["founder"])
    t.no("no issuance", "mint", {"amount": 1}, ["founder"])
    proof = t.item("strategy", dict(direction="invent"), ["founder"])
    del proof["signatures"]["founder"][L.PQ_ONLY_ALGORITHMS[1]]
    t.reject("one signature family", proof)
    t.no("no adoption", "adopt", {}, ["founder"])
    t.do("strategy", dict(direction="discover"), ["founder"])
    if short:
        t.appoint(1)
        t.do("terminate", {}, ["founder"])
        t.no("no revival", "terminate", {}, ["founder"])
        t.no("retired authority", "create", dict(office="a", purpose="discovery"), t.protected())
        R.exercise_opening(t)
        t.do("personal", PERSONAL, ["personal"])
        for i in (2, 3, 4):
            t.appoint(i)
        t.do("constitute", {}, ["operator"]+t.votes+t.reviews)
        return finish(t)

    R.exercise_opening(t)
    t.setup("treasury", "initial", 220)
    data, roles = t.invoice("initial", "early")
    t.no("no budget-only settlement", "pay", dict(claim="early"), ["operator", "treasury"])
    t.no("fee overflow", "order", dict(data, amount=112), roles)
    t.no("self benefit", "order", dict(data, recipient="personal"), roles)
    t.no("missing founding authorization", "order", data, roles[:-1])
    t.no("no debit without custody", "order", data, [n for n in roles if n != "treasury"])
    forged = t.item("order", data, roles)
    forged["body"]["capacity"] = "G"
    t.reject("caller-selected authority", forged)
    t.do("order", data, roles)
    t.do("execute", dict(claim="early"), ["holder", "operator"])
    paid = t.do("pay", dict(claim="early"), ["operator", "treasury"])
    t.restart()
    t.reject("lost receipt replay", paid)
    t.no("duplicate settlement", "pay", dict(claim="early"), ["operator", "treasury"])
    t.appoint(1)
    t.no("partial roster", "constitute", {}, t.reviews+["gov1", "operator"])
    t.no("partial vote", "order", t.invoice("initial", "partial")[0], roles[:-1]+["gov1"])
    t.do("order", *t.invoice("initial", "treasury-due"))
    t.no("per-mandate cumulative ceiling", "order", *t.invoice("initial", "excess", 1))
    t.do("execute", dict(claim="treasury-due"), ["holder", "operator"])
    t.setup("treasury", "second", 330, replace=True)
    t.no("old grant revoked", "order", *t.invoice("initial", "stale"))
    data, roles = t.invoice("second", "new")
    t.keys["former"], t.keys["holder"] = t.keys["holder"], t.keys["former"]
    t.no("retired holder key", "order", data, roles)
    t.keys["former"], t.keys["holder"] = t.keys["holder"], t.keys["former"]
    for i in (2, 3, 4):
        t.appoint(i)
    t.no("roster without readiness", "constitute", {}, t.reviews+["operator"]+t.votes[:2])
    obsolete = t.do("order", *t.invoice("second", "unused"))
    t.do("constitute", {}, t.reviews+["operator"]+t.votes, interrupt=True)
    t.reject("old founding permit", obsolete)
    t.no("no unused execution", "execute", dict(claim="unused"), ["holder", "operator"])
    t.no("one-way transition", "terminate", {}, ["founder"])
    t.no("no substitute after quorum loss", "order", data, roles)
    t.no("no substitution by operative", "strategy", {"direction": "usurp"}, ["holder"])
    t.no("accrued claim requires G", "pay", dict(claim="treasury-due"), ["operator", "treasury"])
    t.do("order", *t.invoice("second", "junior"))
    t.do("execute", dict(claim="junior"), ["holder", "operator"])
    t.no("senior priority", "pay", dict(claim="junior"), ["operator", "treasury"]+t.votes)
    t.do("veto", dict(id="second"), ["founder"])
    t.no("veto preserved", "order", *t.invoice("second", "vetoed"))
    t.do("revoke", dict(id="second"), t.protected()+["treasury"])
    del t.keys["holder"]
    for payer in ("frontier", "security", "ecosystem"):
        t.setup(payer, payer, 250)
        t.do("order", *t.invoice(payer, payer))
        t.do("execute", dict(claim=payer), ["holder", "operator"])
        if payer == "ecosystem":
            t.do("order", *t.invoice(payer, "unused-at-loss"))
        del t.keys["holder"]
    R.exercise(t)
    t.restart()
    t.no("post-recovery permit void", "execute", {"claim": "unused-at-loss"}, ["operator"])
    t.do("strategy", {"direction": "evolve"}, ["founder"])
    t.appoint(5)
    t.no("3 of 5 insufficient", "pay", dict(claim="treasury-due"), ["operator", "treasury"]+t.votes)
    t.votes.append("gov4")
    for ref in ("treasury-due", "junior", "frontier", "security", "ecosystem"):
        payer = "treasury" if ref in ("treasury-due", "junior") else ref
        t.do("pay", dict(claim=ref), ["operator", payer]+t.votes)
    t.do("personal", PERSONAL, ["personal"])
    t.no("personal overdraft", "personal", dict(PERSONAL, amount=P.OPENING["personal"]), ["personal"])
    t.no("old quorum cannot enact", "create", dict(office="x", purpose="builders"), t.protected()[:-1])
    t.no("governors cannot self-create", "create", dict(office="y", purpose="builders"), t.protected()[1:])
    t.no("repeat transition", "constitute", {}, ["operator"]+t.reviews+t.votes)
    t.no("no delegated successor", "appoint-successor", {}, t.votes)
    result = finish(t)
    expected = dict(P.OPENING)
    for payer in P.PURPOSE:
        expected[payer] -= 327 if payer == "treasury" else 109
    expected["personal"] -= 10
    expected.update(provider=601, fees=63)
    check(result["audit"]["accounts"] == expected, "unreconciled money")
    return result


def finish(t):
    origin, tip = t.origin, t.chain.tip
    t.keys.clear()
    t.restart()
    report = reader.audit(t.root, origin, tip)
    check(report["mode"] == "G" and report["supply"] == 10**18, "terminal state")
    return dict(audit=report, events=t.events, refusals=t.failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    root = args.destination
    root.mkdir(mode=0o700)
    short = root/"early-retirement"
    short.mkdir()
    with ProcessPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(exercise, d, p, d == short) for d in (root, short) for p in P.PROFILES]
        results = [job.result() for job in tasks]
    for directory, (a, b) in zip((root, short), (results[:2], results[2:])):
        check(a["events"] == b["events"] and a["refusals"] == b["refusals"], "parity mismatch")
        check(a["audit"]["origin"] != b["audit"]["origin"] and a["audit"]["tip"] != b["audit"]["tip"],
              "domains not isolated")
        for left, right in ((a, b), (b, a)):
            chain = P.Trial(read(directory/left["audit"]["profile"]/"origin"), left["audit"]["origin"], P.AMENDMENT)
            tx = read(directory/right["audit"]["profile"]/"1")["block"]["body"]["transactions"][0]
            try:
                chain.prepare_block([tx])
            except L.LedgerError as exc:
                check(str(exc) == "stale decision", "unexpected cross-domain result")
            else:
                raise ValueError("foreign authority accepted")
        print(directory, len(a["events"]), "matched steps and", len(a["refusals"]), "matched refusals")
    (root/"results.json").write_text(json.dumps(results, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
