"""Certified, generation-bound continuity under the v3 Founder Authority profile."""

from copy import deepcopy
import re

from .codec import digest
from .ledger import LedgerError, _identifier, _integer, _object
from .pre_genesis_continuity import CHARTER


SCHEMA = "sovereign.founder-authority.v3"
ATOMIC = "sovereign.founder-authority.v4"
FIELD = "continuity"
ENROLL = "enroll_contingency"
REVOKE = "revoke_contingency"
ACTIVATE = "activate_contingency"
HOLD = "hold_contingency"
RESOLVE = "resolve_contingency"
RESTORE = "restore_holder"
AUTHORIZE = "authorize_stewarded_payment"
POST_WINDOW_POLICY = "post_window_witness_policy"
DECISIONS = frozenset({ENROLL, REVOKE, ACTIVATE, HOLD, RESOLVE, RESTORE, AUTHORIZE})
EVENTS = {
    "recovery": frozenset({"credential-loss", "credential-compromise"}),
    "stewardship": frozenset({"temporary-incapacity"}),
    "succession": frozenset({"retirement", "permanent-incapacity", "death"}),
}
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def _commitment(value):
    return type(value) is str and _COMMITMENT.fullmatch(value) is not None


def configure(entry):
    if not _commitment(entry[CHARTER]):
        raise LedgerError("Founder continuity requires the exact constitutional charter commitment")
    return {CHARTER: entry[CHARTER], "designations": {}, "stewardship": None, "dispute": None}


def policies(authority):
    continuity = authority.get(FIELD, {})
    plans = continuity.get("designations", {})
    # A witness still required by a retained disposition cannot be assigned
    # to another role if the underlying designation has since been removed.
    for row in continuity.get("linked_record", {}).values():
        if row["designation"] not in plans:
            witness = row["resolution"]
            yield witness["witness_policy"]
            if POST_WINDOW_POLICY in witness:
                yield witness[POST_WINDOW_POLICY]
    for plan in plans.values():
        yield plan["policy"]
        yield plan["witness_policy"]
        if POST_WINDOW_POLICY in plan:
            yield plan[POST_WINDOW_POLICY]


def restricted(authority):
    continuity = authority.get(FIELD)
    return continuity is not None and (continuity["stewardship"] is not None
                                       or continuity["dispute"] is not None
                                       or "conflicting_dispositions" in continuity)


def _parent(ledger, payload):
    if payload.get("parent") != ledger.tip:
        raise LedgerError("continuity decision requires the exact certified predecessor")


def _evidence(value):
    if not _commitment(value):
        raise LedgerError("continuity decision requires an independent evidence commitment")


def _plan(continuity, designation):
    if not _commitment(designation) or designation not in continuity["designations"]:
        raise LedgerError("no matching certified continuity designation")
    return continuity["designations"][designation]


def _window(plan, height):
    if not plan["not_before"] <= height <= plan["through_height"]:
        raise LedgerError("continuity credentials are outside their certified window")


def _authorize(ledger, state, policy, signatures, message, *, possession=False):
    ledger._authorize(policy, signatures, message, state["retired_families"],
                      exclude_retired=True, all_keys=possession)


