"""Opt-in, valueless continuity trials on the native certified ledger.

Only supplemental reviewer predicates can change. They cannot replace any
signature, lower a quorum, mutate money or execute arbitrary supplied code.
Evidence commitments identify external review inputs, not proof of their truth.
"""
from copy import deepcopy

from . import founder_continuity as fc
from .codec import digest
from .ledger import LedgerError, _integer, _object

FIELD = "continuity_test"
DAY = 86400
BINDINGS = ("instrument", "interpretation", "implementation", "migration",
            "reconstruction", "evidence_policy", "rights", "review", "rehearsal")


def configure(genesis):
    cfg = _object(genesis[FIELD], label="TEST continuity schedule")
    optional = {"enforce_coverage", "panel_recovery"} & cfg.keys()
    _object(cfg, {"minimum_heights", "minimum_seconds", "legal_expiry"} | optional, "TEST continuity schedule")
    if "enforce_coverage" in cfg and cfg["enforce_coverage"] is not True:
        raise LedgerError("unknown TEST coverage rule")
    if "panel_recovery" in cfg:
        if not cfg.get("enforce_coverage"):
            raise LedgerError("panel recovery requires coverage checks")
        _object(cfg["panel_recovery"], label="TEST panel recovery schedule")
    _integer(cfg["minimum_heights"], 1, 1_000_000)
    _integer(cfg["minimum_seconds"], 1, 365 * DAY)
    _integer(cfg["legal_expiry"], 1, 253_402_300_799)
    entry = _object(genesis.get("founder_authority"))
    if (entry.get("schema") != fc.ATOMIC or "certified_time" not in genesis
            or "evolution_registry" in genesis):
        raise LedgerError("continuity TEST requires the timed atomic office")
    if "native_compute" in genesis:
        from sovereign_compute import native
        # Retain the ledger's strict configuration and review pin requirements.
        # This only rehearses the core profile. Financial admission still refuses.
        if (genesis["native_compute"].get("profile") != native.FINANCIAL_PROFILE
                or genesis["compute_admission"] == genesis["financial_authority"]):
            raise LedgerError("continuity TEST requires a distinct core Compute review")


def initialize(current):
    current.update(procedure=[], pending={}, pauses={}, windows={}, last_disposition=None,
                   separate_resolution=True, coverage_gap=False)


def _predicate(nodes, electorate, voters):
    """A forward-only threshold circuit over distinct enrolled reviewer votes.

    A gate consumes earlier results only. The predecessor demands a real
    all-present acceptance path before admitting any next circuit.
    """
    if type(nodes) is not list or not 1 <= len(nodes) <= 48:
        raise LedgerError("invalid reviewer circuit length")
    values, seen = [], set()
    for node in nodes:
        if type(node) is str:
            if node not in electorate or node in seen:
                raise LedgerError("unknown or repeated reviewer")
            seen.add(node)
            values.append(node in voters)
        else:
            _object(node, {"minimum", "inputs"}, "review gate")
            refs = node["inputs"]
            if (type(refs) is not list or not refs or len(refs) > len(values)
                    or any(type(i) is not int or not 0 <= i < len(values) for i in refs)
                    or sorted(set(refs)) != refs):
                raise LedgerError("review gate needs distinct earlier inputs")
            minimum = _integer(node["minimum"], 1, len(refs))
            values.append(sum(values[i] for i in refs) >= minimum)
    if not values[-1]:
        raise LedgerError("predecessor reviewer circuit refused the vote")


def _terminal(c, key, status, height):
    del c["pending"][key]
    c["last_disposition"] = {"proposal": key, "status": status, "height": height}


def advance(authority, height, now):
    """Run on the draft of every timed block, even without a Founder intent."""
    c = authority[fc.FIELD]
    # Expiry applies to the entering block, before any holder act or permit use.
    if "legal_expiry" in c and now >= c["legal_expiry"]:
        c["coverage_expired"] = c["coverage_gap"] = True
    for key, case in list(c["pending"].items()):
        if height > case["terms"]["activation"]:
            _terminal(c, key, "expired", height)
    for window in c["windows"].values():
        if (window["closed"] is None and
                (now >= window["legal_expiry"] or
                 (height >= window["until_height"] and now >= window["until_time"]))):
            window["closed"] = height


def finish(authority, height):
    from .atomic_continuity import covered
    c = authority[fc.FIELD]
    c["coverage_gap"] = not covered(authority, height + 1)
    # In the coverage trial a credential change cannot erase rulings for the
    # same surviving plan. Replacing the plan gives it a new designation ID.
    c["windows"] = {k: v for k, v in c["windows"].items()
                    if ("legal_expiry" in c or v["generation"] == authority["generation"])
                    and k.split("/")[0] in c["designations"]}
    for key, case in list(c["pending"].items()):
        if (case["generation"] != authority["generation"] or authority["suspended"]
                or fc.restricted(authority) or c["coverage_gap"]):
            _terminal(c, key, "invalidated", height)


