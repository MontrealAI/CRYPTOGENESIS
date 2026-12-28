"""Opt-in, one-case TEST jurisdiction. No wallet or external authority."""
from copy import deepcopy

from . import atomic_continuity as ac, chartered_procedure as cp, founder_authority as fa
from . import founder_continuity as fc, panel_recovery_test as panel
from .codec import digest
from .ledger import _object
from .opening_restoration import require, plan


def admit(chain, state, item, height):
    body = item["body"]
    q = body["payload"]
    d = q.get("decision") if body["kind"] == fa.KIND else None
    record = state.get("forward_review", {})
    stage = record.get("stage")
    a = state[fa.FIELD]
    c = a[fc.FIELD]
    if stage in ("hearing", "appeal", "resolution", "approved", "conflict") and d != "forward-review":
        # Hold only the contested office and actions using its permits.
        require(d == "r31-petition" or (body["kind"] == "transfer"
                and body["actor"] not in a["institutional_accounts"] and "fee_sponsor" not in q),
                "disputed office")
    if d != "forward-review":
        if stage == "enrolled" and d == fc.ACTIVATE and a["generation"] == 1:
            if q.get("designation") == record["designation"] and q.get("event") == "death":
                # Draft state only. Normal witness, possession, governance and book
                # validation must still pass before this record can be certified.
                record.update(stage="accession", accession=digest("accession", item),
                              vetoes=deepcopy(a["vetoes"]))
            else:
                record.update(stage="spent")
        return False
    cfg = chain._genesis["opening_continuity"]
    r = plan(cfg)
    panels = cfg["panel_recovery"]
    courts = panels["adjudication"]
    review = panels["review"]["authorities"]
    now = state["certified_time"]["timestamp"]
    margin = chain._genesis["certified_time"]["max_staleness"]
    require((body["actor"], body["nonce"], body["policy_version"]) ==
            (a["identity"], a["nonce"], a["generation"]) and body["valid_until"] == height
            and q.get("parent") == chain.tip and now + margin < cfg["legal_expiry"],
            "stale authority or expiry")
    require(not fc.restricted(a) and not c.get("pending") and not c.get("coverage_gap")
            and not c.get("absent_reviewers") and not c.get("repaired")
            and not c.get("standing_plan") and not state.get("r31", {}).get("held")
            and not a["suspended"] and state["governors"] == chain._genesis["governors"]
            and state["validators"] == chain._genesis["validators"], "unavailable mandate")
    panel.validate_opening(chain, state, cfg)
    proof = item["proof"]
    phase = q.get("phase")
    common = {"decision", "parent", "phase", "evidence"}
    fc._evidence(q.get("evidence"))
    def sign(policy, purpose):
        fc._authorize(chain, state, policy, item["signatures"], panel.message(body, purpose), possession=True)
    def vote(roster, role):
        panel._vote(chain, state, roster, proof[role], body, "forward-" + role)
    def quorum():
        chain._quorum(state, item["approvals"], fa.message(body), governance=True)
    def full():
        vote(review, "reviewers")
        vote(state["validators"], "validators")
        cp.consent(chain, state, item, cfg[cp.FIELD])
        quorum()
    full_fields = {"reviewers", "validators", cp.FIELD}
    if phase == "enroll":
        _object(q, common | {"designation", "replacement"})
        _object(proof, full_fields | {"possession"})
        p = c["designations"].get(q["designation"]) if type(q["designation"]) == str else None
        require(stage is None and a["generation"] == 1 and p and p["mode"] == "succession"
                and p["priority"] == 0 and "death" in p["events"], "prior mandate required")
        new = q["replacement"]
        chain._policy(new, state["retired_families"], expected_version=3,
                      admitted=chain._admitted_algorithms(state))
        chain._ensure_distinct_keys(state, new)
        require(new["threshold"] == a["policy"]["threshold"] and
                set(new["keys"]) == set(a["policy"]["keys"]), "equivalent custody")
        sign(a["policy"], "enroll")
        fc._authorize(chain, state, new, proof["possession"], fa.possession_message(body), possession=True)
        full()
        state["forward_review"] = dict(stage="enrolled", mandate=digest("prior-mandate", item),
            designation=q["designation"], rightful=a["identity"], successor=p["identity"],
            policy=deepcopy(new), revision=c["revision"], expiry=p["through_height"])
        a["nonce"] += 1
        return True
    require(stage in ("accession", "notice", "hearing", "appeal", "resolution", "approved")
            and a["generation"] == 2 and a["identity"] == record["successor"]
            and a["former_holders"] == [record["rightful"]] and record["revision"] == c["revision"]
            and height <= record["expiry"] and q.get("mandate") == record["mandate"]
            and q.get("accession") == record["accession"], "prior mandate and uncontested predecessor required")
    common |= {"mandate", "accession"}
    if phase == "request":
        _object(q, common | {"sender"})
        _object(proof, {"identity"})
        require(stage == "accession" and not item["approvals"] and type(q["sender"]) == str
                and q["sender"] in state["accounts"], "petition only")
        sign(state["accounts"][q["sender"]]["policy"], "petition")
        vote(r["identity"], "identity")
        record.update(stage="notice", received=now, petition=digest("request", item))
        return True
    require(now + margin <= record.get("received", -10**9) + 7*86400,
            "short trial window exceeded, refer for review")
    if phase == "notice":
        _object(q, common | {"petition"})
        _object(proof, {"reviewers", "identity", "hearing"})
        require(stage == "notice" and not item["signatures"] and q["petition"] == record["petition"],
                "unassigned review")
        vote(review, "reviewers")
        vote(r["identity"], "identity")
        vote(courts["hearing"], "hearing")
        quorum()
        record.update(stage="hearing", notice=digest("notice", item), earliest=now+margin+cfg["minimum_seconds"])
    elif phase in ("hearing", "appeal"):
        _object(q, common | {"notice", "ruling", "finding", "rightful", "effects"})
        _object(proof, {phase})
        require(stage == phase and not item["approvals"] and not item["signatures"]
                and now-margin >= record["earliest"] and q["notice"] == record["notice"]
                and q["ruling"] == record.get("hearing") and q["rightful"] == record["rightful"]
                and q["finding"] in ("invalid", "contested"), "review sequence")
        fc._evidence(q["effects"])
        vote(courts[phase], phase)
        record[phase] = digest(phase, item)
        if q["finding"] != "invalid" or q["effects"] != record.get("effects", q["effects"]):
            record["stage"] = "conflict"
        else:
            record.update(stage="appeal" if phase == "hearing" else "resolution", effects=q["effects"])
    elif phase == "ratify":
        _object(q, common | {"appeal", "rightful", "effects", "renewal"})
        _object(proof, full_fields | {"forum", "identity"})
        require(stage == "resolution" and q["appeal"] == record["appeal"]
                and q["rightful"] == record["rightful"] and q["effects"] == record["effects"]
                and not a["permits"] and all(a["vetoes"].get(k) == v for k,v in record["vetoes"].items()),
                "final disposition or veto preservation")
        chain._ensure_distinct_keys(state, record["policy"])
        sign(record["policy"], "ratify")
        vote(cfg["forum"], "forum")
        vote(r["identity"], "identity")
        full()
        fc._evidence(q["renewal"])
        record.update(stage="approved", renewal=q["renewal"], approval=digest("ratify", item),
                      execute=height+1, approved_at=now)
    elif phase == "restore":
        _object(q, common | {"approval", ac.BOOK})
        require(stage == "approved" and height == record["execute"] and record["approval"] == q["approval"]
                and not proof and digest("book", q[ac.BOOK]) == record["renewal"]
                and not a["permits"] and all(a["vetoes"].get(k) == v for k,v in record["vetoes"].items()),
                "exact renewed book and execution boundary")
        chain._ensure_distinct_keys(state, record["policy"])
        sign(record["policy"], "restore")
        quorum()
        fa._install_successor(a, record["rightful"], record["policy"])
        a["former_holders"].remove(record["rightful"])
        anchor = digest("renewal", [chain.chain_id, record["mandate"], record["accession"], record["appeal"], height])
        ac._install(chain, state, q[ac.BOOK], anchor, transition=item, height=height)
        panel.validate_opening(chain, state, cfg)
        record.update(stage="restored", correction=digest("forward-correction", item))
    else:
        require(False, "unadmitted phase")
    a["nonce"] += 1
    return True
