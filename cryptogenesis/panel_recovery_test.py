"""Narrow valueless trial of a standing pause and one ordered governor repair.

Two permanent vacancies in a four-seat body with no ordinary alternates,
concurrent credential loss, an uncontested appointment and one reserve only.
An optional dispute schedule requires a separate hearing and mandatory appellate
review (or direct escalation on missed deadlines). These bodies certify only
the merits of a continuity hold, never appointments or activation.
Control of organizations and the truth of external evidence need separate review.
"""
from copy import deepcopy

from . import founder_continuity as fc
from .codec import canonical, digest
from .ledger import LedgerError, _identifier, _object

ENROLL = "enroll_panel_plan"
CANCEL = "cancel_panel_plan"
HOLD = "panel_protective_pause"
NOTICE = "panel_restoration_notice"
INSTALL = "panel_restore_governor"
REVIEW = "review_continuity_hold"
DECISIONS = (ENROLL, CANCEL, HOLD, NOTICE, INSTALL, REVIEW)
COURTS = ("hearing", "appeal")
PERMANENT = ("death", "permanent-incapacity", "irrevocable-resignation")
BODIES = ("certification", "confirmation")


def message(body, role):
    return b"SOVEREIGN/TEST/panels/v1\x00" + canonical([role, body])


def _vote(chain, state, members, votes, body, role):
    _object(votes, label=role)
    if not votes.keys() <= members.keys() or len(votes) <= 2 * len(members) // 3:
        raise LedgerError("missing full panel quorum for " + role)
    for name, sig in votes.items():
        fc._authorize(chain, state, members[name], sig, message(body, role))


def validate(chain, state, schedule):
    from . import financial_gate

    fields = {*BODIES, "reserve", "review", "order", "terms", "alternates"}
    _object(schedule, fields | ({"adjudication"} & schedule.keys()), "panel schedule")
    fc._evidence(schedule["terms"])
    order = schedule["order"]
    if (schedule["alternates"] != [] or type(order) is not list or len(order) != 4
            or any(type(n) is not str for n in order) or sorted(order) != sorted(state["governors"])):
        raise LedgerError("TEST panel plan requires four exact seats without ordinary alternates")
    review = _object(schedule["review"])
    if (review.get("schema") != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(review) != chain._genesis["financial_authority"]):
        raise LedgerError("unrecognized panel plan review policy")
    rosters = {k: schedule[k] for k in (*BODIES, "reserve")}
    rosters["review"] = review.get("authorities")
    if "adjudication" in schedule:
        courts = _object(schedule["adjudication"], {*COURTS, "rules"}, "dispute schedule")
        fc._evidence(courts["rules"])
        rosters.update({k: courts[k] for k in COURTS})
    _distinct(chain, state, rosters)


def _distinct(chain, state, rosters):
    from . import founder_authority as fa

    used, names = set(), set()
    for label, roster in rosters.items():
        _object(roster)
        if len(roster) != (1 if label == "reserve" else 4):
            raise LedgerError("incomplete TEST panel plan roster")
        for name, policy in roster.items():
            _identifier(name)
            if (name in names or name == "governance" or fa.protects_identity(state, name)
                    or any(name in state.get(group, ()) for group in (
                        "accounts", "validators", "governors", "retired_validators", "retired_governors"))):
                raise LedgerError("independent panel identities required")
            names.add(name)
            chain._policy(policy, state["retired_families"], expected_version=1,
                          admitted=chain._admitted_algorithms(state))
            if label == "review":
                from .chartered_test import check_reviewer
                check_reviewer(chain, state, name, policy)
            else:
                chain._ensure_distinct_keys(state, policy)
            chain._unique_genesis_keys(policy, used)


def validate_opening(chain, state, cfg):
    """Separate decision bodies. No governor replacement or emergency grant."""
    from . import financial_gate
    panel = cfg["panel_recovery"]
    review = _object(panel["review"], label="opening reviewer policy")
    if (review.get("schema") != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(review) != chain._genesis["financial_authority"]):
        raise LedgerError("opening reviewers must match the exact enrolled authority")
    courts = _object(panel["adjudication"], {*COURTS, "rules"}, "opening courts")
    fc._evidence(courts["rules"])
    rosters = {"review": review.get("authorities"), **{k: courts[k] for k in COURTS}}
    if "candidate_text" in cfg:
        rosters["forum"] = cfg["forum"]
    _distinct(chain, state, rosters)


