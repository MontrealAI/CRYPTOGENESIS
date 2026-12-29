"""Two installed wheels, three profiles, fresh in-memory signers, no server, activation or external wallet.

Compare RC9's *ordinary four-Governor rehearsal* with a disposable stock ledger
using the SOV denomination. Neither is TEST-Y or a sealed financial candidate.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve()
PINS = {"rc9": "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa",
        "stock": "aaf5fb15362e7c1ef7ff0a4637cb7581a7639e736319f8e0d83846794ca1484c"}
# Independent expected atoms, not derived from either installed package.
OPEN = {"frontier-reserve": 500000000000000000, "network-security": 200000000000000000,
        "ecosystem": 150000000000000000, "treasury": 97800000000000000, "founder": 52200000000000000}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return sha256(data).hexdigest()


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def worker(which):
    from cryptogenesis import submission, codec, founder_authority as office, ledger as L, wallet, reserve_mandates as rm
    from cryptogenesis.crypto import OpenSSLCrypto
    crypto = OpenSSLCrypto()
    validators, governors, payees = ([f"{r}-{i}" for i in range(4)] for r in ("val", "gov", "pay"))
    names = [*OPEN, "fees", "buyer", "holder", "next", "agent", "guardian", "restored",
             "review1", "review2", "review3", "review4", "affected", "val-0b", *validators, *governors, *payees]
    keys = {n: wallet.new_keys(crypto, L.PQ_ONLY_ALGORITHMS) for n in names}
    policies = {n: L.make_policy(k.values()) for n, k in keys.items()}
    symbols = {}
    for n, policy in policies.items():
        for suite, public in policy["keys"].items():
            symbols[public] = "public/" + n + "/" + suite
            symbols[codec.digest("former-founder-key-v1", public)] = "revoked/" + n + "/" + suite
            symbols[codec.digest("revoked-validator-key", public)] = "seat-retired/" + n + "/" + suite
    check(len(symbols) == 6 * len(names), "distinct PQ roles")
    evidence = codec.digest("parity-test-only", "no-financial-or-institutional-authority")
    if which == "rc9":
        from cryptogenesis import constitutional_test as ct
        profile = dict(name=ct.NAME, constitutional_test=ct.instrument())
        unit = "TEST"
    else:
        # An opaque fixture commitment, with no authority file, activation record or seal.
        profile = dict(name="Offline rule comparison only", financial_authority=evidence)
        unit = "SOV"
    balances = {**OPEN, **dict.fromkeys(["buyer", "fees", *payees], 0)}
    mandates = {n: dict(purpose=codec.digest("review-only", n), recipients=["buyer"],
                        total_atoms=200, per_payment_atoms=110, from_height=1, through_height=20)
                for n in rm.ROLES}
    genesis = L.make_genesis(
        {n: {"balance": b, "policy": policies[n]} for n, b in balances.items()},
        {n: policies[n] for n in validators}, governors={n: policies[n] for n in governors},
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        native_asset={"symbol": unit, "decimals": 9},
        native_fees={"collector": "fees", "transfer": 9, "registration": 14},
        validator_economics={"share_bps": 3333, "payees": dict(zip(validators, payees, strict=True))},
        founder_authority={"schema": rm.SCHEMA, "identity": "holder", "policy": policies["holder"],
                           "allocation_accounts": {n: n for n in OPEN}, rm.FIELD: mandates}, **profile)
    ledger = L.Ledger(genesis, crypto)
    steps, reasons, seals = [], {}, []
    gross = 0

    def norm(v):
        if type(v) is str:
            return symbols.get(v, v)
        if type(v) is list:
            return [norm(x) for x in v]
        if type(v) is dict:
            return {norm(k): sorted(norm(x)) if k in ("revoked_keys", "revoked_validator_keys") else norm(x) for k, x in v.items()}
        return v

    def observe(label, verdict):
        state = ledger.state
        actual = {n: row["balance"] for n, row in state["accounts"].items()}
        check(actual == balances and sum(actual.values()) == 10**18, "independent balance oracle " + label)
        steps.append(dict(case=label, result=verdict, height=ledger.height,
                          normalized_state=digest(encoded(norm(state))), balances=actual,
                          mandates={r: m["spent_atoms"] for r, m in state[office.FIELD][rm.FIELD].items()},
                          fee_fraction=state["fee_fraction"], reward_cursor=state["reward_cursor"]))

    def deny(label, operation):
        before = ledger.height, ledger.tip, ledger.state_commitment()
        try:
            operation()
        except L.LedgerError as e:
            reasons[label] = str(e)
        else:
            raise ValueError("accepted " + label)
        check(before == (ledger.height, ledger.tip, ledger.state_commitment()), "non-atomic " + label)
        observe(label, "REJECT")

    def sign(name, msg):
        return wallet.sign_message(crypto, keys[name], msg)

    def votes(msg, count):
        return {n: sign(n, msg) for n in governors[:count]}

    def payment(actor, amount=100, to="buyer", count=3, signer=None):
        body = ledger.transaction("transfer", actor, {"amount": amount, "to": to})
        msg = L.tx_message(body)
        return L.envelope(body, sign(signer or actor, msg), approvals=votes(msg, count))

    def refuse(label, envelope):
        deny(label, lambda: ledger.prepare_block([envelope]))

    def include(label, item):
        nonlocal gross
        proposal = ledger.prepare_block([item])
        msg = ledger.finality_message(proposal)
        seal = {"body": proposal, "certificate": {n: sign(n, msg) for n in validators[:3]}}
        if validators[0] == "val-0b":
            stale = deepcopy(seal)
            del stale["certificate"][validators[0]]
            stale["certificate"]["val-0"] = sign("val-0", msg)
            deny("retired validator", lambda: ledger.commit(stale))
        if not seals:
            short = deepcopy(seal)
            short["certificate"].pop(validators[2])
            deny("two validators", lambda: ledger.commit(short))
        ledger.commit(seal)
        seals.append(seal)
        body = item["body"]
        if body["kind"] == "transfer":
            p = body["payload"]
            check(p["fee"] == 9, "fee")
            balances[body["actor"]] -= p["amount"] + 9
            balances[p["to"]] += p["amount"]
            # Cumulative entitlement, independent from the ledger's per-block carry.
            gross += 9
            fees = gross
            payout = fees * 3333 // 10000
            balances["fees"] = fees - payout
            for i, n in enumerate(payees):
                balances[n] = (payout + 3 - i) // 4
        observe(label, "FINAL")

    observe("open", "ACCEPT")
    changed = deepcopy(genesis)
    changed["accounts"]["treasury"]["balance"] -= 1
    changed["accounts"]["founder"]["balance"] += 1
    deny("redirect one atom", lambda: L.Ledger(changed, crypto))
    deny("zero Governors in ordinary profile", lambda: L.Ledger({**genesis, "governors": {}}, crypto))
    deny("wrong denomination", lambda: L.Ledger({**genesis, "native_asset": {
        "symbol": "SOV" if unit == "TEST" else "TEST", "decimals": 9}}, crypto))
    refuse("two Governors", payment("treasury", count=2))
    refuse("no institutional approval", payment("treasury", count=0))
    refuse("Founder as custodian", payment("treasury", signer="holder"))
    refuse("operator as owner", payment("founder", count=0, signer="val-0"))
    refuse("agent as owner", payment("founder", count=0, signer="agent"))
    refuse("unlisted recipient", payment("treasury", to="pay-0"))
    refuse("amount plus fee over limit", payment("treasury", amount=102))
    partial = payment("founder", count=0)
    partial["signatures"].pop(L.PQ_ONLY_ALGORITHMS[-1])
    refuse("one signature family", partial)
    first = payment("founder", count=0)
    include("personal owner", first)
    refuse("duplicate envelope", first)
    for role in list(OPEN)[:-1]:
        include(role, payment(role))
    refuse("cumulative excess", payment("treasury", amount=83))
    include("exact remaining gross limit", payment("treasury", amount=82))
    check(steps[-1]["mandates"]["treasury"] == 200, "fee-inclusive gross")
    refuse("exhausted", payment("treasury", amount=1))
    def replace(kind, using, target, version):
        body = ledger.transaction(kind, "founder", {"policy": L.make_policy(keys[target].values(), version=version)})
        return L.envelope(body, sign(using, L.tx_message(body)), sign(target, L.proof_message(body)))
    refuse("unprepared recovery", replace("recover", "guardian", "restored", 2))
    include("enroll personal recovery", replace("set_recovery", "founder", "guardian", 1))
    refuse("agent as guardian", replace("recover", "agent", "restored", 2))
    include("recover personal keys", replace("recover", "guardian", "restored", 2))
    refuse("old owner key", payment("founder", count=0))
    include("restored owner", payment("founder", count=0, signer="restored"))
    check("recovery" not in ledger.state["accounts"]["founder"], "recovery not consumed")

    # Measure a shared discrepancy without certifying the proposed expansion.
    old = ledger.state[office.FIELD][rm.FIELD]["ecosystem"]
    terms = dict(old["terms"], total_atoms=300, from_height=ledger.height+2)
    expansion = ledger.transaction(office.KIND, "holder", {"decision": rm.SET, "role": "ecosystem",
        "predecessor": old["id"], "expected_spent_atoms": old["spent_atoms"], "terms": terms})
    before = ledger.state_commitment()
    ledger.fork(reuse_proposal=False).prepare_block([L.envelope(expansion, sign("holder", office.message(expansion)))])
    check(before == ledger.state_commitment(), "uncommitted proposal changed state")
    observe("mandate expansion with holder alone", "PREVIEW_ACCEPTED_R311_HOLD")
    sys.path.insert(0, str(HERE.parent / "mandate"))
    from examples import exercise
    checks = exercise(ledger, expansion, ledger.transaction("transfer", "ecosystem",
                      {"amount": 50, "to": "buyer"}), policies, sign)
    change = ledger.transaction(office.KIND, "holder", {"decision": "succeed", "identity": "next",
        "evidence": evidence, "policy": L.make_policy(keys["next"].values(), version=2)})
    msg = office.message(change)
    proof = sign("next", office.possession_message(change))
    holder = sign("holder", msg)
    refuse("missing holder and Governors", L.envelope(change, {}, proof, {}))
    refuse("missing successor consent", L.envelope(change, holder, {}, votes(msg, 3)))
    refuse("succession without quorum", L.envelope(change, holder, proof, votes(msg, 2)))
    include("ordinary office handoff", L.envelope(change, holder, proof, votes(msg, 3)))
    refuse("stale handoff", L.envelope(change, holder, proof, votes(msg, 3)))
    check(ledger.state[office.FIELD]["identity"] == "next", "handoff")
    fresh = ledger.transaction(office.KIND, "next", {"decision": "suspend"})
    refuse("obsolete holder key", L.envelope(fresh, sign("holder", office.message(fresh))))
    check(ledger.state[office.FIELD]["generation"] == 2, "wrong generation")
    # A draft seat review and its single-use permit. Bind derived hashes
    # only after independently reconstructing the entire reviewed intent.
    seat = ledger.transaction("replace_validator", "governance",
            dict(outgoing="val-0", incoming="val-0b", policy=policies["val-0b"], payee="pay-0"), valid_for=2)
    perm = ledger.transaction(office.KIND, "next", dict(decision="authorize", action=seat,
                              evidence=evidence, through_height=ledger.height+2))
    norm_seat = norm({**seat, "chain_id": "domain"})
    effect = {"category": "governance", "kind": "replace_validator", "payload": {
        **seat["payload"], "policy": {k: v for k,v in policies["val-0b"].items() if k != "version"}}}
    symbols[codec.digest("founder-exact-native-intent-v1", seat)] = "intent/" + digest(encoded(norm_seat))
    symbols[codec.digest("founder-institutional-effect-v1", effect)] = "effect/" + digest(encoded(norm(effect)))
    replacement = L.envelope(seat, proof=sign("val-0b", L.proof_message(seat)),
                             approvals=votes(L.tx_message(seat), 3))
    refuse("no prior seat authorization", replacement)
    include("one seat permit", L.envelope(perm, sign("next", office.message(perm))))
    refuse("incoming proof missing", {**replacement, "proof": {}})
    include("seat replacement", replacement)
    validators[0] = "val-0b"
    check(not ledger.state[office.FIELD]["permits"] and "val-0" in ledger.state["retired_validators"]
          and ledger.state["validator_payees"]["val-0b"] == "pay-0", "seat continuity")
    include("successor certificate", payment("founder", count=0, signer="restored"))
    cold = L.Ledger(genesis, OpenSSLCrypto())
    lookup = {}
    for block in seals:
        cold.commit(block)
        item, = block["body"]["transactions"]
        key = submission.transaction_id(item)
        check(key == digest(codec.canonical(item)), "signed ID")
        lookup.setdefault(key, []).append(cold.height)
    check(lookup.get(digest(codec.canonical(first))) == [1] and "0"*64 not in lookup and
          cold.tip == ledger.tip and cold.state_commitment() == ledger.state_commitment(), "cold replay")
    observe("cold signed ID lookup", "FOUND_ONCE")
    observe("unknown ID", "UNRESOLVED_NO_RETRY")
    return {"steps": steps, "draft": checks, "reasons": reasons, "chain": ledger.chain_id, "suites": L.PQ_ONLY_ALGORITHMS,
            "public_key_ids": sorted(digest(k.encode()) for k in symbols if symbols[k].startswith("public/")),
            "height": cold.height, "permissions": [], "retry": False}


def install(which, path):
    check(digest(path.read_bytes()) == PINS["rc9" if which == "rc9-sov-fixture" else which], "wheel mismatch " + which)
    with TemporaryDirectory() as d:
        subprocess.run([sys.executable, "-Im", "pip", "install", "--disable-pip-version-check",
                        "--no-compile", "--no-index", "--no-deps", "--target", d, "-q", str(path)], check=True)
        code = """import runpy, sys