def amend(chain, state, authority, item, height, reviewers, votes, signers):
    c = authority[fc.FIELD]
    body = item["body"]
    p = body["payload"]
    now = state["certified_time"]["timestamp"]
    if c["coverage_gap"] or p["signers"] != signers:
        raise LedgerError("require coverage and exact current ratifiers")
    if c["procedure"]:
        _predicate(c["procedure"], reviewers, votes)
    phase = p["phase"]
    evidence = p["evidence"]
    fc._evidence(evidence)
    if phase == "publish":
        if len(c["pending"]) >= 4:
            raise LedgerError("too many pending amendments")
        terms = _object(p["proposal"], {*BINDINGS, "activation", "procedure"}, "amendment terms")
        for name in BINDINGS:
            fc._evidence(terms[name])
        if (terms["instrument"] in (c[fc.CHARTER], c["instrument"])
                or terms["procedure"] == c["procedure"]):
            raise LedgerError("need a distinct prospective instrument and rule")
        _integer(terms["activation"], height + 2, label="prospective activation height")
        _predicate(terms["procedure"], reviewers, reviewers)
        key = digest("sovereign.test.notice.v1", body)
        # Publication could have occurred just after the certified timestamp.
        latest = now + chain._genesis["certified_time"]["max_staleness"]
        c["pending"][key] = {"terms": deepcopy(terms), "generation": authority["generation"],
                             "notice": (latest // DAY + 15) * DAY, "ratification": None}
        return
    key = p["proposal"]
    if type(key) is not str or key not in c["pending"]:
        raise LedgerError("no such active proposal")
    case = c["pending"][key]
    terms = case["terms"]
    if phase == "withdraw":
        _terminal(c, key, "withdrawn", height)
        return
    if now < case["notice"]:
        raise LedgerError("fourteen complete UTC days required")
    roster = digest("sovereign.test.electorates.v1", [state["validators"], state["governors"], reviewers])
    if phase == "ratify":
        if case["ratification"] is not None or height >= terms["activation"]:
            raise LedgerError("duplicate or late ratification")
        case["ratification"] = {"roster": roster, "evidence": evidence, "signers": signers}
        return
    if phase != "activate" or height != terms["activation"]:
        raise LedgerError("wrong activation phase or boundary")
    if case["ratification"] != {"roster": roster, "evidence": evidence, "signers": signers}:
        raise LedgerError("activation requires the same current ratification")
    for other in list(c["pending"]):
        if other != key:
            _terminal(c, other, "superseded", height)
    _terminal(c, key, "activated", height)
    c.update(procedure=terms["procedure"], instrument=terms["instrument"], revision=p["revision"])


def pause(c, authority, payload, height, now, cfg):
    event = payload.get("event")
    if not event:
        raise LedgerError("require exact event for a timed hold")
    if event in fc.EVENTS["stewardship"]:
        return
    if c["pauses"].get(event) == authority["generation"] or now >= cfg["legal_expiry"]:
        raise LedgerError("pause already used or legal deadline reached")
    c["pauses"][event] = authority["generation"]
    eligible = {key: plan["through_height"] for key, plan in c["designations"].items()
                if event in plan["events"] and plan["not_before"] <= height <= plan["through_height"]
                and ("legal_expiry" not in c or key + "/" + event not in c["windows"])}
    if "legal_expiry" in c and payload["designation"] not in eligible:
        raise LedgerError("adjudicated designation cannot restart its clock")
    c["dispute"].update(start=height, parent=payload["parent"], generation=authority["generation"],
                        eligible=eligible)


def resolve(c, dispute, upheld, height, now, cfg):
    eligible = dispute.get("eligible", {})
    if (type(upheld) is not list or any(type(key) is not str or key not in eligible for key in upheld)
            or sorted(set(upheld)) != upheld):
        raise LedgerError("require exact timely designations")
    for key in eligible:
        # A denial is terminal for this opportunity even during the old window.
        c["windows"][key + "/" + dispute["event"]] = {
            "case": dispute["case"], "generation": dispute["generation"], "ruling": height,
            "until_height": height + max(cfg["minimum_heights"], eligible[key] - dispute["start"]),
            "until_time": now + cfg["minimum_seconds"], "legal_expiry": cfg["legal_expiry"],
            "closed": height if key not in upheld or now >= cfg["legal_expiry"] else None,
        }


def activation_window(c, authority, payload, plan, height, now, cfg):
    if plan["mode"] == "stewardship":
        return fc._window(plan, height)
    if now >= cfg["legal_expiry"]:
        raise LedgerError("legal deadline reached")
    window = c["windows"].get(payload["designation"] + "/" + payload["event"])
    if not window or ("legal_expiry" not in c and window["generation"] != authority["generation"]):
        return fc._window(plan, height)
    if height <= window["ruling"] or window["closed"] not in (None, height):
        raise LedgerError("adjudicated opportunity closed")
