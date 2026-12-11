"""Local, valueless Frontier dossier and invoice service.

Run `python -m qualification.productive_cycle DIRECTORY` for two repeatable missions.
Use --example to obtain editable JSON, --request FILE for a list of missions,
--replay for a cold readback. Local invoice data stays in the private directory.
The native transition function runs on disposable TEST state. No signatures,
payments, independent evidence of savings, or deployment permissions are produced.
"""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet_storage import private_directory
from sovereign_compute import frontier_capture as capture, native_jobs
from .productive_cycle_discovery import METHODS, compare_generators, discover, information, reconcile


SCHEMA = "sovereign.productive-cycle.test.v1"
PROFILE = "invoice-reconciliation.test.v1"
# Reference snapshot of the inherited TEST rules, not the caller's source revision.
RULES_REFERENCE = "b898f327d1a4950f4d349d14f0a120c47c4e75bd"
COSTS = {"delivery", "acquisition", "failures", "review", "support", "obligations"}
FIELDS = {"schema", "id", "beneficiary", "sponsor", "payer", "period", "component", "source",
          "expected", "reported", "estimates", "reward_class", "costs", "award", "fee",
          "hurdle", "alternative", "reuse", "parent", "rights", "observation", "liabilities",
          "escrow", "accepted", "revision_of"}
SCOPE = {"network": "TEST", "production_authorized": False, "settlement_authorized": False,
         "scope": "local invoice evidence and unsigned native rule execution, no real-value effects"}


def requests():
    first = {
        "schema": SCHEMA, "id": "invoice-A", "source": "batch-A",
        "beneficiary": "publisher", "sponsor": "sponsor", "payer": "buyer",
        "period": "period-1", "component": "invoice-processing", "reward_class": "FC-C",
        "expected": [["A1", 70], ["A2", 60], ["A3", 30], ["A4", 8]],
        "reported": [["A1", 70], ["A1", 70], ["A2", 61], ["A2", 60], ["A4", 7], ["A5", 12]],
        "estimates": dict(zip(METHODS, (280, 710, 620))),
        "costs": {"delivery": 410, "acquisition": 60, "failures": 20,
                  "review": 70, "support": 50, "obligations": 10},
        "award": 90, "fee": 10, "hurdle": 279, "alternative": 1000, "reuse": None,
        "parent": None, "observation": "test-savings", "liabilities": 40,
        "rights": {"owner": "publisher", "use": "internal", "sublicense": False, "through": 10},
        "escrow": 100, "accepted": True, "revision_of": None,
    }
    second = {**first, "id": "invoice-B", "period": "period-2", "source": "batch-B",
              "parent": first["id"], "reward_class": "FC-S", "alternative": 810, "reuse": 740,
              "costs": {**first["costs"], "delivery": 470},
              "expected": [["B1", 20], ["B3", 25], ["B2", 50]],
              "reported": [["B2", 50], ["B3", 25], ["B1", 20], ["B1", 20]],
              "estimates": dict(zip(METHODS, (410, 755, 680))), "hurdle": 0,
              "award": 20, "fee": 5, "escrow": 25, "liabilities": 10}
    return loads(canonical([first, second]))


