"""Genesis-fixed SOV reserve, prospective work orders and multi-party acceptance."""

import re

from . import active_commissions, commission_archive as archive
from .codec import canonical
from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object

FIELD = "omega_reserve"
PROFILE = "finite-contribution-reserve-valueless-v1"
COMMISSION = "commission_contribution"
REWARD = "reward_contribution"
CATEGORIES = ("discovery", "invention", "verification", "productive-work", "improvement")
TERMS = {"payee", "beneficiary", "criteria", "amount", "deadline", "category"}
# Conservative capacity of the bounded authenticated metadata page. Paid and
# expired IDs remain present so a later commission cannot reuse them.
MAX_ORDERS = 128


def _sha256(value):
    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise LedgerError("contribution requires a lowercase SHA-256 commitment")
    return value


def _separate(config, names, successors=None):
    enrollment = config["affiliations"] if not successors else {**config["affiliations"], **successors}
    domains = [enrollment.get(name) for name in names]
    if None in domains or len(set(domains)) != len(domains):
        raise LedgerError("reserve roles require enrolled, distinct control domains")


def configure(genesis, state, total):
    config = _object(genesis[FIELD], {"profile", "account", "ceiling", "affiliations", "reviewers", "threshold"},
                     "SOV contribution reserve constitution")
    if (config["profile"] != PROFILE or "financial_authority" in genesis or "governors" not in state
            or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or "native_asset" not in genesis):
        raise LedgerError("the SOV reserve requires an explicitly valueless sustained native SOV profile")
    if _integer(config["ceiling"], 1, label="fixed supply ceiling") != total:
        raise LedgerError("SOV ceiling must exactly equal total genesis allocations")
    reserve = _identifier(config["account"], "reserve account")
    accounts = state["accounts"]
    if (reserve not in accounts or accounts[reserve]["balance"] == 0
            or reserve == genesis.get("native_fees", {}).get("collector")
            or reserve in state.get("validator_payees", {}).values()):
        raise LedgerError("finite reserve needs a funded genesis account separate from fee collection and payouts")
    affiliations = _object(config["affiliations"], label="reserve control-domain enrollment")
    for name, domain in affiliations.items():
        _identifier(domain, "declared control domain")
        if name not in accounts and name not in state["governors"]:
            raise LedgerError("reserve control domain must identify a genesis account or governor")
    reviewers = config["reviewers"]
    if (type(reviewers) is not list or not 2 <= len(reviewers) <= 4
            or any(type(name) is not str or name not in accounts for name in reviewers)
            or sorted(set(reviewers)) != reviewers):
        raise LedgerError("reserve needs a sorted roster of two to four different, enrolled reviewer accounts")
    # Four maximum endorsements plus two actors fit the existing native intake budget.
    _integer(config["threshold"], 2, len(reviewers), "reviewer threshold")
    treasury = _object(genesis.get("omega_treasury", {}), label="treasury constitution").get("account")
    if treasury in (reserve, *reviewers):
        raise LedgerError("treasury is ineligible for reserve custody or contribution review")
    _separate(config, [reserve, *reviewers, *state["governors"]])
    state[FIELD] = {"paid": 0, "commissions": {}, "governor_successors": {}}
    if archive.FIELD in genesis:
        state[FIELD]["archive"] = archive.init()


def check_successor(genesis, state, payload):
    """Bind a replacement governor to an immutable, co-signed control-domain disclosure."""
    config = genesis[FIELD]
    incoming = _identifier(payload["incoming"], "replacement governor")
    domain = _identifier(payload["affiliation"], "incoming governor control domain")
    known = state[FIELD]["governor_successors"]
    if incoming in config["affiliations"] or incoming in known:
        raise LedgerError("replacement governor requires a fresh reserve enrollment")
    remaining = [name for name in state["governors"] if name != payload["outgoing"]]
    _separate(config, [config["account"], *config["reviewers"], *remaining, incoming], {**known, incoming: domain})


def acceptance_message(body, role, identity):
    """Both role and signer identity are bound to the complete chain-specific claim."""
    if role not in ("beneficiary", "reviewer"):
        raise LedgerError("unknown contribution acceptance role")
    return b"SOV/contribution-acceptance/v1\x00" + canonical({
        "role": role, "identity": _identifier(identity), "transaction": body,
    })


