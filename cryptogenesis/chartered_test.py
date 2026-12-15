"""Opt-in, valueless continuity trials on the native certified ledger.

Supplemental vote and evidence programs can change. They cannot replace any
signature, lower a quorum, mutate money or execute arbitrary supplied code.
Evidence commitments identify external review inputs, not proof of their truth.
"""
from copy import deepcopy

from . import founder_continuity as fc
from .codec import digest
from .ledger import LedgerError, _integer, _object

FIELD = "continuity_test"
DAY = 86400
EXTENDED = "sovereign.test.chartered-obligations.v2"
SPAN = "sovereign.test.vote-span.gf2.v1"
BINDINGS = ("instrument", "interpretation", "implementation", "migration",
            "reconstruction", "evidence_policy", "rights", "review", "rehearsal")


OPENING = "opening_continuity"


def schedule(genesis):
    """No implicit upgrade. Either schedule changes the origin and its signed book."""
    return genesis.get(OPENING, genesis.get(FIELD))


def configure(genesis):
    cfg = _object(schedule(genesis), label="TEST continuity schedule")
    if OPENING in genesis:
        # Review build only. Do not expose the emergency panel installation
        # or dynamic roster paths through the ordinary enrollment.
        from . import continuity_machine
        if (FIELD in genesis or cfg.get("profile") != EXTENDED
                or cfg.get("verification_handoff") != continuity_machine.ABI
                or cfg.get("joint_rulings") is not True or "roster_review" in cfg
                or len(genesis.get("validators", {})) != 4):
            raise LedgerError("incomplete or ambiguous opening continuity schedule")
        _object(cfg.get("panel_recovery"), {"adjudication", "review"}, "opening review bodies")
    optional = {"enforce_coverage", "panel_recovery", "roster_review"} & cfg.keys()
    if OPENING in genesis and "candidate_text" in cfg:
        from . import chartered_procedure
        review = _object(cfg["panel_recovery"]["review"])
        terms = _object(review.get("monetary_terms"))
        if (cfg["candidate_text"] != chartered_procedure.V333_CONSTITUTION
                or terms.get("document") != cfg["candidate_text"]
                or "procedure_admission" not in cfg or not cfg.get("event_cases")):
            raise LedgerError("inconsistent candidate instruments")
        optional.update({"candidate_text", "forum"})
        if "admission_host" in cfg:
            fc._evidence(cfg["admission_host"])
            optional.add("admission_host")
    if cfg.get("profile") == EXTENDED and cfg.get("enforce_coverage") is True:
        optional.add("profile")
        if "procedure_admission" in cfg:
            from . import chartered_procedure
            optional.add(chartered_procedure.FIELD)
            if "event_cases" in cfg:
                panel = _object(cfg.get("panel_recovery"), label="TEST panel schedule")
                if cfg["event_cases"] is not True or "adjudication" not in panel:
                    raise LedgerError("event cases require independent TEST adjudication")
                optional.add("event_cases")
                if "joint_rulings" in cfg:
                    if cfg["joint_rulings"] is not True:
                        raise LedgerError("unknown TEST coordination rule")
                    optional.add("joint_rulings")
            chartered_procedure.configure(genesis, cfg)
            if "verification_handoff" in cfg:
                from . import continuity_machine
                optional.add(continuity_machine.FIELD)
                if cfg[continuity_machine.FIELD] != continuity_machine.ABI:
                    raise LedgerError("unsupported verification handoff")
    _object(cfg, {"minimum_heights", "minimum_seconds", "legal_expiry"} | optional, "TEST continuity schedule")
    if "enforce_coverage" in cfg and cfg["enforce_coverage"] is not True:
        raise LedgerError("unknown TEST coverage rule")
    if "roster_review" in cfg:
        from .ledger import SOV_DYNAMIC_ROSTER_PROFILE
        if (cfg["roster_review"] is not True or not cfg.get("enforce_coverage")
                or genesis.get("validator_capacity") != SOV_DYNAMIC_ROSTER_PROFILE):
            raise LedgerError("roster review requires the covered dynamic TEST profile")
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


def check_reviewer(chain, state, name, policy):
    if not schedule(chain._genesis).get("roster_review"):
        return chain._ensure_distinct_keys(state, policy)
    from .dynamic_sov_roster import REVIEWERS
    # Checking an already enrolled reviewer is not a second role assignment.
    # Exclude only the identical reservation, retaining all other conflicts.
    roster = state[REVIEWERS]
    if roster.get(name) != policy:
        raise LedgerError("reviewer differs from the enrolled roster policy")
    others = {n: p for n, p in roster.items() if n != name}
    chain._ensure_distinct_keys({**state, REVIEWERS: others}, policy)


