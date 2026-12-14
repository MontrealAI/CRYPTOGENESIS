"""Genesis and handoff continuity for the separately enrolled v4 office.

One commitment binds the entire ordered book. The opening holder and governors
sign the core genesis plus the book. At handoff the existing event envelope
(including all proofs) requires the incoming holder, proper event signer and G.
A failed book invalidates the entire transition on the ledger's draft state.
"""
from copy import deepcopy

from .codec import canonical, digest
from .ledger import LedgerError, _object
from . import founder_continuity as fc

FIELD = "founder_authority"
BOOK = "continuity_book"
TAG = "sovereign.atomic-continuity.v1"


def origin(genesis):
    core = deepcopy(genesis)
    del core[FIELD][BOOK]
    return digest(TAG + ".unsigned-origin", core)


def handoff(body):
    core = deepcopy(body)
    del core["payload"][BOOK]
    return digest(TAG + ".handoff", core)


def challenge(parent, plans):
    return digest(TAG + ".plan-set", {"anchor": parent, "plans": plans})


def message(root, purpose, index=None):
    return b"SOVEREIGN/continuous-office/v1\x00" + canonical([root, purpose, index])


def _install(chain, state, book, parent, *, transition=None, height=0):
    authority = state[FIELD]
    opening = transition is None
    fields = {"plans", "acceptances"} | ({"holder", "governors"} if opening else set())
    _object(book, fields, "atomic continuity book")
    plans, proofs = book["plans"], book["acceptances"]
    if type(plans) is not list or type(proofs) is not list or len(plans) != len(proofs):
        raise LedgerError("one acceptance set per plan required")
    root = challenge(parent, plans)
    if opening:
        fc._authorize(chain, state, authority["policy"], book["holder"], message(root, "holder"))
        approvals, vote = book["governors"], message(root, "governors")
    else:
        from .founder_authority import message as control_message
        approvals, vote = transition["approvals"], control_message(transition["body"])
    if authority[fc.FIELD]["designations"]:
        raise LedgerError("renewal must start from the retired book")
    for i, (plan, proof) in enumerate(zip(plans, proofs)):
        _object(plan, label="atomic plan")
        if fc.POST_WINDOW_POLICY not in plan or plan.get("not_before") != height + 1:
            raise LedgerError("renewal requires first actionable height and late witness")
        # Internal descriptor for v3 validation, never accepted as a transaction.
        descriptor = {"book": root, "index": i, "payload": {
            "decision": fc.ENROLL, "parent": chain.tip, "designation": plan, "replaces": None}}
        item = {"body": descriptor, "proof": proof, "approvals": approvals}
        fc._enroll(chain, state, authority, item, height, vote, message(root, "accept", i))
    if not covered(authority, height + 1):
        raise LedgerError("book requires primary and alternate successors, rekey and stewardship")
    canonical(authority)


def covered(authority, height):
    c = authority[fc.FIELD]
    if c.get("coverage_expired"):
        return False

    def available(key, event):
        # Older books enrolled height-only coverage. A timed trial can additionally
        # exclude denied designations before their original expiry. A dispute
        # extension for one event is never standing coverage for the next case.
        if "legal_expiry" not in c:
            return True
        window = c["windows"].get(key + "/" + event)
        return window is None or window["closed"] is None or height <= window["closed"]

    for mode, events in fc.EVENTS.items():
        for event in sorted(events):
            roles = {p["identity"] for key, p in c["designations"].items()
                     if event in p["events"] and available(key, event)
                     and p["not_before"] <= height <= p["through_height"]
                     and fc.POST_WINDOW_POLICY in p
                     and (mode == "stewardship" or p["policy"]["threshold"] >= authority["policy"]["threshold"])}
            if len(roles) < (2 if mode == "succession" else 1):
                return False
    return True


