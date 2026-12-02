"""Genesis-specified time, vesting, custody and annual release rules for valueless native assets."""

from calendar import monthrange
from datetime import datetime, timezone
from time import time

from . import omega_reserve
from .codec import canonical, digest
from .ledger import LedgerError, _identifier, _integer, _object, tx_message

FIELD = "monetary_constitution"
PROFILE = "parameterized-valueless-monetary-policy-v1"
CLOCK = "attest_monetary_time"
# Maximum whole second representable by the proleptic Gregorian UTC calendar.
UTC_MAX = 253_402_300_799


def _utc(seconds):
    return datetime.fromtimestamp(_integer(seconds, 0, UTC_MAX, "UTC second"), timezone.utc)


def complete_months(start, now):
    origin, current = _utc(start), _utc(now)
    if current < origin:
        raise LedgerError("certified monetary time predates genesis")
    months = (current.year - origin.year) * 12 + current.month - origin.month
    anniversary = origin.replace(year=current.year, month=current.month,
                                 day=min(origin.day, monthrange(current.year, current.month)[1]))
    return months - int(current < anniversary)


def _check_domains(genesis, state):
    config = genesis[FIELD]
    enrollments = genesis[omega_reserve.FIELD]
    names = [*allocated_roles(genesis), *config["time_attestors"],
             *enrollments["reviewers"], *state["governors"]]
    omega_reserve._separate(enrollments, names, state[omega_reserve.FIELD]["governor_successors"])


def custody_names(genesis):
    config = genesis[FIELD]
    names = [genesis["omega_treasury"]["account"], genesis["omega_reserve"]["account"],
             *config["budgets"].values(), *config["vesting"]]
    if "contribution_pool" in genesis:
        names.append(_identifier(_object(genesis["contribution_pool"], label="contribution pool policy").get("account")))
    return names


def allocated_roles(genesis):
    return set(custody_names(genesis))


def check_fee_roles(genesis, state):
    roles = allocated_roles(genesis)
    enrollment = genesis[omega_reserve.FIELD]["affiliations"]
    role_domains = {enrollment.get(name) for name in roles} - {None}
    payees = state.get("validator_payees", {}).values()
    if roles.intersection(payees) or any(enrollment.get(name) in role_domains for name in payees):
        raise LedgerError("an allocation or contribution pool cannot receive validator compensation")
    forbidden = roles - {genesis["omega_treasury"]["account"]}
    collector = genesis.get("native_fees", {}).get("collector")
    if collector in forbidden or (collector != genesis["omega_treasury"]["account"] and
                                  enrollment.get(collector) in {enrollment.get(n) for n in forbidden} - {None}):
        raise LedgerError("fee collection cannot replenish designated custody or the contribution pool")


def configure(genesis, state):
    config = _object(genesis[FIELD], {"profile", "annual_limit", "budgets", "vesting", "start_utc", "time_attestors"},
                     "monetary constitution")
    if (config["profile"] != PROFILE or "financial_authority" in genesis or "native_asset" not in genesis
            or omega_reserve.FIELD not in genesis or "omega_treasury" not in genesis):
        raise LedgerError("monetary constitution requires explicitly valueless native reserve and treasury")
    _integer(config["annual_limit"], 0, genesis[omega_reserve.FIELD]["ceiling"], "annual gross release limit")
    origin = _utc(config["start_utc"])
    for label, name in _object(config["budgets"], label="designated budget accounts").items():
        _identifier(label, "budget designation")
        _identifier(name, "budget account")
    for name, terms in _object(config["vesting"], label="account vesting schedule").items():
        _identifier(name, "vesting account")
        _object(terms, {"cliff_months", "term_months"}, "vesting terms")
        term = _integer(terms["term_months"], 1, (9999-origin.year)*12 + 12-origin.month, "vesting duration")
        _integer(terms["cliff_months"], 0, term, "vesting cliff")
    names = custody_names(genesis)
    if len(set(names)) != len(names) or not set(names).issubset(state["accounts"]):
        raise LedgerError("each named monetary role requires a distinct existing account")
    committee = config["time_attestors"]
    if (type(committee) is not list or not 3 <= len(committee) <= 8
            or any(type(name) is not str or name not in state["accounts"] for name in committee)
            or committee != sorted(set(committee))):
        raise LedgerError("select three to eight distinct sorted clock authorities")
    check_fee_roles(genesis, state)
    _check_domains(genesis, state)
    annual = {"current_year_total": 0} if "commission_archive" in genesis else {"settlement_years": {}}
    state[FIELD] = {"utc": config["start_utc"], **annual, "retired_credentials": {}}


