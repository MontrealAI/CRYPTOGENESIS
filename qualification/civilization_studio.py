"""SOVEREIGN Studio. Local, persistent TEST workflows. No production service or financial authority."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import webbrowser

from cryptogenesis.ledger import _identifier, _integer, _object
from cryptogenesis.wallet_app import WalletHandler, WalletServer
from cryptogenesis.wallet_storage import private_directory, private_lock
from .civilization_journal import ACTS, CAMPAIGN, DECISIONS, Journal, digest
from . import discovery_portfolio, productive_cycle, productive_cycle_discovery


def quality_gate(record):
    _object(record, {"invoices", "correct", "missed_duplicates", "charge", "fee", "limit"})
    count = _integer(record["invoices"], 1, 100_000)
    correct = _integer(record["correct"], 0, count)
    missed = _integer(record["missed_duplicates"], 0, count - correct)
    total = _integer(record["charge"]) + _integer(record["fee"])
    valid = 100 * correct >= 98 * count and missed == 0 and total <= _integer(record["limit"])
    return {"status": "review-required" if valid else "hold", "maximum_debit": str(total),
            "budget_ok": total <= record["limit"], "quality_ok": correct * 100 >= count * 98 and not missed,
            "production_authorized": False, "payment_authorized": False}


def plan(record):
    _object(record, {"expected", "reported", "estimates", "beneficiary", "limit", "fee", "award"})
    _identifier(record["beneficiary"])
    result = productive_cycle_discovery.reconcile(record["expected"], record["reported"], record["estimates"])
    exposure = record["estimates"][result["selected"]] + _integer(record["fee"]) + _integer(record["award"], 1)
    result.update(maximum_debit=str(exposure), within_budget=exposure <= _integer(record["limit"]),
                  beneficiary=record["beneficiary"], plan_id=digest(record), production_authorized=False)
    return result


def example():
    first = productive_cycle.requests()[0]
    return {k: first[k] for k in ("expected", "reported", "estimates", "beneficiary", "award")} | {"limit": 750, "fee": 10}


def probe(name):
    if name == "one":
        from .one_device import rehearse
        return rehearse()
    if name == "guardian":
        from .guardian_controller import rehearse
        with TemporaryDirectory() as folder:
            return rehearse(Path(folder)) | {"production_authorized": False}
    if name == "revision":
        from .productive_revision import rehearse
        with TemporaryDirectory() as folder:
            return rehearse(Path(folder))
    if name == "research":
        from .civilization_trials import run
        return run()
    raise ValueError("unrecognized TEST exercise")


class Studio:
    def __init__(self, directory):
        self.journal = Journal(directory)
        self.directory = self.journal.root
        self.routes = {"state": self.state, "record": self.record, "sample": self.sample,
                       "trial": self.trial, "plan": plan, "quality": quality_gate,
                       "example": self.example, "invoice": self.invoice, "history": self.history,
                       "review": self.review, "member": self.member, "audit": self.audit,
                       "continuity": self.continuity, "discover": self.discover,
                       "portfolio": self.portfolio}

    def state(self, request):
        _object(request, set())
        return self.journal.state()

    def record(self, request):
        receipt = self.journal.command(request)
        return {"receipt": receipt, "state": self.journal.state()}

    def continuity(self, request):
        from .civilization_origin import continuity
        _object(request, set())
        return continuity(self.directory / "origin", self.journal.state()["services"]["checkpoint"])

    def sample(self, request):
        _object(request, set())
        return productive_cycle.demo(self.directory / "sample")

    def trial(self, request):
        _object(request, {"name"})
        return probe(request["name"])

    def example(self, request):
        _object(request, set())
        return {"plan": example(), "request": productive_cycle.requests()[0],
                "research": discovery_portfolio.example()}

    def discover(self, request):
        return discovery_portfolio.record(self.directory / "portfolio", request)

    def portfolio(self, request):
        _object(request, set())
        current, result = discovery_portfolio.replay(self.directory / "portfolio", history=True)[-1]
        return {"request": current, "result": result}

    def member(self, request):
        _object(request, {"subject"})
        return self.journal.member(request["subject"])

    def audit(self, request):
        _object(request, set())
        return audit_case(self.journal)

    def review(self, request):
        _object(request, {"plan", "plan_id", "request"})
        proposed = plan(request["plan"])
        work = _object(request["request"])
        if not proposed["within_budget"] or proposed["plan_id"] != request["plan_id"]:
            raise ValueError("revise the plan and review the maximum exposure")
        if any(work[k] != request["plan"][k] for k in ("expected", "reported", "estimates", "beneficiary", "fee", "award")):
            raise ValueError("mission differs from the reviewed plan")
        productive_cycle._validate(work)
        cost = sum(_integer(v) for v in _object(work["costs"]).values())
        limit = _integer(request["plan"]["limit"])
        if cost + _integer(work["award"]) + work["fee"] > limit:
            raise ValueError("complete costs exceed the limit")
        return {"order_id": digest(request), "work_id": work["id"], "beneficiary": work["beneficiary"],
                "maximum_debit": str(cost + work["award"] + work["fee"]), "rights": work["rights"],
                "accepted": work["accepted"], "payment_authorized": False, "production_authorized": False}

    def invoice(self, request):
        _object(request, {"order", "order_id"})
        order = self.review(request["order"])
        if order["order_id"] != request["order_id"]:
            raise ValueError("terms changed since review")
        return productive_cycle.run(self.directory / "missions", request["order"]["request"])

    def history(self, request):
        _object(request, set())
        return productive_cycle.replay(self.directory / "missions")


class Handler(WalletHandler):
    def do_GET(self):
        from .civilization_view import PAGE, STYLE, SCRIPT
        if not self._trusted():
            return self._json(403, {"error": "local TEST origin required"})
        resource = {"/": (PAGE, "text/html"), "/studio.js": (SCRIPT, "text/javascript"),
                    "/studio.css": (STYLE, "text/css")}.get(self.path)
        if resource is None:
            return self._json(404, {"error": "no such TEST page"})
        self._send(200, resource[0].encode("utf-8"), resource[1] + "; charset=utf-8")

    def _json(self, code, record):
        # Display responses may include simulation counters wider than native amounts.
        payload = json.dumps(record, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        self._send(code, payload.encode("ascii"), "application/json")


class Server(WalletServer):
    def __init__(self, application, port=0):
        super().__init__(application, port)
        self.RequestHandlerClass = Handler


def exercise(directory):
    """Run all rehearsal paths with a new synthetic cohort, using no external delivery."""
    app = Studio(directory)
    journal = app.journal
    def issue(action, **args):
        s = journal.state()
        result = journal.command({"profile": s["profile"], "case": s["case"], "revision": s["revision"],
                                "id": uuid4().hex, "action": action, "args": args})["result"]
        if result.get("disposition") == "unavailable":
            raise ValueError("retained TEST origin needs reconciliation")
        return result
    for action in ACTS:
        if journal.state()["next"] == action:
            if action == "opening_review" and not journal.state()["services"]["current_local_replay"]:
                issue("observe")
            issue(action, **({"decision": "rehearse"} if action in DECISIONS else {}))
    if not journal.state()["services"]["current_local_replay"]:
        issue("observe")
    subject = "test-" + uuid4().hex
    issue("enroll", subject=subject, eligible_until=int(journal.clock()) + 86400, locale="fr")
    issue("campaign", enabled=True)
    invite = issue("invite", subject=subject)
    issue("accept", subject=subject, invitation=invite["invitation"], terms=CAMPAIGN)
    issue("contribute", subject=subject, artifact_sha256=sha256(b"Translation sample").hexdigest(),
          licence="internal", credit=False)
    withdrawn = issue("withdraw", subject=subject)
    issue("campaign", enabled=False)
    sample = app.sample({})
    replay = productive_cycle.replay(app.directory / "sample", sample["head"])
    if sample["missions"] != replay["missions"]:
        raise ValueError("invoice replay mismatch")
    from .productive_revision import rehearse as revisions
    return {"discovery": discovery_portfolio.rehearse(app.directory / "portfolio"),
            "revision": revisions(app.directory / "revisions"), "continuity": app.continuity({}),
            "scope": "isolated TEST rehearsals on separate chains and datasets",
            "production_authorized": False, "case": journal.state(), "audit": journal.audit(),
            "cohort": withdrawn, "missions": sample, "invoice_plan": plan(example()),
            "one": probe("one"), "guardian": probe("guardian"), "research": probe("research")}


def audit_case(journal):
    from .civilization_origin import replay
    result = journal.audit()
    pin = journal.state()["services"]["checkpoint"]
    if pin is not None:
        result["cold_replay"] = replay(journal.root / "origin", pin)
        if result["cold_replay"] != pin:
            raise ValueError("archived state mismatch")
    for name in ("sample", "missions"):
        if (journal.root / name).is_dir():
            report = productive_cycle.replay(journal.root / name)
            result[name] = {k: report[k] for k in ("head", "height")}
    if (journal.root / "portfolio" / "research.sqlite3").is_file():
        report = discovery_portfolio.replay(journal.root / "portfolio")
        result["portfolio"] = {k: report[k] for k in ("head", "revision", "recommendation")}
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "exercise", "audit", "status"))
    parser.add_argument("directory", type=Path, help="separate, owner-only TEST directory")
    parser.add_argument("--open", action="store_true", help="open the local TEST interface")
    args = parser.parse_args(argv)
    folder = private_directory(args.directory, "private TEST directory required")
    with private_lock(folder / "studio.lock"):
        if args.action == "serve":
            with Server(Studio(folder)) as server:
                url = server.origin + "/#" + server.token
                if not args.open or not webbrowser.open(url):
                    print(url, flush=True)
                server.serve_forever()
        elif args.action == "exercise":
            if (folder / "rehearsal.sqlite3").exists() or (folder / "origin").exists():
                parser.error("choose a fresh exercise directory. Use serve or audit to resume an existing case")
            if any((folder / name).exists() for name in ("portfolio", "sample", "missions", "revisions")):
                parser.error("exercise requires a new directory")
            print(json.dumps(exercise(folder), sort_keys=True, indent=2))
        else:
            if not (folder / "rehearsal.sqlite3").is_file():
                parser.error("TEST case not found")
            journal = Journal(folder)
            result = audit_case(journal) if args.action == "audit" else journal.state()
            print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
