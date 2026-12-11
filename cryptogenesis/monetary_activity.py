"""Reconcile supported SOV cash flows at a pinned native head with optional signed economic evidence."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from hashlib import sha256
from time import time
import re

from . import extensions, financial_gate, native_accounts, wallet
from .codec import MAX_BYTES, loads
from .research_storage import read_bounded
from .custody import _commitment
from .ledger import LedgerError, _identifier, _integer, _object
from .certified_fees import certified_transaction_fee
from .submission import transaction_id

PROOFS = {"buyer-control", "seller-control", "funding", "invoice", "delivery", "adjustments"}
REVIEWERS = {"economic-auditor", "commercial-witness"}
CLASSES = ("unclassified", "internal", "reserve_award", "sponsored_award", "treasury_disbursement",
           "program_budget", "treasury_pool_deposit", "voluntary_pool_deposit",
           "commercial_pool_deposit", "designated_program_flow", "program_funded_or_mixed", "unresolved_funding",
           "reviewed_external", "customer_refund", "unattributed_customer_refund")
SHA = re.compile(r"[0-9a-f]{64}\Z")


def flow(ledger, state, packet, *, before=None):
    """Extract realized native principal only, excluding fees, returned escrow and application tender."""
    from sovereign_compute import native_jobs, omega_commerce

    body = packet["body"]
    kind, actor, data = body["kind"], body["actor"], body["payload"]
    if kind == "reward_contribution":
        orders = (before if before is not None else state)["omega_reserve"]["commissions"]
        order = orders.get(data["job"])
        if order is None:
            raise LedgerError("reward is missing its active original work order at this transaction position")
        if order.get("funding") == "sponsored":
            return "sponsored_award", ledger.genesis["contribution_pool"]["account"], actor, order["amount"]
        return "reserve_award", ledger.genesis["omega_reserve"]["account"], actor, order["amount"]
    if kind == "treasury_disbursement":
        pool = ledger.genesis.get("contribution_pool", {}).get("account")
        category = "treasury_pool_deposit" if data["recipient"] == pool else "treasury_disbursement"
        return category, ledger.genesis["omega_treasury"]["account"], data["recipient"], data["amount"]
    if kind == "fund_contributions":
        if data["source"] not in ("voluntary", "commercial"):
            raise LedgerError("unknown source of a contribution pool deposit")
        return data["source"] + "_pool_deposit", actor, ledger.genesis["contribution_pool"]["account"], data["amount"]
    if kind == "budget_disbursement":
        budget = data["budget"]
        return "program_budget", ledger.genesis["monetary_constitution"]["budgets"][budget], data["recipient"], data["amount"]
    if kind == "transfer":
        return "unclassified", actor, data["to"], data["amount"]
    if kind == "compute" and data["action"] == "capital_reinvest":
        from sovereign_compute import omega_capital
        receipt = state["compute"]["receipts"].get(transaction_id(packet))
        if receipt is None:
            raise LedgerError("missing native capital receipt at this transaction position")
        if receipt["status"] != "committed":
            return None
        job = state["compute"]["jobs"][omega_capital.job_id(data["input"]["purchase"])]
        basis = job["capital"]
        if basis["refund_units"]:
            return "unattributed_customer_refund", actor, basis["buyer"], basis["refund_units"]
        return None
    if kind != "compute" or data["action"] not in ("job_settle", omega_commerce.BUY):
        return None
    receipt = state["compute"]["receipts"].get(transaction_id(packet))
    if receipt is None:
        raise LedgerError("the certified receipt is required to measure this settlement")
    if receipt["status"] != "committed":
        return None
    details = data["input"]
    if data["action"] == "job_settle":
        job = state["compute"]["jobs"][details["job"]]
        return "unclassified", job["sponsor"], job["worker"], native_jobs.payable(job)
    if omega_commerce.payment_fields(details):
        return None
    seller = native_accounts.compute_name(state["accounts"], details["seller"])
    if seller is None:
        raise LedgerError("committed licence sale has no registered seller")
    return "unclassified", actor, seller, details["amount"]


PROGRAM_PRINCIPAL = {"reserve_award", "sponsored_award", "treasury_disbursement", "program_budget"}


class FundingTrace:
    """Conservative possible program funding in liquid balances and native Job escrows.

    Per-account upper bounds can overlap when a mixed balance is split. They are
    eligibility flags, never additive monetary balances or proof of beneficial control.
    """

    def __init__(self, genesis):
        self.liquid = {}
        self.jobs = {}
        self.unresolved = {}
        self.unresolved_jobs = {}
        self.affiliations = genesis.get("omega_reserve", {}).get("affiliations", {})
        rules = genesis.get("monetary_constitution", {})
        named = set(rules.get("budgets", {}).values()) | set(rules.get("vesting", {}))
        for name in ("omega_reserve", "omega_treasury", "contribution_pool"):
            if name in genesis:
                named.add(genesis[name]["account"])
        domains = {self.affiliations.get(name, name) for name in named}
        self.designated = named | {who for who, group in self.affiliations.items() if group in domains}

    def observe(self, before, after, packet, settlement):
        body = packet["body"]
        compute = body["kind"] == "compute"
        action = body["payload"].get("action") if compute else None
        details = body["payload"].get("input", {}) if compute else {}
        # Capture an escrow's source when principal leaves the sponsor, even if the
        # sponsor subsequently empties its wallet before that Job settles or refunds.
        earlier = before.get("compute", {}).get("jobs", {})
        later = after.get("compute", {}).get("jobs", {})
        for name in later.keys() - earlier.keys():
            job = later[name]
            payer = job["sponsor"]
            exposure = job["amount"] if payer in self.designated else min(job["amount"], self.liquid.get(payer, 0))
            if exposure:
                self.jobs[name] = exposure
            unknown = min(job["amount"], self.unresolved.get(payer, 0))
            if unknown:
                self.unresolved_jobs[name] = unknown
        if settlement is not None:
            category, payer, recipient, amount = settlement
            seed = amount if category in PROGRAM_PRINCIPAL or payer in self.designated else min(amount, self.liquid.get(payer, 0))
            unknown = min(amount, self.unresolved.get(payer, 0))
            if action == "job_settle":
                seed = amount if payer in self.designated else min(amount, self.jobs.get(details["job"], 0))
                unknown = min(amount, self.unresolved_jobs.get(details["job"], 0))
            if category == "unclassified":
                if payer in self.designated or recipient in self.designated:
                    category = "designated_program_flow"
                elif (payer == recipient or (payer in self.affiliations and self.affiliations[payer] == self.affiliations.get(recipient))):
                    category = "internal"
                elif seed:
                    category = "program_funded_or_mixed"
                elif unknown:
                    category = "unresolved_funding"
            if unknown and payer != recipient:
                self.unresolved[recipient] = self.unresolved.get(recipient, 0) + unknown
            if seed and payer != recipient:
                self.liquid[recipient] = self.liquid.get(recipient, 0) + seed
            settlement = category, payer, recipient, amount
        # Scope opaque application movements conservatively. A contract can return
        # public-budget principal after it was sent to an application or escrow.
        if self.designated:
            accounted = settlement[3] if settlement is not None else 0
            recipient = settlement[2] if settlement is not None else None
            for name, account in after["accounts"].items():
                delta = account["balance"] - before["accounts"].get(name, {}).get("balance", 0)
                unclassified = max(0, delta - (accounted if name == recipient else 0))
                if unclassified:
                    self.unresolved[name] = self.unresolved.get(name, 0) + unclassified
        for balances in (self.liquid, self.unresolved):
            for name in list(balances):
                balances[name] = min(balances[name], after["accounts"][name]["balance"])
                if balances[name] == 0:
                    del balances[name]
        for escrows in (self.jobs, self.unresolved_jobs):
            for name in list(escrows):
                if name not in later or later[name]["status"] in ("settled", "refunded"):
                    del escrows[name]
        return settlement


def positions(parent, current, packets):
    """Use authenticated sequential state, including orders opened or evicted inside a block."""
    before = parent.state
    for index, packet in enumerate(packets):
        # Single operations and the final packet reuse the independently certified
        # state. Short batched prefixes replay through the identical native rules.
        after = current.state if index == len(packets) - 1 else parent._execute(packets[:index + 1], current.height)
        yield index, packet, before, after
        before = after


def _sha(value):
    if type(value) is not str or not SHA.fullmatch(value):
        raise LedgerError("expected a SHA-256 digest")
    return value


def read_review(ledger, directory, registry_pin, at_unix):
    registry = wallet.read_json(directory / "registry.json")
    raw = read_bounded(directory / "activity.json", MAX_BYTES)
    commitment = {"sha256": sha256(raw).hexdigest(), "size": len(raw), "format": "application/json"}
    for reviewer in sorted(REVIEWERS):
        signed = wallet.read_json(directory / (reviewer + ".json"))
        receipt = extensions.verify(ledger, registry, registry_pin, signed, at_unix=at_unix)
        if (receipt["principal"] != reviewer or receipt["capability"] != "application-evidence"
                or signed["body"]["artifact"] != commitment):
            raise LedgerError("both enrolled reviewers must sign the same exact activity record")
    evidence = loads(raw)
    _object(evidence, {"schema", "chain_id", "tip", "sales"}, "economic activity record")
    if (evidence["schema"] != "sov.activity-review.v1" or evidence["chain_id"] != ledger.chain_id
            or evidence["tip"] != ledger.tip or type(evidence["sales"]) is not list):
        raise LedgerError("review must identify the certified population and date of reconciliation")
    keys = {key for reviewer in REVIEWERS for key in registry["extensions"][reviewer]["policy"]["keys"].values()}
    return evidence["sales"], keys


def financial_admission_inputs(genesis_ledger, directory, protected_keys, now):
    """Read the pinned deployment and verify any separately admitted capabilities."""
    from qualification import commerce_admission, compute_admission

    release = wallet.read_json(directory / "release.json")
    _object(release, {"release_sha", "topology_sha256"}, "audited financial deployment")
    scope = {"release": release["release_sha"], "topology": release["topology_sha256"],
             "at_unix": now, "protected_keys": protected_keys}
    compute = commerce = None
    if "compute_admission" in genesis_ledger.genesis:
        compute = compute_admission.verify(genesis_ledger, wallet.read_json(directory / "compute-admission.json"), **scope)
    if "commerce_admission" in genesis_ledger.genesis:
        commerce = commerce_admission.verify(genesis_ledger, wallet.read_json(directory / "commerce-admission.json"),
                                             core_review=compute, **scope)
    policy = wallet.read_json(directory / "activation-policy.json")
    founding_package = (directory / "founding-package"
                        if type(policy) is dict and policy.get("schema") in financial_gate.FOUNDING_POLICIES else None)
    return policy, {**release, "compute_review": compute, "commerce_review": commerce,
                    "founding_package": founding_package}


def financial_admission(genesis_ledger, directory, protected_keys, now, *, founding_review=False,
                        repository_release=None, repository_policy_pin=None):
    """Verify the separate production admissions without starting a peer or changing chain state."""
    policy, scope = financial_admission_inputs(genesis_ledger, directory, protected_keys, now)
    verifier = financial_gate.inspect_founding if founding_review else financial_gate.verify
    approval_file = "founding-review.json" if founding_review else "activation-approval.json"
    return verifier(genesis_ledger, policy, wallet.read_json(directory / approval_file),
                    at_unix=now, other_keys=protected_keys, **scope,
                    repository_release=repository_release, repository_policy_pin=repository_policy_pin)


def _evidence_files(directory, files):
    _object(files, PROOFS, "economic review evidence")
    for evidence in files.values():
        _object(evidence, {"sha256", "size", "format"}, "commercial artifact")
        key = _sha(evidence["sha256"])
        _integer(evidence["size"], 1, extensions.ARTIFACT_LIMIT, "artifact size")
        if evidence["format"] not in ("application/pdf", "application/json", "text/plain", "application/zip"):
            raise LedgerError("unsupported evidence format")
        extensions.verify_artifact({"artifact": evidence}, directory / key)


def reconcile(rows, sales, financial, evidence_directory):
    """Rows come exclusively from verified blocks. Registry attestations cover all off-chain classifications."""
    classes = {tx: row["classification"] for tx, row in rows.items()}
    matters = set()
    invoice_files = set()
    offchain_offsets = 0
    for sale in sales:
        _object(sale, {"transaction", "invoice_id", "buyer_group", "seller_group", "refund_transactions",
                       "offchain_offsets_units", "evidence"}, "signed external sale")
        tx = _sha(sale["transaction"])
        invoice = _sha(sale["invoice_id"])
        if classes.get(tx) != "unclassified" or invoice in matters:
            raise LedgerError("ineligible or duplicate external transaction or invoice")
        matters.add(invoice)
        gross = rows[tx]
        if (_identifier(sale["buyer_group"]) == _identifier(sale["seller_group"])
                or gross["payer"] == gross["recipient"]):
            raise LedgerError("reviewed sale requires distinct beneficial owners")
        _evidence_files(evidence_directory, sale["evidence"])
        invoice_hash = sale["evidence"]["invoice"]["sha256"]
        if invoice_hash in invoice_files:
            raise LedgerError("the invoice evidence file was already counted")
        invoice_files.add(invoice_hash)
        offsets = _integer(sale["offchain_offsets_units"], label="native-equivalent rebates and offsets")
        if type(sale["refund_transactions"]) is not list:
            raise LedgerError("reviewed refunds must be an exact list of certified transfers")
        classes[tx] = "reviewed_external"
        refunded = 0
        for ref in sale["refund_transactions"]:
            ref = _sha(ref)
            if classes.get(ref) != "unclassified":
                raise LedgerError("missing, duplicated or previously classified refund")
            item = rows[ref]
            if (item["kind"] != "transfer" or item["position"] <= gross["position"]
                    or (item["payer"], item["recipient"]) != (gross["recipient"], gross["payer"])):
                raise LedgerError("refund must reverse the parties of an earlier settlement")
            classes[ref] = "customer_refund"
            refunded += item["amount"]
        if offsets + refunded > gross["amount"]:
            raise LedgerError("deductions exceed gross sale")
        offchain_offsets += offsets
    for tx, row in rows.items():
        if classes[tx] == "unattributed_customer_refund" and classes.get(row.get("source_purchase")) == "reviewed_external":
            classes[tx] = "customer_refund"
    # Include protocol-linked returns in the per-sale cap, even if the reviewer omitted them.
    for sale in sales:
        source = sale["transaction"]
        automatic = sum(row["amount"] for row in rows.values() if row.get("source_purchase") == source)
        if automatic + sale["offchain_offsets_units"] + sum(rows[r]["amount"] for r in sale["refund_transactions"]) > rows[source]["amount"]:
            raise LedgerError("combined certified refunds and other deductions exceed gross sale")
    totals = Counter()
    counts = Counter(classes.values())
    for tx, row in rows.items():
        totals[classes[tx]] += row["amount"]
    net = totals["reviewed_external"] - totals["customer_refund"] - offchain_offsets
    classes_seen = (*CLASSES, *sorted(set(totals) - set(CLASSES)))
    return {"classified_native_principal_units": {k: str(totals[k]) for k in classes_seen},
            "flow_counts": {k: counts[k] for k in classes_seen}, "reviewed_offchain_offsets_units": str(offchain_offsets),
            "reviewed_nominal_net_units": str(net), "financial_external_net_units": str(net if financial else 0),
            "valueless_gross_flow_units": str(0 if financial else sum(totals.values()))}


def report(directory, pins, *, review_directory=None, registry_pin=None, at_unix=None):
    from qualification.native_history import observe_history

    _object(pins, {"chain_id", "height", "tip", "root"}, "activity pins")
    _commitment(pins["root"], "trusted state root")
    _commitment(pins["chain_id"], "trusted chain ID")
    _commitment(pins["tip"], "trusted terminal block")
    _integer(pins["height"], label="trusted height")
    if (review_directory is None) != (registry_pin is None):
        raise LedgerError("review directory and independently approved auditor registry pin must be supplied together")
    rows = {}
    counts = Counter()
    fee_units = 0
    initial = previous = trace = None

    def observe(ledger, block):
        nonlocal fee_units, initial, previous, trace
        if block is None:
            initial = previous = ledger
            trace = FundingTrace(ledger.genesis)
            if not ledger.genesis.get("native_asset"):
                raise LedgerError("expected an explicitly specified native asset")
            return
        parent = previous
        previous = ledger
        for index, packet, before, state in positions(parent, ledger, block["body"]["transactions"]):
            body = packet["body"]
            action = body["payload"].get("action", body["kind"])
            counts[action] += 1
            fee_units += certified_transaction_fee(packet, state, ledger.height)
            settlement = trace.observe(before, state, packet, flow(ledger, state, packet, before=before))
            if settlement is None:
                continue
            category, payer, recipient, amount = settlement
            tx = transaction_id(packet)
            if tx in rows:
                raise LedgerError("repeated certified settlement")
            rows[tx] = {"classification": category, "kind": body["kind"], "payer": payer, "recipient": recipient,
                        "amount": amount, "position": (ledger.height, index)}
            if action == "capital_reinvest":
                rows[tx]["source_purchase"] = body["payload"]["input"]["purchase"]

    directory = Path(directory)
    chain = observe_history(directory / "genesis.json", directory / "seals",
                   {"chain_id": pins["chain_id"], "height": pins["height"], "block_id": pins["tip"]}, observe)
    if chain.state_commitment() != pins["root"]:
        raise LedgerError("terminal state root differs from the activity reconciliation pin")
    now = int(time()) if at_unix is None else _integer(at_unix, label="reconciliation time")
    sales, keys = ([], set()) if review_directory is None else read_review(chain, Path(review_directory), registry_pin, now)
    financial = "financial_authority" in chain.genesis
    if financial and sales:
        financial_admission(initial, Path(review_directory), keys, now)
    summary = reconcile(rows, sales, financial, Path(review_directory) if review_directory else None)
    return {"schema": "sov.native-activity.v1", "pins": pins, "network_profile": "financial" if financial else "valueless",
            "operation_counts": dict(counts), "fee_units_separate": str(fee_units), **summary,
            "review_scope": "reviewed invoices only" if sales else "no independently reviewed sales",
            "funding_evidence_scope": "On-chain program exposure and unexplained incoming balances are screened conservatively. Mixed-account exposure is not additive or proof of beneficial control.",
            "financial_activation_authority": False}


def main(argv=None):
    from .codec import canonical

    p = ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="directory containing genesis.json and seals/")
    p.add_argument("--pins", type=Path, required=True, help="independently retained chain_id, height, tip and root")
    p.add_argument("--review-directory", type=Path)
    p.add_argument("--registry-pin")
    args = p.parse_args(argv)
    result = report(args.directory, wallet.read_json(args.pins),
                    review_directory=args.review_directory, registry_pin=args.registry_pin)
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