def initialize(chain, state, genesis):
    continuity = state[FIELD][fc.FIELD]
    continuity.update(revision=0, review_rule=1, separate_resolution=False,
                      instrument=continuity[fc.CHARTER])
    if "continuity_test" in genesis:
        from . import chartered_test
        state["certified_time"]["activation_height"] = 1
        chartered_test.initialize(continuity, genesis[chartered_test.FIELD])
        cfg = genesis[chartered_test.FIELD]
        if cfg.get("enforce_coverage"):
            if cfg["legal_expiry"] <= state["certified_time"]["timestamp"]:
                raise LedgerError("continuity schedule already expired at origin")
            continuity["legal_expiry"] = cfg["legal_expiry"]
    _install(chain, state, genesis[FIELD][BOOK], origin(genesis))


def renew(chain, state, item, height):
    body = item["body"]
    _install(chain, state, body["payload"][BOOK], handoff(body), transition=item, height=height)


def renew_recovery(chain, state, item, height, consumed):
    """TEST only. Replace just the consumed route on the same draft as the rekey.

    Event, possession and governor signatures already cover the whole envelope.
    Require distinct enrollment assent from the reauthenticated holder. The
    certified parent binds all untouched plans and their original acceptances.
    """
    from .founder_authority import message as control_message
    body, authority = item["body"], state[FIELD]
    book = _object(body["payload"][BOOK], {"replacement", "acceptance", "holder"}, "recovery renewal")
    plan = _object(book["replacement"], label="replacement recovery plan")
    if (plan.get("mode") != "recovery" or plan.get("events") != consumed["events"]
            or plan.get("priority") != consumed["priority"] or plan.get("not_before") != height + 1):
        raise LedgerError("renew only the consumed recovery scope at the next height")
    root = challenge(handoff(body), [plan])
    fc._authorize(chain, state, authority["policy"], book["holder"], message(root, "recovered-holder"))
    descriptor = {"book": root, "index": 0, "payload": {
        "decision": fc.ENROLL, "parent": chain.tip, "designation": plan, "replaces": None}}
    renewal = {"body": descriptor, "proof": book["acceptance"], "approvals": item["approvals"]}
    fc._enroll(chain, state, authority, renewal, height, control_message(body), message(root, "accept", 0))
    # Even a witness whose old mandate was consumed cannot become the next holder credential.
    old_witnesses = {key for role in ("witness_policy", fc.POST_WINDOW_POLICY)
                     for key in consumed[role]["keys"].values()}
    if old_witnesses.intersection(plan["policy"]["keys"].values()):
        raise LedgerError("recovery witnesses cannot take the next holder credential")
    if not covered(authority, height + 1):
        raise LedgerError("recovery renewal requires complete next-height coverage")


def amendment_message(body, role):
    """A ratification vote is distinct from ordinary approval or block finality."""
    return b"SOVEREIGN/continuity-amendment/v1\x00" + canonical([role, body])


