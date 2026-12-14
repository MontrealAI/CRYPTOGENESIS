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
        chartered_test.initialize(continuity)
        cfg = genesis[chartered_test.FIELD]
        if cfg.get("enforce_coverage"):
            if cfg["legal_expiry"] <= state["certified_time"]["timestamp"]:
                raise LedgerError("continuity schedule already expired at origin")
            continuity["legal_expiry"] = cfg["legal_expiry"]
    _install(chain, state, genesis[FIELD][BOOK], origin(genesis))


def renew(chain, state, item, height):
    body = item["body"]
    _install(chain, state, body["payload"][BOOK], handoff(body), transition=item, height=height)


def amendment_message(body, role):
    """A ratification vote is distinct from ordinary approval or block finality."""
    return b"SOVEREIGN/continuity-amendment/v1\x00" + canonical([role, body])


def amend(chain, state, authority, item, height):
    """Only prospective continuity procedures can change, under the old procedure."""
    from . import financial_gate, founder_authority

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

    proof = _object(item["proof"], {"policy", "reviewers", "participants"}, "amendment proof")
    policy = _object(proof["policy"], label="review policy")
    if (policy.get("schema") != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(policy) != chain._genesis.get("financial_authority")):
        raise LedgerError("amendment requires the enrolled review policy")
    reviewers = _object(policy.get("authorities"), label="review authorities")
    votes = _object(proof["reviewers"], label="review votes")
    if (len(reviewers) not in (4, 7) or not votes.keys() <= reviewers.keys()
            or len(votes) < 2 * len(reviewers) // 3 + 1):
        raise LedgerError("amendment requires independent review quorum")
    participants = _object(proof["participants"], label="participant votes")
    signers = {"governors": sorted(item["approvals"]), "participants": sorted(participants),
               "reviewers": sorted(votes)}
    if bound and payload["signers"] != signers:
        raise LedgerError("amendment requires the exact ratifying sets")
    vote = founder_authority.message(body)
    fc._authorize(chain, state, authority["policy"], item["signatures"], vote)
    chain._quorum(state, item["approvals"], vote, governance=True)
    chain._quorum(state, participants, amendment_message(body, "participants"))
    used = set()
    reserved = {authority["identity"]} | {p["identity"] for p in current["designations"].values()}
    for name, role in reviewers.items():
        if name in reserved or any(name in state[group] for group in ("validators", "governors", "accounts")):
            raise LedgerError("amendment reviewer requires a distinct identity")
        chain._policy(role, state["retired_families"], admitted=chain.active_algorithms)
        chain._ensure_distinct_keys(state, role)
        chain._unique_genesis_keys(role, used)
        if name in votes:
            fc._authorize(chain, state, role, votes[name], amendment_message(body, "reviewers"))
    if trial:
        from . import chartered_test
        return chartered_test.amend(chain, state, authority, item, height, reviewers, votes, signers)
    current.update(revision=payload["revision"], instrument=payload["instrument"],
                   review_rule=2, separate_resolution=bound)