def _terms(genesis, state, terms, height):
    config = genesis[FIELD]
    for field in ("payee", "beneficiary"):
        name = _identifier(terms[field], field)
        if (name not in state["accounts"] or name in config["reviewers"]
                or name == genesis.get("omega_treasury", {}).get("account")):
            raise LedgerError("reserve payee and beneficiary must be enrolled, non-reviewer accounts")
    _separate(config, [terms["payee"], terms["beneficiary"], config["account"]])
    _sha256(terms["criteria"])
    _integer(terms["amount"], 1, label="contribution amount")
    _integer(terms["deadline"], height + 1, label="contribution deadline")
    if terms["category"] not in CATEGORIES:
        raise LedgerError("unknown contribution category")


def committed(state, height):
    """Unpaid obligations that may still settle at the supplied inclusion height."""
    return sum(order["amount"] for order in state[FIELD]["commissions"].values()
               if "reward_height" not in order and order.get("funding") != "sponsored" and order["deadline"] >= height)


def _retain(genesis, row, height):
    from .frontier_institution import FIELD as INSTITUTION, RECEIPT_PROFILE
    # In v2 expiry enables a refund. The obligation occupies its active reservation
    # until the native Job returns the funds and archives its terminal receipt.
    return "reward_height" not in row and (genesis.get(INSTITUTION) == RECEIPT_PROFILE or row["deadline"] >= height)


def check_commission(genesis, state, payload, height):
    if FIELD not in genesis:
        raise LedgerError("this chain has no SOV contribution reserve")
    fields = TERMS | {"job"}
    if "frontier_institution" in genesis:
        from .frontier_institution import check_step_metadata
        fields.add("milestone")
        check_step_metadata(payload)
    if "monetary_constitution" in genesis:
        fields.add("parent")
    scalable = archive.FIELD in genesis
    if scalable:
        fields |= {"archive_paths", "work_id"}
        if "funding" in payload:
            if payload["funding"] != "sponsored" or "contribution_pool" not in genesis:
                raise LedgerError("sponsored funding requires the enrolled contribution pool")
            fields.add("funding")
    _object(payload, fields, "contribution commission")
    if scalable:
        _sha256(payload["work_id"])
        archive.insert(state[FIELD]["archive"]["root"], archive.opening_records(payload), payload["archive_paths"])
    job = _identifier(payload["job"], "contribution job")
    orders = state[FIELD]["commissions"]
    retained = sum(_retain(genesis, row, height) for row in orders.values()) if scalable else len(orders)
    limit = state[FIELD]["active_pages"] * active_commissions.SIZE if active_commissions.FIELD in genesis else MAX_ORDERS
    if job in orders or retained >= limit:
        raise LedgerError("commission identity already used or reserve history capacity reached")
    _terms(genesis, state, payload, height)
    if payload.get("funding") == "sponsored":
        from . import contribution_pool
        contribution_pool.available(genesis, state, payload, height)
        return
    reserve = genesis[FIELD]["account"]
    already_encumbered = 0 if "frontier_institution" in genesis else committed(state, height)
    if payload["amount"] > state["accounts"][reserve]["balance"] - already_encumbered:
        raise LedgerError("commission exceeds uncommitted reserve")


def issue(genesis, state, payload, commissioners, height):
    config = genesis[FIELD]
    check_commission(genesis, state, payload, height)
    _separate(config, [config["account"], payload["payee"], payload["beneficiary"], *commissioners],
              state[FIELD]["governor_successors"])
    if archive.FIELD in genesis:
        stored = state[FIELD]["archive"]
        stored["root"] = archive.insert(stored["root"], archive.opening_records(payload), payload["archive_paths"])
        stored["issued"] += 1
        state[FIELD]["commissions"] = {job: row for job, row in state[FIELD]["commissions"].items()
                                       if _retain(genesis, row, height)}
    extra = {k: payload[k] for k in ("work_id", "funding", "milestone") if k in payload}
    state[FIELD]["commissions"][payload["job"]] = {**extra,
        **{name: payload[name] for name in TERMS},
        "commission_height": height, "commissioners": sorted(commissioners),
    }
    if active_commissions.FIELD in genesis:
        active_commissions.check_row(payload["job"], state[FIELD]["commissions"][payload["job"]])