def _enroll(ledger, state, authority, item, height, message, possession_message):
    body = item["body"]
    payload = _object(body["payload"], {"decision", "parent", "designation", "replaces"},
                      "continuity enrollment")
    _parent(ledger, payload)
    proposal = _object(payload["designation"], label="continuity designation")
    fields = {"mode", "identity", "events", "priority", "policy",
              "witness_policy", "not_before", "through_height", "evidence", "payment_intents"}
    _object(proposal, fields | ({POST_WINDOW_POLICY} & proposal.keys()), "continuity designation")
    mode, events = proposal["mode"], proposal["events"]
    if (type(mode) is not str or mode not in EVENTS or type(events) is not list or not events
            or any(type(event) is not str or event not in EVENTS[mode] for event in events)
            or len(events) != len(set(events))):
        raise LedgerError("continuity designation requires distinct events for one authority scope")
    _integer(proposal["priority"], label="continuity precedence")
    first = _integer(proposal["not_before"], height + 1, label="continuity activation height")
    _integer(proposal["through_height"], first, label="continuity credential expiry")
    _evidence(proposal["evidence"])
    intents = proposal["payment_intents"]
    if (type(intents) is not list or any(not _commitment(intent) for intent in intents)
            or len(intents) != len(set(intents)) or (mode != "stewardship" and intents)):
        raise LedgerError("only stewardship may enroll exact payment intents")
    identity = _identifier(proposal["identity"], "continuity recipient")
    roles = ("accounts", "validators", "governors", "retired_validators", "retired_governors")
    if ((mode == "recovery") != (identity == authority["identity"])
            or identity == "governance" or identity in authority["former_holders"]
            or any(identity in state.get(role, ()) for role in roles)):
        raise LedgerError("continuity recipient is ineligible for this authority scope")
    continuity = authority[FIELD]
    plans = continuity["designations"]
    if "revision" in continuity:
        if POST_WINDOW_POLICY not in proposal:
            raise LedgerError("continuity requires a separate post-window witness")
        if any(p["identity"] == identity and p["mode"] != mode for p in plans.values()):
            raise LedgerError("stewardship and permanent succession require different recipients")
    replaces = payload["replaces"]
    if replaces is not None:
        _plan(continuity, replaces)
        del plans[replaces]
    if any(plan["priority"] == proposal["priority"] and set(events).intersection(plan["events"])
           for plan in plans.values()):
        raise LedgerError("overlapping contingency events require explicit precedence")
    candidate = proposal["policy"]
    roles = {"recipient": candidate, "witness": proposal["witness_policy"]}
    if POST_WINDOW_POLICY in proposal:
        roles["post_window_witness"] = proposal[POST_WINDOW_POLICY]
    acceptance = _object(item["proof"], set(roles), "continuity acceptance")
    enrolled_keys = set()
    for role, policy in roles.items():
        ledger._policy(policy, state["retired_families"], expected_version=1,
                       admitted=ledger._admitted_algorithms(state))
        ledger._ensure_distinct_keys(state, policy)
        keys = set(policy["keys"].values())
        if enrolled_keys & keys:
            raise LedgerError("continuity recipient and witnesses require distinct credentials")
        enrolled_keys.update(keys)
        _authorize(ledger, state, policy, acceptance[role], possession_message, possession=True)
    if mode != "stewardship" and candidate["threshold"] < authority["policy"]["threshold"]:
        raise LedgerError("constitutional threshold cannot be reduced")
    ledger._quorum(state, item["approvals"], message, governance=True)
    plans[digest("founder-continuity-designation-v1", body)] = deepcopy(proposal)


def _activate(ledger, state, authority, continuity, item, plan, height, message, proof, install):
    atomic = plan["mode"] == "succession" and ledger._genesis["founder_authority"]["schema"] == ATOMIC
    refresh = (plan["mode"] == "recovery" and "profile" in continuity
               and "continuity_book" in item["body"]["payload"])
    fields = {"decision", "parent", "designation", "event", "evidence", "displaced", "fallback_evidence"}
    if atomic or refresh:
        fields.add("continuity_book")
    payload = _object(item["body"]["payload"], fields, "continuity activation")
    if continuity["dispute"] is not None:
        raise LedgerError("contested continuity requires a separate certified resolution")
    if "conflicting_dispositions" in continuity:
        raise LedgerError("conflicting dispositions require independent reconciliation")
    if continuity.get("last_reconciliation", {}).get("height") == height:
        raise LedgerError("reconciliation cannot activate a plan")
    event = payload["event"]
    if type(event) is not str or event not in plan["events"]:
        raise LedgerError("contingency does not cover the asserted event")
    stewardship = continuity["stewardship"]
    if refresh and stewardship is not None:
        raise LedgerError("recovery renewal requires an active holder outside stewardship")
    if stewardship is not None and (plan["mode"] == "stewardship" or event == "retirement"):
        raise LedgerError("continuity activation requires a restored active holder")
    prior = sorted(key for key, alternative in continuity["designations"].items()
                   if event in alternative["events"] and alternative["priority"] < plan["priority"])
    fallback = payload["fallback_evidence"]
    if payload["displaced"] != prior or (prior and not _commitment(fallback)) or (not prior and fallback is not None):
        raise LedgerError("alternate continuity requires authenticated evidence for every higher designation")
    if schedule(ledger._genesis) is not None:
        from . import chartered_test
        chartered_test.activation_window(continuity, authority, payload, plan, height,
                                         state["certified_time"]["timestamp"], schedule(ledger._genesis))
    else:
        _window(plan, height)
    signer = authority["policy"] if event == "retirement" else plan["witness_policy"]
    _authorize(ledger, state, signer, item["signatures"], message)
    _authorize(ledger, state, plan["policy"], item["proof"], proof, possession=True)
    ledger._quorum(state, item["approvals"], message, governance=True)
    if plan["mode"] == "stewardship":
        continuity["stewardship"] = {"designation": payload["designation"],
                                    "remaining": list(plan["payment_intents"])}
        return
    if plan["policy"]["threshold"] < authority["policy"]["threshold"]:
        raise LedgerError("constitutional threshold cannot be reduced")
    same_holder = plan["mode"] == "recovery"
    next_policy = {**plan["policy"], "version": authority["policy"]["version"] + 1}
    install(authority, plan["identity"], next_policy)
    if atomic:
        from .atomic_continuity import renew
        renew(ledger, state, item, height)
    if same_holder:
        del continuity["designations"][payload["designation"]]
        # A successfully consumed recovery route is no longer an outstanding
        # claim. A credential rotation cannot retire a different disposition.
        record = continuity.get("linked_record", {}).get(event)
        if record and payload["designation"] in record["upheld"]:
            del continuity["linked_record"][event]
            if not continuity["linked_record"]:
                del continuity["linked_record"]
        if refresh:
            from .atomic_continuity import renew_recovery
            renew_recovery(ledger, state, item, height, plan)