def _review(chain, state, authority, body, proof, purpose):
    from . import financial_gate

    current = authority[fc.FIELD]
    policy = _object(proof["policy"], label="review policy")
    if (policy.get("schema") != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(policy) != chain._genesis.get("financial_authority")):
        raise LedgerError("amendment requires the enrolled review policy")
    reviewers = _object(policy.get("authorities"), label="review authorities")
    votes = _object(proof["reviewers"], label="review votes")
    if (len(reviewers) not in (4, 7) or not votes.keys() <= reviewers.keys()
            or len(votes) < 2 * len(reviewers) // 3 + 1):
        raise LedgerError("amendment requires independent review quorum")
    used = set()
    reserved = {authority["identity"]} | {p["identity"] for p in current["designations"].values()}
    for name, role in reviewers.items():
        if name in reserved or any(name in state[group] for group in ("validators", "governors", "accounts")):
            raise LedgerError("amendment reviewer requires a distinct identity")
        chain._policy(role, state["retired_families"], admitted=chain.active_algorithms)
        if "continuity_test" in chain._genesis:
            from . import chartered_test
            chartered_test.check_reviewer(chain, state, name, role)
        else:
            chain._ensure_distinct_keys(state, role)
        chain._unique_genesis_keys(role, used)
        if name in votes:
            fc._authorize(chain, state, role, votes[name], amendment_message(body, purpose))
    return reviewers, votes


def review_seat(chain, state, authority, item, height):
    """A single next-block permit. Keep governor votes and incoming possession at execution."""
    body = item["body"]
    p = _object(body["payload"], {"decision", "action", "evidence", "through_height",
                                  "parent", "rights", "custody"}, "seat review")
    fc._parent(chain, p)
    if item["approvals"] or p["through_height"] != height + 1 or body["valid_until"] != height:
        raise LedgerError("seat review requires the current parent and next execution height")
    fc._evidence(p["rights"])
    fc._evidence(p["custody"])
    proof = _object(item["proof"], {"policy", "reviewers"}, "seat review proof")
    reviewers, _ = _review(chain, state, authority, body, proof, "seat-review")
    change = _object(p["action"].get("payload"), label="seat change")
    policy = _object(change.get("policy"), label="seat policy")
    keys = _object(policy.get("keys"), label="seat keys")
    if (change.get("incoming") in list(reviewers)
            or any(key in r["keys"].values() for r in reviewers.values() for key in keys.values())):
        raise LedgerError("reviewer cannot occupy the proposed seat")
    return {k: p[k] for k in ("decision", "action", "evidence", "through_height")}


def amend(chain, state, authority, item, height):
    """Only prospective continuity procedures can change, under the old procedure."""
    from . import founder_authority

    current = authority[fc.FIELD]
    body = item["body"]
    bound = current["review_rule"] == 2
    fields = {"decision", "parent", "predecessor", "revision", "change", "instrument",
              "evidence", "state_root"}
    trial = "continuity_test" in chain._genesis
    if trial:
        fields = (fields - {"change", "instrument"}) | {"signers", "phase", "proposal"}
    payload = _object(body["payload"], fields | ({"signers"} if bound else set()), "continuity amendment")
    fc._parent(chain, payload)
    if (authority["suspended"] or "governors" not in state or body["valid_until"] != height
            or payload["predecessor"] != current["instrument"]
            or payload["state_root"] != chain.state_commitment()
            or type(payload["revision"]) is not int or payload["revision"] != current["revision"] + 1):
        raise LedgerError("amendment requires an active holder and exact predecessor")
    if not trial:
        fc._evidence(payload["instrument"])
        fc._evidence(payload["evidence"])
        if payload["instrument"] in (current[fc.CHARTER], current["instrument"]):
            raise LedgerError("amendment requires a distinct prospective instrument")
        if current["separate_resolution"] or payload["change"] != (
                "separate-resolution" if bound else "bind-ratifiers"):
            raise LedgerError("change outside the admitted continuity procedure")

    proof_fields = {"policy", "reviewers", "participants"}
    if trial and "procedure_admission" in chain._genesis["continuity_test"]:
        proof_fields.add("procedure_admission")
    proof = _object(item["proof"], proof_fields, "amendment proof")
    reviewers, votes = _review(chain, state, authority, body, proof, "reviewers")
    participants = _object(proof["participants"], label="participant votes")
    signers = {"governors": sorted(item["approvals"]), "participants": sorted(participants),
               "reviewers": sorted(votes)}
    if bound and payload["signers"] != signers:
        raise LedgerError("amendment requires the exact ratifying sets")
    vote = founder_authority.message(body)
    fc._authorize(chain, state, authority["policy"], item["signatures"], vote)
    chain._quorum(state, item["approvals"], vote, governance=True)
    chain._quorum(state, participants, amendment_message(body, "participants"))
    if trial:
        from . import chartered_test
        return chartered_test.amend(chain, state, authority, item, height, reviewers, votes, signers)
    current.update(revision=payload["revision"], instrument=payload["instrument"],
                   review_rule=2, separate_resolution=bound)