def monetary_identities(genesis):
    config = genesis[FIELD]
    return allocated_roles(genesis) | set(config["time_attestors"]) | set(genesis[omega_reserve.FIELD]["reviewers"])


def public_credentials(record):
    return set(record["policy"]["keys"].values()) | set(record.get("recovery", {}).get("keys", {}).values())


def preserve_credentials(genesis, state, actor, before):
    if actor in monetary_identities(genesis):
        retired = state[FIELD]["retired_credentials"]
        for key in before - public_credentials(state["accounts"][actor]):
            retired[digest("monetary-role-key-v1", key)] = actor


def check_credentials(state, public_keys, identity):
    retired = state[FIELD]["retired_credentials"]
    for key in public_keys:
        previous = retired.get(digest("monetary-role-key-v1", key))
        if previous is not None and previous != identity:
            raise LedgerError("credential previously enrolled to another protected monetary role")


def time_message(body, identity):
    return b"SOV/valueless-clock/v1\x00" + canonical({"identity": _identifier(identity), "transaction": body})


def sign_observed_time(ledger, identity, keys, body):
    """Signing-side check for an independently operated host with a trustworthy UTC clock."""
    from .wallet import sign_message

    config = ledger.genesis.get(FIELD)
    if (config is None or identity not in config["time_attestors"] or body.get("kind") != CLOCK
            or body.get("actor") not in config["time_attestors"] or body.get("chain_id") != ledger.chain_id):
        raise LedgerError("clock signature requires an enrolled authority on the pinned chain")
    payload = _object(body["payload"], {"utc", "parent"}, "clock endorsement")
    _utc(payload["utc"])
    if (payload["parent"] != ledger.tip or not ledger.state[FIELD]["utc"] < payload["utc"] <= int(time())):
        raise LedgerError("clock signer requires an observed UTC time after the certified parent clock")
    record = ledger.state["accounts"][identity]
    if {a: key.public_key for a, key in keys.items()} != record["policy"]["keys"]:
        raise LedgerError("clock wallet differs from the enrolled authority")
    return sign_message(ledger.crypto, keys, tx_message(body) if identity == body["actor"] else time_message(body, identity))


def advance(ledger, state, item):
    config = ledger._genesis.get(FIELD)
    if config is None:
        raise LedgerError("genesis did not authorize monetary time observations")
    body, proof = item["body"], item["proof"]
    actor = body["actor"]
    seats = set(config["time_attestors"])
    quorum = 2 * len(seats) // 3 + 1
    if actor not in seats or actor in proof or len(proof) + 1 < quorum or set(proof) - seats:
        raise LedgerError("a clock observation requires more than two-thirds of enrolled clock authorities")
    payload = _object(body["payload"], {"parent", "utc"}, "UTC observation")
    _utc(payload["utc"])
    if payload["parent"] != ledger.tip or payload["utc"] <= state[FIELD]["utc"]:
        raise LedgerError("clock observation must advance UTC on its exact certified parent")
    for name, signature in proof.items():
        ledger._authorize(state["accounts"][name]["policy"], signature, time_message(body, name), state["retired_families"])
    if "current_year_total" in state[FIELD]:
        origin = config["start_utc"]
        if complete_months(origin, payload["utc"]) // 12 != complete_months(origin, state[FIELD]["utc"]) // 12:
            state[FIELD]["current_year_total"] = 0
    state[FIELD]["utc"] = payload["utc"]