def split(amount, weights, remainder_recipient=None):
    """Plan integer distributions under an explicit remainder agreement."""
    _integer(amount, 1)
    if type(weights) is not dict or not 1 <= len(weights) <= 64:
        raise ValueError("1 to 64 payees required")
    for name, share in weights.items():
        _identifier(name)
        _integer(share, 1)
    total = sum(weights.values())
    result = {name: amount * share // total for name, share in weights.items()}
    remainder = amount - sum(result.values())
    if remainder:
        if remainder_recipient not in result:
            raise ValueError("unassigned remainder")
        result[remainder_recipient] += remainder
    return result


def _validate(r):
    _object(r, FIELDS, "productive cycle request")
    if r["schema"] != SCHEMA or r["reward_class"] not in capture.REWARDS:
        raise ValueError("unsupported profile")
    for label in ("id", "beneficiary", "sponsor", "payer", "period", "component", "source"):
        _identifier(r[label], label)
    if r["sponsor"] in {"worker", "reviewer", "arbiter"}:
        raise ValueError("sponsor role overlaps a native principal")
    _object(r["rights"], {"owner", "use", "sublicense", "through"}, "rights")
    rights = r["rights"]
    if (type(r["accepted"]) is not bool or rights["owner"] != r["beneficiary"]
            or rights["use"] != "internal" or rights["sublicense"] is not False):
        raise ValueError("requires owner-only internal-use rights and explicit TEST decision")
    _integer(rights["through"], 1)
    _object(r["costs"], COSTS, "complete non-award costs")
    for number in [*r["costs"].values(), *(r[k] for k in
                   ("award", "fee", "hurdle", "alternative", "escrow", "liabilities"))]:
        _integer(number, 0, 10**15, "integer TEST amount")
    if not r["award"] or r["award"] + r["fee"] > r["escrow"]:
        raise ValueError("must cover proposed positive award and fee")
    if r["observation"] not in ("test-savings", "quote", "internal-transfer", "unverified"):
        raise ValueError("unsupported origin")
    if r["revision_of"] is not None:
        _identifier(r["revision_of"])
    if r["reward_class"] == "FC-S":
        _integer(r["reuse"], 0, 10**15, "ordinary reuse cost")
        _identifier(r["parent"], "predecessor")
    elif r["parent"] is not None or r["reuse"] is not None:
        raise ValueError("only FC-S can claim predecessor use")


def _case(r):
    return {k: r[k] for k in ("expected", "reported", "estimates")}


def _identity(r):
    return digest("invoice-source-v1", [sorted(r["expected"]), sorted(r["reported"])])


def _benefit(r):
    # Sponsor, reward class and opportunity revisions never reset consumption.
    return digest("invoice-benefit-v1", {k: r[k] for k in
                  ("payer", "beneficiary", "period", "component")})


def _pin(kind, material):
    return digest("productive-cycle-" + kind + "-v1", material)


def _native_trial(r, receipt, approve):
    """Exercise sponsor-bound Job application, including the refusal path.
    This ephemeral state follows only the principal. Fees are forecast separately.
    """
    terms = {"schema": capture.AGREEMENT, "route": capture.BOUND_ROUTE,
             "source": RULES_REFERENCE, "opportunity": receipt["opportunity"],
             "chain_id": _pin("scope", PROFILE), "revision": receipt["revision"],
             "sponsor": r["sponsor"], "worker": "worker", "reviewer": "reviewer",
             "arbiter": "arbiter", "reward_class": r["reward_class"], "milestone": r["id"],
             "policy": _pin("terms", r), "rights": _pin("rights", r["rights"]),
             "dependencies": [receipt["predecessor"]] if receipt["predecessor"] else [],
             "amount": r["award"], "expires": 8}
    identity = capture.job_id(terms)
    spec = capture.agreement_id(terms)
    job = {"job": identity}
    commission = {**job, "spec": spec, "capture_slot": capture.entitlement_id(terms)[:64],
                  **{k: terms[k] for k in capture.TERMS}}
    submitted = {**job, "spec": spec, "evidence": _pin("receipt", receipt)}
    decision = {**submitted, "verdict": _pin("review", [submitted, approve])}
    sponsor = r["sponsor"]
    state = {"accounts": {terms[role]: {"balance": 0} for role in capture.PRINCIPALS},
             "compute": {"jobs": {}}}
    accounts = state["accounts"]
    accounts[sponsor]["balance"] = terms["amount"]
    trace = []

    def credit(actor, amount):
        accounts[actor]["balance"] += amount

    def step(height, actor, action, data):
        native_jobs.apply(state, actor, action, data, height, credit, sponsor_bound=True)
        jobs = state["compute"]["jobs"]
        native_jobs.validate_snapshot(jobs, accounts, sponsor_bound=True)
        residual = jobs[identity]["escrow"]
        if sum(a["balance"] for a in accounts.values()) + residual != terms["amount"]:
            raise ValueError("principal conservation failed")
        trace.append({"action": action, "height": height, "principal_held": residual,
                      "status": jobs[identity]["status"], "state": _pin("job", state)})

    step(1, sponsor, "job_commission", commission)
    step(2, "worker", "job_submit", submitted)
    step(3, "reviewer", "job_review", {**decision, "approve": approve})
    if approve:
        step(4, sponsor, "job_accept", decision)
        step(5, sponsor, "job_settle", job)
    else:
        step(9, sponsor, "job_refund", job)
    try:
        step(10, sponsor, "job_settle", job)
    except LedgerError:
        if _pin("job", state) != trace[-1]["state"]:
            raise ValueError("refused settlement changed state") from None
    else:
        raise ValueError("duplicate terminal effect")
    return {"job": identity, "terms": terms, "trace": trace,
            "paid": accounts["worker"]["balance"], "returned": accounts[sponsor]["balance"],
            "outstanding": trace[-1]["principal_held"], "certified": False}


def _evaluate(r, history):
    _validate(r)
    comparison = reconcile(**_case(r))
    step = len(history) + 1
    source, benefit = _identity(r), _benefit(r)
    origin = capture.opportunity_id("invoice", r["beneficiary"], _pin("origin", r["component"]))
    previous = None
    if r["revision_of"] is not None:
        before = history.get(r["revision_of"])
        if before is None or before[1]["opportunity"] != origin:
            raise ValueError("revision does not reference this opportunity")
        previous = before[1]["revision"]
    revision = capture.revision_id(origin, previous, _pin("revision", r))
    predecessor = None
    baseline = r["alternative"]
    retained_method = None
    if step > r["rights"]["through"]:
        raise ValueError("rights expired at this journal revision")
    if r["parent"] is not None:
        target = history.get(r["parent"])
        if target is None:
            raise ValueError("unknown predecessor")
        parent, asset = target
        if (not asset["retained"] or asset["opportunity"] != origin
                or step > parent["rights"]["through"] or source == asset["source_id"]
                or benefit == asset["benefit_id"]):
            raise ValueError("missing licence or distinct successor mission")
        predecessor = asset["retained"]
        retained_method = asset["selected"]
        baseline = min(baseline, r["reuse"])
    net = baseline - sum(r["costs"].values()) - r["award"] - r["fee"]
    duplicate = any(prior["disposition"] == "review-only" and
                    (prior["benefit_id"] == benefit or prior["source_id"] == source)
                    for _, prior in history.values())
    valid_reuse = (not retained_method or comparison["alternatives"][retained_method]["exact"])
    if not r["accepted"]:
        status = "rejected"
    elif r["reward_class"] in ("FC-D", "FC-I"):
        status = "separate-research"
    elif duplicate:
        status = "duplicate-benefit"
    elif not valid_reuse or (retained_method and retained_method != comparison["selected"]):
        status = "unproven-reuse"
    elif r["observation"] != "test-savings":
        status = "unverified"
    elif net <= r["hurdle"]:
        status = "below-hurdle"
    else:
        status = "review-only"
    implementation = sha256(Path(__file__).with_name("productive_cycle_discovery.py").read_bytes()).hexdigest()
    retained = _pin("asset", [revision, implementation, comparison, r["rights"]]) if r["accepted"] else None
    report = {**SCOPE, **comparison, "schema": SCHEMA, "id": r["id"], "revision": revision,
              "implementation_sha256": implementation, "rights": r["rights"],
              "source": r["source"], "beneficiary": r["beneficiary"],
              "opportunity": origin, "predecessor": predecessor, "retained": retained,
              "source_id": source, "benefit_id": benefit, "disposition": status, "net": net,
              "reinvestment_ceiling": max(0, net - r["liabilities"]) if status == "review-only" else 0,
              "reward_class": r["reward_class"], "baseline": baseline,
              "declared_costs": r["costs"], "award_and_fee": r["award"] + r["fee"]}
    if r["reward_class"] in ("FC-C", "FC-S"):
        report["native_rule_trial"] = _native_trial(r, report, status == "review-only")
    return report


MAX_MISSIONS = 64


def _write(directory, batch, trusted_head=None):
    """Serialize reservations and decisions. Re-derive all receipts on restart."""
    folder = Path(directory)
    filename = folder / "invoice-cycle.sqlite3"
    if batch:
        for request in batch:
            _validate(request)
        private_directory(folder, "select an owner-only TEST directory")
    elif not filename.is_file():
        raise ValueError("TEST journal not found")
    else:
        private_directory(folder, "select an owner-only TEST directory", create=False)
    if filename.is_symlink():
        raise ValueError("select a regular TEST journal")
    uri = filename.resolve().as_uri() + ("?mode=rwc" if batch else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=15)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2 * MAX_BYTES)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        if batch:
            db.execute("CREATE TABLE IF NOT EXISTS records(sequence INTEGER PRIMARY KEY, "
                       "mission TEXT UNIQUE NOT NULL, request BLOB NOT NULL, head TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE" if batch else "BEGIN")
        history = {}
        head = _pin("genesis", PROFILE)
        for index, key, raw, expected in db.execute(
                "SELECT sequence, mission, request, head FROM records ORDER BY sequence"):
            if index != len(history) + 1 or index > MAX_MISSIONS:
                raise ValueError("invalid journal sequence")
            r = loads(raw)
            receipt = _evaluate(r, history)
            head = _pin("event", [head, r, receipt])
            if r["id"] != key or head != expected:
                raise ValueError("journal commitment mismatch")
            history[key] = r, receipt
        if trusted_head is not None and trusted_head != head:
            raise ValueError("journal does not match retained checkpoint")
        reports = []
        for r in batch:
            if r["id"] in history:
                old, receipt = history[r["id"]]
                if canonical(old) != canonical(r):
                    raise ValueError("mission ID already bound to another request")
            else:
                if len(history) >= MAX_MISSIONS:
                    raise ValueError("TEST journal capacity reached")
                receipt = _evaluate(r, history)
                head = _pin("event", [head, r, receipt])
                db.execute("INSERT INTO records VALUES(?,?,?,?)",
                           (len(history) + 1, r["id"], canonical(r), head))
                history[r["id"]] = r, receipt
            reports.append(receipt)
        summary = {**SCOPE, "schema": SCHEMA, "head": head, "height": len(history),
                   "missions": reports if batch else [x for _, x in history.values()],
                   "atlas": [{"source_id": source, "missions": sorted(
                       key for key, (_, rec) in history.items() if rec["source_id"] == source)}
                       for source in sorted({x["source_id"] for _, x in history.values()})]}
        # Never admit a prefix whose complete recovery record exceeds the codec.
        canonical({**summary, "missions": [x for _, x in history.values()]})
        canonical(summary)
        db.commit()
        return summary