def initialize(current, cfg):
    # Never reinterpret an existing chartered history as admitting the new rules.
    if cfg.get("profile") == EXTENDED:
        current.update(profile=EXTENDED, dispositions={})
        if cfg.get("event_cases"):
            current["event_cases"] = True
            if cfg.get("joint_rulings"):
                current["joint_rulings"] = True
        if "procedure_admission" in cfg:
            from . import chartered_procedure
            current.update(verification=None, instrument=cfg.get("candidate_text", chartered_procedure.CONSTITUTION))
            if "candidate_text" in cfg:
                current["candidate_text"] = cfg["candidate_text"]
                if "admission_host" in cfg:
                    current["admission_host"] = cfg["admission_host"]
            if "verification_handoff" in cfg:
                current["verification_handoff"] = cfg["verification_handoff"]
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


def transition_pins(current, rule):
    """Bind the actual program and the single live-state migration in either direction.

    The evaluator itself is part of the installed binary. Public review,
    interpretation and rights evidence still require external verification.
    """
    return {
        "implementation": digest("sovereign.test.vote-program.v1", rule),
        "migration": digest("sovereign.test.replace-predicate.v1", [
            current["instrument"], current["revision"], current["procedure"], rule,
        ]),
    }


def _spans(masks, target):
    """Binary elimination. Each selected row can contribute at most once."""
    pivots = {}
    for value in masks:
        while value:
            bit = value.bit_length()
            if bit not in pivots:
                pivots[bit] = value
                break
            value ^= pivots[bit]
    while target:
        pivot = pivots.get(target.bit_length())
        if pivot is None:
            return False
        target ^= pivot
    return True


def _span(rule, reviewers, voters, unanimous):
    _object(rule, {"schema", "target", "rows"}, "vote program")
    rows = rule["rows"]
    if rule["schema"] != SPAN or type(rows) is not list or not 1 <= len(rows) <= 48:
        raise LedgerError("unsupported vote program")
    target = _integer(rule["target"], 1, 2**32 - 1)
    masks = []
    for row in rows:
        _object(row, label="vote row")
        if "reviewer" in row:
            _object(row, {"reviewer", "mask"}, "reviewer row")
            name = row["reviewer"]
            if type(name) is not str or name not in reviewers:
                raise LedgerError("unknown program reviewer")
            selected = name in voters
        else:
            _object(row, {"unanimous", "mask"}, "body row")
            if row["unanimous"] not in ("governors", "participants"):
                raise LedgerError("unknown program body")
            selected = row["unanimous"] in unanimous
        mask = _integer(row["mask"], 1, 2**32 - 1)
        if selected:
            masks.append(mask)
    return _spans(masks, target)


def _admit(current, terms, reviewers, roles=None):
    from itertools import combinations

    rule = terms["procedure"]
    if "verification_handoff" in current:
        from . import continuity_machine
        continuity_machine.check(current, terms, roles)
    elif type(rule) is dict or type(current["procedure"]) is dict:
        if any(terms[k] != v for k, v in transition_pins(current, rule).items()):
            raise LedgerError("vote program or migration differs from proposal")
    if type(rule) is not dict:
        return _predicate(rule, reviewers, reviewers)
    # Demonstrate both outcomes with lawful base quorums. Only the installed
    # predecessor checks the real signatures. No candidate vote is counted.
    # At most 21 combinations for the enrolled 4- or 7-member review body.
    quorum = 2 * len(reviewers) // 3 + 1
    if (not _span(rule, reviewers, reviewers, ())
            or all(_span(rule, reviewers, subset, ()) for subset in combinations(sorted(reviewers), quorum))):
        raise LedgerError("vote program needs a reachable acceptance and a quorate refusal")


def _terminal(c, key, status, height):
    if "dispositions" in c:
        c["dispositions"][key] = {"status": status, "height": height}
    del c["pending"][key]
    c["last_disposition"] = {"proposal": key, "status": status, "height": height}