def inspection(genesis, state, height):
    """State as of height, including obligations still payable at the next height."""
    origin, clock = genesis[FIELD]["start_utc"], state[FIELD]["utc"]
    months = complete_months(origin, clock)
    vesting = {}
    for account, schedule in genesis[FIELD]["vesting"].items():
        principal = genesis["accounts"][account]["balance"]
        vested = (0 if months < schedule["cliff_months"] else
                  principal * min(months, schedule["term_months"]) // schedule["term_months"])
        vesting[account] = {"vested": vested, "locked": principal - vested}
    year = months // 12
    orders = state[omega_reserve.FIELD]["commissions"]
    if "current_year_total" in state[FIELD]:
        released = state[FIELD]["current_year_total"]
    else:
        released = sum(orders[job]["amount"] for job, vintage in state[FIELD]["settlement_years"].items() if vintage == year)
    if "frontier_institution" in genesis:
        from . import frontier_institution
        committed = frontier_institution.held(genesis, state)
    else:
        committed = omega_reserve.committed(state, height + 1)
        if "contribution_pool" in genesis:
            from . import frontier_institution
            committed += frontier_institution.held(genesis, state, "sponsored")
    return {"utc": clock, "elapsed_months": months, "year": year, "vesting": vesting, "annual_released": released, "annual_committed": committed,
            "annual_available": genesis[FIELD]["annual_limit"] - released - committed}


def apply_bounds(genesis, state, body, height):
    clock = state[FIELD]
    if body["kind"] == omega_reserve.REWARD:
        year = complete_months(genesis[FIELD]["start_utc"], clock["utc"]) // 12
        job = body["payload"]["job"]
        order = state[omega_reserve.FIELD]["commissions"][job]
        if "current_year_total" in clock:
            clock["current_year_total"] += order["amount"]
        else:
            clock["settlement_years"][job] = year
    view = inspection(genesis, state, height)
    # Orders due at this inclusion height still consumed budget when a new order was authorized.
    if body["kind"] == omega_reserve.COMMISSION and (
            view["annual_released"] + omega_reserve.committed(state, height) > genesis[FIELD]["annual_limit"]):
        raise LedgerError("commission exceeds uncommitted annual reserve release limit")
    _validate_balances(genesis, state, view)
    if body["kind"] == "replace_governor":
        _check_domains(genesis, state)


def _validate_balances(genesis, state, view):
    for account, schedule in view["vesting"].items():
        if state["accounts"][account]["balance"] < schedule["locked"]:
            raise LedgerError("transaction would spend unvested principal")
    if view["annual_available"] < 0:
        raise LedgerError("gross reserve releases and outstanding commitments exceed the annual limit")
    check_fee_roles(genesis, state)


def validate_snapshot(genesis, state, height):
    if FIELD not in genesis:
        return
    archive = "commission_archive" in genesis
    annual = "current_year_total" if archive else "settlement_years"
    book = _object(state[FIELD], {"utc", annual, "retired_credentials"}, "monetary calendar state")
    retired = _object(book["retired_credentials"], label="historical monetary credentials")
    from .custody import _commitment
    owners = monetary_identities(genesis)
    if set(genesis["accounts"]) - set(state["accounts"]):
        raise LedgerError("snapshot removed an account from the original allocation or authority registry")
    for owner in owners:
        initial = set(genesis["accounts"][owner]["policy"]["keys"].values())
        for key in initial - public_credentials(state["accounts"][owner]):
            if retired.get(digest("monetary-role-key-v1", key)) != owner:
                raise LedgerError("snapshot omitted a retired genesis role credential")
    for commitment, owner in retired.items():
        _commitment(commitment, "historical monetary credential")
        if type(owner) is not str or owner not in owners:
            raise LedgerError("unknown historical monetary credential owner")
    for identity, record in state["accounts"].items():
        check_credentials(state, public_credentials(record), identity)
    for field in ("governors", "validators"):
        for policy in state[field].values():
            check_credentials(state, policy["keys"].values(), None)
    if archive:
        cumulative = state[omega_reserve.FIELD]["paid"]
        if "contribution_pool" in genesis:
            cumulative += int(state["contribution_pool"]["paid"])
        _integer(book["current_year_total"], 0, min(genesis[FIELD]["annual_limit"], cumulative), "annual reserve paid")
        _check_domains(genesis, state)
        _validate_balances(genesis, state, inspection(genesis, state, height))
        return
    vintages = _object(book["settlement_years"], label="reserve payment years")
    orders = state[omega_reserve.FIELD]["commissions"]
    if set(vintages) != {job for job, order in orders.items() if "reward_height" in order}:
        raise LedgerError("calendar register differs from settled orders")
    year = complete_months(genesis[FIELD]["start_utc"], book["utc"]) // 12
    totals, previous_year = {}, 0
    for job in sorted(vintages, key=lambda job: orders[job]["reward_height"]):
        vintage = _integer(vintages[job], previous_year, year, "monotonic reserve payment year")
        previous_year = vintage
        totals[vintage] = totals.get(vintage, 0) + orders[job]["amount"]
    if any(amount > genesis[FIELD]["annual_limit"] for amount in totals.values()):
        raise LedgerError("historical reserve releases exceeded the annual ceiling")
    _check_domains(genesis, state)
    _validate_balances(genesis, state, inspection(genesis, state, height))