def schedule(genesis):
    from . import chartered_test
    return chartered_test.schedule(genesis)


def _pending(continuity, case):
    active = continuity["dispute"]
    if not active or not continuity.get("event_cases"):
        return active
    return next((row for row in active.values() if row["case"] == case), None)


def _record(continuity, record):
    # Only a separately pinned hearing TEST schedule can select the map.
    # The null sentinel keeps all existing restrictions active until the last case closes.
    active = continuity["dispute"]
    if not continuity.get("event_cases"):
        if active is not None:
            raise LedgerError("only one unresolved continuity dispute may be active")
        continuity["dispute"] = record
        return
    event = record.get("event")
    if not event or event in (active or {}):
        raise LedgerError("require a distinct exact event without clock reset")
    if event in continuity.get("linked_record", {}):
        raise LedgerError("event already has a retained disposition")
    continuity["dispute"] = {**(active or {}), event: record}


def _close(continuity, dispute, *, opening_row=None):
    if not continuity.get("event_cases"):
        continuity["dispute"] = None
        return
    del continuity["dispute"][dispute["event"]]
    if opening_row is not None:
        # D3.3 / D6.6: separate certification cannot erase an earlier
        # incompatible disposition. Keep the original certifying witness,
        # exact case and final evidence. Never recompute another case's clock.
        if opening_row["upheld"]:
            records = continuity.setdefault("linked_record", {})
            event = dispute["event"]
            if event in records:
                raise LedgerError("event already has a retained disposition")
            records[event] = {k: deepcopy(opening_row[k]) for k in
                              ("case", "designation", "evidence", "upheld")}
            # Freeze only the adjudication capacity. The underlying nominee,
            # activation policy and spending powers are never reinstated.
            plan = _plan(continuity, opening_row["designation"])
            records[event]["generation"] = dispute["generation"]
            records[event]["resolution"] = {
                k: deepcopy(plan[k]) for k in ("not_before", "through_height", "witness_policy",
                                               POST_WINDOW_POLICY) if k in plan
            }
            # An earlier determination only covers its exact set. Preserve it
            # in history, but require a fresh forum vote on the expanded set.
            continuity.pop("forum_effect", None)
            if len(records) > 1:
                continuity["conflicting_dispositions"] = {k: row["case"] for k, row in records.items()}
        if not continuity["dispute"]:
            continuity["dispute"] = None
        return
    # Preserve both clocks even if the judgments conflict. No order of filing,
    # elapsed deadline or operator choice decides which event prevails.
    if dispute["review"]["final"]["upheld"]:
        continuity.setdefault("upheld_group", {})[dispute["event"]] = dispute["case"]
    if not continuity["dispute"]:
        continuity["dispute"] = None
        group = continuity.pop("upheld_group", {})
        if len(group) > 1:
            continuity.setdefault("conflicting_dispositions", {}).update(group)