def reward(ledger, state, item, height):
    genesis = ledger._genesis
    if FIELD not in genesis:
        raise LedgerError("this chain has no SOV contribution reserve")
    config, book = genesis[FIELD], state[FIELD]
    body = item["body"]
    claim = _object(body["payload"], {"job", "criteria", "artifact", "evidence", "parent"}, "contribution claim")
    if claim["parent"] != ledger.tip:
        raise LedgerError("contribution acceptance must bind the certified parent and original commission")
    orders = book["commissions"]
    order = orders.get(_identifier(claim["job"], "contribution job"))
    if (order is None or "reward_height" in order or body["actor"] != order["payee"]
            or claim["criteria"] != order["criteria"] or not order["commission_height"] < height <= order["deadline"]):
        raise LedgerError("claim requires an active unpaid commission with the original payee and criteria")
    if claim["artifact"] == claim["evidence"]:
        raise LedgerError("artifact and acceptance evidence must be distinct commitments")
    for field in ("artifact", "evidence"):
        commitment = _sha256(claim[field])
        if any(commitment in (previous.get("artifact"), previous.get("evidence")) for previous in orders.values()):
            raise LedgerError("previously rewarded contribution artifact or evidence")
    proof_fields = {"beneficiary", "reviewers"}
    if archive.FIELD in genesis:
        proof_fields.add("archive_paths")
    proof = _object(item["proof"], proof_fields, "signed contribution acceptance")
    reviews = _object(proof["reviewers"], label="reviewer endorsements")
    if not config["threshold"] <= len(reviews) <= len(config["reviewers"]) or set(reviews) - set(config["reviewers"]):
        raise LedgerError("reward needs the enrolled reviewer quorum")
    beneficiary = order["beneficiary"]
    _separate(config, [config["account"], body["actor"], beneficiary, *reviews, *order["commissioners"]],
              book["governor_successors"])
    for role, name, signatures in [("beneficiary", beneficiary, proof["beneficiary"]),
                                   *(("reviewer", name, signature) for name, signature in reviews.items())]:
        ledger._authorize(state["accounts"][name]["policy"], signatures, acceptance_message(body, role, name),
                          state["retired_families"])
    if "frontier_institution" in genesis:
        from . import frontier_institution
        frontier_institution.finish(ledger, state, item, order, height)
    elif order.get("funding") == "sponsored":
        from . import contribution_pool
        contribution_pool.settle(ledger, state, item, order, height)
    else:
        state["accounts"][config["account"]]["balance"] -= order["amount"]
        state["accounts"][body["actor"]]["balance"] += order["amount"]
        book["paid"] += order["amount"]
    order.update(artifact=claim["artifact"], evidence=claim["evidence"], reviewers=sorted(reviews), reward_height=height)
    if active_commissions.FIELD in genesis:
        active_commissions.check_row(claim["job"], order)
    if archive.FIELD in genesis:
        stored = book["archive"]
        stored["root"] = archive.insert(stored["root"], archive.closed_records(claim["job"], order), proof["archive_paths"])
        stored["settled"] += 1


def check_balance(genesis, state):
    reserve = genesis[FIELD]["account"]
    encumbered = 0
    if "frontier_institution" in genesis:
        from . import frontier_institution as institution
        encumbered = institution.held(genesis, state, institution.ENDOWMENT)
    if state["accounts"][reserve]["balance"] + encumbered + state[FIELD]["paid"] != genesis["accounts"][reserve]["balance"]:
        raise LedgerError("only an authorized contribution reward may change the finite reserve balance")