def run(directory, request):
    """Accept a single JSON-compatible request. The mission ID is its retry key."""
    return _write(directory, [loads(canonical(request))])["missions"][0]


def replay(directory, trusted_head=None):
    return _write(directory, [], trusted_head)


def demo(directory):
    inputs = requests()
    receipt = _write(directory, inputs)
    receipt["review"] = compare_generators(*map(_case, inputs))
    receipt["discovery"] = {
        "dependencies": discover({"deploy": ["quality", "cost"], "quality": [], "cost": []},
                                 "deploy", ["cost"]),
        "value": information([[1, 80, 10_000], [1, -60, 0]], 12)}
    return receipt


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--example", action="store_true")
    option.add_argument("--request", type=Path)
    option.add_argument("--replay", action="store_true")
    parser.add_argument("--head", help="independently retained pre-operation journal checkpoint")
    args = parser.parse_args(argv)
    if args.example:
        result = requests()
    elif args.replay:
        result = replay(args.directory, args.head)
    elif args.request:
        with args.request.open("rb") as f:
            batch = loads(f.read(MAX_BYTES + 1))
        if type(batch) is not list or not 1 <= len(batch) <= MAX_MISSIONS:
            parser.error("provide a nonempty bounded request list")
        result = _write(args.directory, batch, args.head)
    elif args.head is not None:
        parser.error("--head requires --replay or --request")
    else:
        result = demo(args.directory)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