def open_review(cfg, dispute, now):
    if "adjudication" in cfg.get("panel_recovery", {}):
        dispute["review"] = dict(received=now, status=now, assigned=False, ruling=None, final=None)


def _review(chain, state, item, height, cfg, dispute, now):
    from .chartered_test import DAY

    body = item["body"]
    p = body["payload"]
    fields = {"decision", "parent", "case", "phase", "evidence"}
    phase = p.get("phase")
    if phase in ("ruling", "appeal"):
        fields |= {"upheld", "hearing_record"}
    _object(p, fields, "dispute review")
    if (not dispute or "review" not in dispute or p["case"] != dispute["case"]
            or body["valid_until"] != height or item["signatures"] or item["proof"]
            or now >= cfg["legal_expiry"]):
        raise LedgerError("require an exact active TEST dispute and no delegated powers")
    fc._evidence(p["evidence"])
    review = dispute["review"]
    # The policy uses the latest possible certification time for deadlines.
    # The initial receipt stays fixed, even across restoration and roster changes.
    margin = chain._genesis["certified_time"]["max_staleness"]
    deadline = min(review["status"] + 7 * DAY, review["received"] + 30 * DAY)
    appellate = review["ruling"] is not None or now > deadline + margin
    role = "appeal" if appellate else "hearing"
    allowed = ("status", "ruling") if review["assigned"] else ("assign",)
    if appellate:
        allowed = ("appeal",)
    elif now + margin > deadline:
        raise LedgerError("uncertain dispute deadline, await certified time")
    if review["final"] is not None or phase not in allowed:
        raise LedgerError("wrong dispute stage or mandatory escalation to appeal")
    courts = cfg["panel_recovery"]["adjudication"]
    # New conflicts with an office, wallet, witness or governor must also hold.
    _distinct(chain, state, {k: courts[k] for k in COURTS})
    _vote(chain, state, courts[role], item["approvals"], body, role)
    if phase in ("assign", "status"):
        review.update(status=now, assigned=True)
        return
    fc._evidence(p["hearing_record"])
    upheld = p["upheld"]
    if (type(upheld) is not list or any(type(k) is not str or k not in dispute.get("eligible", {})
                                        for k in upheld) or sorted(set(upheld)) != upheld):
        raise LedgerError("judgment must identify timely designations")
    record = dict(receipt=digest("sovereign.test.judgment.v1", item), upheld=list(upheld))
    if appellate:
        record["escalated"] = review["ruling"] is None
        review["final"] = record
    else:
        review["ruling"] = record