def advance(authority, height, now):
    """Run on the draft of every timed block, even without a Founder intent."""
    c = authority[fc.FIELD]
    if "dispositions" in c:
        c["dispositions"] = {}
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
    steward = c["stewardship"]
    if "profile" in c and steward and height == c["designations"][steward["designation"]]["through_height"]:
        # The final actionable height is inclusive. Retain the case for a
        # separately witnessed restoration, without carrying any spending power.
        steward.update(remaining=[], expired_at=height)
        for key, permit in list(authority["permits"].items()):
            if "stewardship" in permit:
                del authority["permits"][key]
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
    roles = schedule(chain._genesis).get("procedure_admission")
    if roles:
        from . import chartered_procedure
        rights = chartered_procedure.consent(chain, state, item, roles)
    if type(c["procedure"]) is dict:
        unanimous = {role for role, roster in (("governors", "governors"), ("participants", "validators"))
                     if set(signers[role]) == state[roster].keys()}
        if not _span(c["procedure"], reviewers, votes, unanimous):
            raise LedgerError("predecessor vote program refused the vote")
    elif c["procedure"]:
        _predicate(c["procedure"], reviewers, votes)
    phase = p["phase"]
    evidence = p["evidence"]
    fc._evidence(evidence)
    if phase == "publish":
        if len(c["pending"]) >= 4:
            raise LedgerError("too many pending amendments")
        fields = {*BINDINGS, "activation", "procedure"}
        if roles:
            fields.update(("reports", "verification"))
        if "admission_host" in c and "handoff" in _object(p["proposal"]):
            fields.add("handoff")
        terms = _object(p["proposal"], fields, "amendment terms")
        if "handoff" in terms:
            # No executable input. The predecessor's review, notice, consent,
            # ratification and activation cover the exact transition together.
            handoff = _object(terms["handoff"], {"previous", "installed", "environment",
                                                "specification", "equivalence"}, "host handoff")
            for value in handoff.values():
                fc._evidence(value)
            if handoff["previous"] != c["admission_host"] or handoff["installed"] == handoff["previous"]:
                raise LedgerError("require the current host and a distinct successor")
        for name in BINDINGS:
            fc._evidence(terms[name])
        if (terms["instrument"] in (c[fc.CHARTER], c["instrument"])
                or ("handoff" not in terms and terms["procedure"] == c["procedure"] and
                    (not roles or terms["verification"] == c["verification"]))):
            raise LedgerError("need a distinct prospective instrument and rule")
        _integer(terms["activation"], height + 2, label="prospective activation height")
        if "profile" not in c and type(terms["procedure"]) is dict:
            raise LedgerError("vote program requires explicit TEST enrollment")
        _admit(c, terms, reviewers, roles)
        if roles and "verification_handoff" not in c:
            chartered_procedure.check(c, terms, roles)
        key = digest("sovereign.test.notice.v1", body)
        # Publication could have occurred just after the certified timestamp.
        latest = now + chain._genesis["certified_time"]["max_staleness"]
        c["pending"][key] = {"terms": deepcopy(terms), "generation": authority["generation"],
                             "notice": (latest // DAY + 15) * DAY, "ratification": None}
        if "profile" in c:
            c["pending"][key]["published_evidence"] = evidence
        if roles:
            c["pending"][key]["rights"] = rights
        return
    key = p["proposal"]
    if type(key) is not str or key not in c["pending"]:
        raise LedgerError("no such active proposal")
    case = c["pending"][key]
    terms = case["terms"]
    if phase == "withdraw":
        _terminal(c, key, "withdrawn", height)
        return
    if case.get("published_evidence", evidence) != evidence:
        raise LedgerError("changed evidence requires fresh notice")
    if roles:
        if rights != case["rights"]:
            raise LedgerError("changed rights require new notice")
        if "verification_handoff" in c:
            _admit(c, terms, reviewers, roles)
        else:
            chartered_procedure.check(c, terms, roles)
    if now < case["notice"]:
        raise LedgerError("fourteen complete UTC days required")
    roster = digest("sovereign.test.electorates.v1", [state["validators"], state["governors"], reviewers])
    if phase == "ratify":
        old = case["ratification"]
        if old and old["evidence"] != evidence:
            raise LedgerError("changed evidence requires fresh notice")
        if (old and ("profile" not in c or old["roster"] == roster)) or height >= terms["activation"]:
            raise LedgerError("duplicate or late ratification")
        case["ratification"] = {"roster": roster, "evidence": evidence, "signers": signers}
        return
    if phase != "activate" or height != terms["activation"]:
        raise LedgerError("wrong activation phase or boundary")
    if case["ratification"] != {"roster": roster, "evidence": evidence, "signers": signers}:
        raise LedgerError("activation requires the same current ratification")
    if "verification_handoff" not in c:
        _admit(c, terms, reviewers)
    for other in list(c["pending"]):
        if other != key:
            _terminal(c, other, "superseded", height)
    _terminal(c, key, "activated", height)
    if roles:
        c["verification"] = terms["verification"]
    if "handoff" in terms:
        if c["admission_host"] != terms["handoff"]["previous"]:
            raise LedgerError("admission predecessor changed")
        c["admission_host"] = terms["handoff"]["installed"]
        c["last_handoff"] = dict(height=height, proposal=key, transition=terms["handoff"])
    c.update(procedure=terms["procedure"], instrument=terms["instrument"], revision=p["revision"])


def pause(c, authority, payload, height, now, cfg, dispute):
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
    dispute.update(start=height, parent=payload["parent"], generation=authority["generation"],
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