def _ruling(continuity, payload, plan, post_window):
    dispute = _pending(continuity, payload["case"])
    if dispute is None or payload["case"] != dispute["case"]:
        raise LedgerError("resolution must identify the exact held contingency case")
    if "review" in dispute:
        final = dispute["review"]["final"]
        if (not final or payload["evidence"] != final["receipt"]
                or payload["upheld"] != final["upheld"]):
            raise LedgerError("resolution requires the exact appellate disposition")
    held_plan = _plan(continuity, dispute["designation"])
    if continuity.get("separate_resolution") and held_plan == plan and not post_window:
        raise LedgerError("resolution requires a separate enrolled witness")
    events = [dispute["event"]] if "event" in dispute else held_plan["events"]
    if (post_window and len(events) != 1) or not set(plan["events"]).intersection(events):
        raise LedgerError("resolution requires a certified witness for the held contingency")
    return dispute


def _joint(ledger, state, authority, continuity, item, height, message):
    """One enrolled TEST consent envelope. Independent decisions retain distinct clocks."""
    from . import chartered_test

    body = item["body"]
    p = _object(body["payload"], {"decision", "parent", "rulings"}, "joint decisions")
    active = continuity["dispute"]
    if not active or len(active) < 2 or item["proof"] or body["valid_until"] != height:
        raise LedgerError("joint decision requires live linked cases at the exact height")
    rows = _object(p["rulings"], set(active), "all linked outcomes")
    votes = _object(item["signatures"], set(active), "all resolution witnesses")
    schedule = chartered_test.schedule(ledger._genesis)
    now = state["certified_time"]["timestamp"]
    checked = []
    for event, case in sorted(active.items()):
        row = _object(rows[event], {"designation", "case", "evidence", "upheld"}, "case disposition")
        if case["case"] != row["case"] or case["generation"] != authority["generation"]:
            raise LedgerError("wrong linked case or authority generation")
        _evidence(row["evidence"])
        plan = _plan(continuity, row["designation"])
        late = height > plan["through_height"] and POST_WINDOW_POLICY in plan
        if not late:
            _window(plan, height)
        dispute = _ruling(continuity, row, plan, late)
        witness = plan[POST_WINDOW_POLICY] if late else plan["witness_policy"]
        _authorize(ledger, state, witness, votes[event], message)
        checked.append((dispute, row["upheld"]))
    ledger._quorum(state, item["approvals"], message, governance=True)
    for dispute, upheld in checked:
        chartered_test.resolve(continuity, dispute, upheld, height, now, schedule)
        _close(continuity, dispute, opening_row=rows[dispute["event"]]
               if chartered_test.OPENING in ledger._genesis else None)