def apply(chain, state, authority, item, height):
    from . import chartered_test as ct

    cfg = ct.schedule(chain._genesis)
    schedule = cfg["panel_recovery"]
    body = item["body"]
    p = body["payload"]
    decision = p["decision"]
    c = authority[fc.FIELD]
    now = state["certified_time"]["timestamp"]
    fc._parent(chain, p)
    if decision == REVIEW:
        return _review(chain, state, item, height, cfg, fc._pending(c, p.get("case")), now)
    fields = {"decision", "parent", "designation", "event", "evidence"}
    if decision in (HOLD, NOTICE, INSTALL):
        fields |= {"losses", "alternates_exhausted", "eligibility"}
    if decision in (NOTICE, INSTALL):
        fields |= {"case", "appointment", "notification"}
    if decision == INSTALL:
        fields |= {"notice", "uncontested", "rights", "custody"}
    _object(p, fields, "panel decision")
    if body["valid_until"] != height or p["event"] != "credential-loss":
        raise LedgerError("panel route restricted to current same-holder credential loss")
    fc._evidence(p["evidence"])
    if decision == CANCEL:
        fc._authorize(chain, state, authority["policy"], item["signatures"], message(body, "cancel"))
        if (item["approvals"] or item["proof"] or not c.get("standing_plan")
                or c["standing_plan"]["designation"] != p["designation"]):
            raise LedgerError("revocation requires only active holder consent")
        del c["standing_plan"]
        return
    if (authority["suspended"] or c["stewardship"] or authority["generation"] != 1
            or c["revision"] or state["governors"] != chain._genesis["governors"]
            or now >= cfg["legal_expiry"]):
        raise LedgerError("standing plan no longer applicable")
    designation = p["designation"]
    plan = fc._plan(c, designation)
    if plan["mode"] != "recovery" or p["event"] not in plan["events"]:
        raise LedgerError("missing same-holder recovery route")
    validate(chain, state, schedule)
    if decision == ENROLL:
        fc._window(plan, height)
        if fc.restricted(authority) or c.get("standing_plan") or c["coverage_gap"]:
            raise LedgerError("standing plan requires an active covered holder")
        proof = _object(item["proof"], {"reserve_assent", "reviewers"})
        fc._authorize(chain, state, authority["policy"], item["signatures"], message(body, "pause"))
        fc._authorize(chain, state, authority["policy"], proof["reserve_assent"], message(body, "restore"))
        chain._quorum(state, item["approvals"], message(body, "governors"), governance=True)
        _vote(chain, state, schedule["review"]["authorities"], proof["reviewers"], body, "reviewers")
        c["standing_plan"] = {"designation": designation, "generation": authority["generation"],
                              "assent": digest("panel-assent", item)}
        return
    standing = c.get("standing_plan")
    if not standing or standing["designation"] != designation or standing["generation"] != authority["generation"]:
        raise LedgerError("no unrevoked prior panel assent")
    losses = _object(p["losses"])
    if (len(losses) != 2 or not losses.keys() <= state["governors"].keys()
            or any(reason not in PERMANENT for reason in losses.values())
            or p["alternates_exhausted"] is not True or p["eligibility"] != "uncontested"):
        raise LedgerError("require independently proven permanent quorum loss")
    votes = _object(item["approvals"], set(BODIES))
    for name in BODIES:
        _vote(chain, state, schedule[name], votes[name], body, name)
    fc._authorize(chain, state, plan["witness_policy"], item["signatures"], message(body, "event"))
    if decision == HOLD:
        fc._window(plan, height)
        if (not c.get("event_cases") and c["dispute"] is not None) or item["proof"]:
            raise LedgerError("protective pause cannot appoint or decide")
        record = {"designation": designation, "event": p["event"],
                  "case": digest("panel-pause", body), "losses": deepcopy(losses)}
        fc._record(c, record)
        if c.get("event_cases"):
            # The quorum reader must see both vacancies even with other cases open.
            c["vacancies"] = sorted(losses)
        ct.pause(c, authority, p, height, now, cfg, record)
        open_review(cfg, record, now)
        return
    case = fc._pending(c, p["case"])
    if (not case or case.get("losses") != losses or p["case"] != case["case"]
            or designation != case["designation"] or case["generation"] != authority["generation"]):
        raise LedgerError("restoration requires the exact pending protective case")
    outgoing = next(n for n in schedule["order"] if n in losses)
    incoming, policy = next(iter(schedule["reserve"].items()))
    if p["appointment"] != [outgoing, incoming]:
        raise LedgerError("only the first vacant seat and enrolled reserve may be restored")
    fc._evidence(p["notification"])
    if decision == NOTICE:
        if item["proof"] or "notice" in case:
            raise LedgerError("notice cannot appoint or reset review")
        case.update(notice=digest("panel-notice", body), notification=p["notification"],
                    evidence=p["evidence"],
                    earliest=((now + chain._genesis["certified_time"]["max_staleness"]) // ct.DAY + 15) * ct.DAY)
        return
    if ("notice" not in case or p["notice"] != case["notice"] or now < case["earliest"]
            or p["notification"] != case["notification"] or p["evidence"] != case["evidence"]
            or p["uncontested"] is not True):
        raise LedgerError("uncontested notice and full review interval required")
    fc._evidence(p["rights"])
    fc._evidence(p["custody"])
    replacement = dict(outgoing=outgoing, incoming=incoming, policy=policy)
    chain._governance_policy(state, "replace_governor", replacement)
    fc._authorize(chain, state, policy, item["proof"], message(body, "possession"), possession=True)
    old = state["governors"].pop(outgoing)
    state["governors"][incoming] = deepcopy(policy)
    state["retired_governors"] = sorted(state["retired_governors"] + [outgoing])
    retired = {digest("revoked-governor-key", key) for key in old["keys"].values()}
    state["revoked_governor_keys"] = sorted(retired.union(state["revoked_governor_keys"]))
    # Keep the other vacancy in the denominator and fence its votes.
    c["vacancies"] = sorted(set(losses) - {outgoing})
    del c["standing_plan"]
    state["epoch"] += 1
    state["governance_nonce"] += 1