sys.path.insert(0, sys.argv[1])
runpy.run_path(sys.argv[2],run_name='__main__')"""
        with ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith(("cryptogenesis/", "sovereign_compute/")) and not name.endswith("/"):
                    check(z.read(name) == (Path(d)/name).read_bytes(), name)
        return json.loads(subprocess.check_output([sys.executable, "-IB", "-c", code, d, str(HERE),
                                                   "--worker", which], cwd=d))


def compare(a, b, c):
    for peer in (a, b):
        check(c["chain"] != peer["chain"] and set(c["public_key_ids"]).isdisjoint(peer["public_key_ids"]), "reused identity")
    check(a["chain"] != b["chain"] and set(a["public_key_ids"]).isdisjoint(b["public_key_ids"]),
          "identities overlap")
    for k in ("height", "suites", "steps", "permissions", "retry", "draft"):
        check(encoded(a[k]) == encoded(b[k]) == encoded(c[k]), "unmatched " + k)
    check(b["reasons"] == c["reasons"], "stock vs shared implementation refusal drift")
    different = {k for k in a["reasons"] if a["reasons"][k] != b["reasons"][k]}
    check(different == {"wrong denomination", "zero Governors in ordinary profile"}, "refusal drift")
    check(a["height"] == 13 and not a["permissions"] and not a["retry"], "scope")
    return dict(schema="parity.wheels.v1", scope="ordinary-four-governor-fixtures", wheels=PINS,
                financial_release="HOLD", comparison="PASS", permissions=[], retry=False,
                height=a["height"], suites=a["suites"], steps=a["steps"], draft=a["draft"],
                profiles=["rc9-TEST", "stock-SOV-fixture", "rc9-SOV-fixture"],
                refusals={"rc9": a["reasons"], "stock": b["reasons"], "rc9-sov-fixture": c["reasons"]})


if __name__ == "__main__":
    if sys.argv[-2:-1] == ["--worker"]:
        print(json.dumps(worker(sys.argv[-1])))
    else:
        p = argparse.ArgumentParser(description=__doc__)
        p.add_argument("rc9", type=Path)
        p.add_argument("stock", type=Path)
        opts = p.parse_args()
        with ThreadPoolExecutor(3) as pool:
            runs = [pool.submit(install, k, getattr(opts, k).resolve()) for k in PINS]
            runs.append(pool.submit(install, "rc9-sov-fixture", opts.rc9.resolve()))
            print(encoded(compare(*(r.result() for r in runs))).decode())