def _reconcile(ledger, state, authority, c, item, height, message):
    """TEST only. Certify the effect of a binding external determination.

    Support only one surviving event from the complete set of certified dispositions.
    A forum whose competence is unknown must not be enrolled. Nothing here
    establishes real independence, jurisdiction or a right to take office.
    """
    from . import chartered_test, panel_recovery_test as panel

    body = item["body"]
    p = _object(body["payload"], {"decision", "parent", "reconciliation"}, "reconciliation")
    r = _object(p["reconciliation"], {"cases", "generation", "effect", "evidence"}, "binding effect")
    conflicts = c.get("conflicting_dispositions")
    record = c.get("linked_record")
    cfg = chartered_test.schedule(ledger._genesis)
    if (not conflicts or len(conflicts) < 2 or not record or c["dispute"]
            or r["cases"] != conflicts or set(record) != set(conflicts)
            or type(r["effect"]) is not str or r["effect"] not in conflicts
            or _integer(r["generation"]) != authority["generation"] or body["valid_until"] != height):
        raise LedgerError("exact live conflict required")
    _evidence(r["evidence"])
    panel.validate_opening(ledger, state, cfg)
    if item["proof"]:
        if "forum_effect" in c or item["signatures"] or item["approvals"]:
            raise LedgerError("separate binding determination required")
        panel._vote(ledger, state, cfg["forum"], item["proof"], body, "forum")
    elif c.get("forum_effect") != r:
        raise LedgerError("matching prior forum effect required")
    else:
        votes = _object(item["signatures"], set(conflicts), "all resolution witnesses")
    now = state["certified_time"]["timestamp"]
    affected = []
    for event, case in sorted(conflicts.items()):
        row = record[event]
        if row["case"] != case or not row["upheld"]:
            raise LedgerError("original disposition required")
        plan = row["resolution"]
        witness = plan["witness_policy"]
        if height > plan["through_height"] and POST_WINDOW_POLICY in plan:
            witness = plan[POST_WINDOW_POLICY]
        else:
            _window(plan, height)
        if not item["proof"]:
            _authorize(ledger, state, witness, votes[event], message)
        # The forum must act for the current generation (checked above).
        # Each original ruling belongs to its own credential generation.
        # A new holder retires these records in after_install.
        surviving_plan = False
        for key in row["upheld"]:
            if key not in c["designations"]:
                continue  # Revoked plans have no actionable window.
            window = c["windows"][key + "/" + event]
            if (window["case"] != case or window["generation"] != row["generation"]
                    or height <= window["ruling"]):
                raise LedgerError("no live adjudicated window")
            # The binding determination selects an event, not a designation.
            # Validate every record but count only its own live opportunities.
            if now < window["legal_expiry"] and window["closed"] in (None, height):
                surviving_plan = True
            # An expired losing opportunity is still part of the record.
            # Neither update its terminal height nor revive it by reconciliation.
            if event != r["effect"] and window["closed"] is None:
                affected.append(window)
        if now >= cfg["legal_expiry"] or (event == r["effect"] and not surviving_plan):
            raise LedgerError("no live adjudicated window")
    if item["proof"]:
        c["forum_effect"] = deepcopy(r)
        return
    ledger._quorum(state, item["approvals"], message, governance=True)
    del c["forum_effect"]
    for window in affected:
        window["closed"] = height
    c["last_reconciliation"] = dict(height=height, decision=deepcopy(r), records=c.pop("linked_record"))
    survivor = c["last_reconciliation"]["records"][r["effect"]]
    c["linked_record"] = {r["effect"]: deepcopy(survivor)}
    del c["conflicting_dispositions"]


def _adjudicate(ledger, state, authority, continuity, item, plan, height, message, proof):
    payload = item["body"]["payload"]
    decision = payload["decision"]
    fields = {"decision", "parent", "designation", "evidence", "case"}
    if decision == HOLD and "event" in payload:
        fields.add("event")
    from . import chartered_test
    schedule = chartered_test.schedule(ledger._genesis)
    if schedule and decision == RESOLVE:
        fields.add("upheld")
    _object(payload, fields, "continuity adjudication")
    post_window = decision != HOLD and height > plan["through_height"] and POST_WINDOW_POLICY in plan
    if not post_window:
        _window(plan, height)
    if decision == HOLD:
        if (payload["case"] is not None
                or (not continuity.get("event_cases") and continuity["dispute"] is not None)):
            raise LedgerError("only one unresolved continuity dispute may be active")
        if "event" in payload:
            event = payload["event"]
            if type(event) is not str or event not in plan["events"]:
                raise LedgerError("hold must identify an event covered by the designation")
        elif POST_WINDOW_POLICY in plan and len(plan["events"]) > 1:
            raise LedgerError("hold with post-window resolution requires an exact event")
    elif decision == RESOLVE:
        if (chartered_test.OPENING in ledger._genesis and "candidate_text" not in continuity
                and len(continuity["dispute"] or {}) > 1):
            raise LedgerError("linked decisions require a coordinated disposition")
        dispute = _ruling(continuity, payload, plan, post_window)
    else:
        stewardship = continuity["stewardship"]
        if (continuity["dispute"] is not None or stewardship is None
                or payload["case"] != stewardship["designation"] or plan["mode"] != "stewardship"):
            raise LedgerError("restoration must resolve the active stewardship with an undisputed holder")
        _authorize(ledger, state, authority["policy"], item["proof"], proof)
    if decision != RESTORE and item["proof"]:
        raise LedgerError("a continuity hold or resolution cannot delegate constitutional authority")
    witness = plan[POST_WINDOW_POLICY] if post_window else plan["witness_policy"]
    _authorize(ledger, state, witness, item["signatures"], message)
    ledger._quorum(state, item["approvals"], message, governance=True)
    if decision == HOLD:
        record = {"designation": payload["designation"],
                  "case": digest("founder-continuity-dispute-v1", item["body"])}
        if "event" in payload:
            record["event"] = payload["event"]
        _record(continuity, record)
        if schedule:
            from . import chartered_test
            now = state["certified_time"]["timestamp"]
            if chartered_test.OPENING in ledger._genesis and record.get("event") in EVENTS["stewardship"]:
                # D6.1 / D6.5: record the same case metadata for joint review,
                # but never pause or extend stewardship or its spending power.
                event = record["event"]
                if continuity["pauses"].get(event) == authority["generation"] or now >= schedule["legal_expiry"]:
                    raise LedgerError("pause already used or legal deadline reached")
                continuity["pauses"][event] = authority["generation"]
                record.update(start=height, parent=payload["parent"],
                              generation=authority["generation"], eligible={})
            chartered_test.pause(continuity, authority, payload, height, now, schedule, record)
            if "panel_recovery" in schedule:
                from . import panel_recovery_test
                panel_recovery_test.open_review(schedule, record, now)
    elif decision == RESOLVE:
        if schedule:
            from . import chartered_test
            chartered_test.resolve(continuity, dispute, payload["upheld"], height,
                                    state["certified_time"]["timestamp"], schedule)
        _close(continuity, dispute, opening_row=payload if chartered_test.OPENING in ledger._genesis else None)
    else:
        del continuity["designations"][continuity["stewardship"]["designation"]]
        continuity["stewardship"] = None
        for intent in [key for key, permit in authority["permits"].items() if "stewardship" in permit]:
            del authority["permits"][intent]