def validate_snapshot(genesis, state, height):
    if FIELD not in genesis:
        return
    config = genesis[FIELD]
    fields = {"commissions", "paid", "governor_successors"}
    if archive.FIELD in genesis:
        fields.add("archive")
    if active_commissions.FIELD in genesis:
        fields.add("active_pages")
    book = _object(state[FIELD], fields, "SOV reserve snapshot")
    if "archive" in book:
        stored = _object(book["archive"], {"root", "issued", "settled"}, "commission archive")
        _sha256(stored["root"])
        issued = _integer(stored["issued"], 0, height * (16 if "frontier_institution" in genesis else 1), "archived commissions")
        _integer(stored["settled"], 0, issued, "archived awards")
        if issued == 0 and stored != archive.init():
            raise LedgerError("invalid empty archive")
    successors = _object(book["governor_successors"], label="successor governor enrollments")
    governor_names = set(state["governors"]) | set(state["retired_governors"])
    if set(successors) != governor_names - set(genesis["governors"]) or set(successors) & set(config["affiliations"]):
        raise LedgerError("successor enrollments disagree with authenticated governance history")
    for domain in successors.values():
        _identifier(domain, "successor control domain")
    _separate(config, [config["account"], *config["reviewers"], *state["governors"]], successors)
    account = state["accounts"].get(config["account"])
    if (account is None or account["nonce"] != 0 or account["policy"] != genesis["accounts"][config["account"]]["policy"]
            or "recovery" in account):
        raise LedgerError("reserve custody differs from its frozen genesis account")
    orders = _object(book["commissions"], label="reserve commissions")
    limit = MAX_ORDERS
    if active_commissions.FIELD in genesis:
        opening = genesis[active_commissions.FIELD]["pages"]
        limit = active_commissions.SIZE * _integer(book["active_pages"], opening, active_commissions.MAX_PAGES,
                                                  "current active commission reservation")
    if len(orders) > limit:
        raise LedgerError("reserve snapshot exceeds history capacity")
    paid = 0
    used = set()
    obligations = {}
    for job, order in orders.items():
        if active_commissions.FIELD in genesis:
            active_commissions.check_row(job, order)
        _identifier(job, "contribution job")
        settled = "reward_height" in _object(order, label="reserve work order")
        fields = TERMS | {"commission_height", "commissioners"}
        if "frontier_institution" in genesis:
            fields.add("milestone")
        if archive.FIELD in genesis:
            fields.add("work_id")
            _sha256(order.get("work_id"))
            if "funding" in order:
                if order["funding"] != "sponsored" or "contribution_pool" not in genesis:
                    raise LedgerError("unknown contribution funding designation")
                fields.add("funding")
        _object(order, fields | ({"reward_height", "artifact", "evidence", "reviewers"} if settled else set()),
                "reserve work order")
        start = _integer(order["commission_height"], 1, height, "commission height")
        _terms(genesis, state, order, start)
        if order.get("funding") != "sponsored":
            obligations[start] = obligations.get(start, 0) + order["amount"]
            if not settled:
                release = order["deadline"] + 1
                obligations[release] = obligations.get(release, 0) - order["amount"]
        governors = order["commissioners"]
        if (type(governors) is not list or any(type(name) is not str for name in governors)
                or governors != sorted(set(governors)) or set(governors) - governor_names
                or len(governors) < (2 * len(genesis["governors"])) // 3 + 1):
            raise LedgerError("invalid historical commission quorum")
        reviewers = []
        if settled:
            _integer(order["reward_height"], start + 1, min(height, order["deadline"]), "reward height")
            reviewers = order["reviewers"]
            if (type(reviewers) is not list or any(type(name) is not str for name in reviewers)
                    or reviewers != sorted(set(reviewers)) or set(reviewers) - set(config["reviewers"])
                    or len(reviewers) < config["threshold"]):
                raise LedgerError("invalid historical reviewer quorum")
            for field in ("artifact", "evidence"):
                value = _sha256(order[field])
                if value in used:
                    raise LedgerError("duplicate historical contribution reward")
                used.add(value)
            if order.get("funding") != "sponsored":
                paid += order["amount"]
        _separate(config, [config["account"], order["payee"], order["beneficiary"], *governors, *reviewers], successors)
    reserved = 0
    for moment in sorted(obligations):
        reserved += obligations[moment]
        if reserved > genesis["accounts"][config["account"]]["balance"]:
            raise LedgerError("historical commissions exceeded the reserve")
    total_paid = _integer(book["paid"], label="reserve paid")
    if (total_paid < paid if archive.FIELD in genesis else total_paid != paid):
        raise LedgerError("recorded rewards differ from cumulative reserve disbursements")
    if "frontier_institution" not in genesis and committed(state, height + 1) > state["accounts"][config["account"]]["balance"]:
        raise LedgerError("outstanding commissions exceed reserve")
    check_balance(genesis, state)