def apply(ledger, state, authority, item, height, message, proof, install, authorize_payment):
    body = item["body"]
    payload = body["payload"]
    decision = payload["decision"]
    continuity = authority[FIELD]
    if decision in (ENROLL, REVOKE):
        if restricted(authority):
            raise LedgerError("only an active constitutional holder may change designations")
        _authorize(ledger, state, authority["policy"], item["signatures"], message)
        if decision == ENROLL:
            _enroll(ledger, state, authority, item, height, message, proof)
        else:
            _object(payload, {"decision", "parent", "designation"}, "continuity revocation")
            _parent(ledger, payload)
            _plan(continuity, payload["designation"])
            if item["proof"] or item["approvals"]:
                raise LedgerError("designation revocation requires the active holder only")
            del continuity["designations"][payload["designation"]]
        return
    _parent(ledger, payload)
    if decision == RESOLVE and "candidate_text" in continuity and "reconciliation" in payload:
        return _reconcile(ledger, state, authority, continuity, item, height, message)
    if decision == RESOLVE and continuity.get("joint_rulings") and "rulings" in payload:
        return _joint(ledger, state, authority, continuity, item, height, message)
    plan = _plan(continuity, payload.get("designation"))
    _evidence(payload.get("evidence"))
    if decision == ACTIVATE:
        _activate(ledger, state, authority, continuity, item, plan, height, message, proof, install)
    elif decision == AUTHORIZE:
        _object(payload, {"decision", "parent", "designation", "action", "evidence", "through_height"},
                "stewardship payment authorization")
        stewardship = continuity["stewardship"]
        if (continuity["dispute"] is not None or stewardship is None
                or payload["designation"] != stewardship["designation"]):
            raise LedgerError("stewardship payment requires an active undisputed mandate")
        if item["proof"] or item["approvals"]:
            raise LedgerError("stewardship authorizes only the permit; payment has separate custody and quorum")
        _window(plan, height)
        _integer(payload["through_height"], height + 1, plan["through_height"], "stewardship payment expiry")
        _authorize(ledger, state, plan["policy"], item["signatures"], message)
        intent = digest("founder-exact-native-intent-v1", payload["action"])
        if intent not in stewardship["remaining"]:
            raise LedgerError("stewardship payment is outside the remaining exact mandate")
        existing = authority["permits"].get(intent)
        if existing is not None and existing["through_height"] >= height:
            raise LedgerError("stewardship must preserve the existing certified authorization")
        authorize_payment(payload)
        authority["permits"][intent]["stewardship"] = payload["designation"]
        stewardship["remaining"].remove(intent)
    else:
        _adjudicate(ledger, state, authority, continuity, item, plan, height, message, proof)


def after_install(authority, *, same_holder):
    continuity = authority.get(FIELD)
    if continuity is not None and not same_holder:
        continuity.update(designations={}, stewardship=None, dispute=None)
        continuity.pop("linked_record", None)
