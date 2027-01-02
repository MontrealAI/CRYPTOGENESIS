"""Proposed common reserve checks. No activation, permits, vote synthesis or ledger writes.

The caller must supply the independently authenticated predecessor, its complete
rosters, terms and the required third parties for the specific case. This file
cannot establish that authority or decide a conflict. A successful check is
only evidence for a prospective protocol review, never sufficient for execution.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from cryptogenesis import codec, ledger as L, reserve_mandates as rm


def require(ok, why):
    if not ok:
        raise L.LedgerError(why)


def threshold(roster):
    return (2 * len(roster)) // 3 + 1


@dataclass(frozen=True)
class Context:
    # Trusted inputs, never filled by the requesting party.
    chain: str
    head: str
    height: int
    epoch: int
    edition: str
    instrument: str
    mode: str
    retired: bool
    active: bool
    until: int
    scope: frozenset
    remaining: int
    founder: dict
    reviewers: dict
    governors: dict
    consents: dict
    retired_families: tuple

    def message(self, role, action):
        return b"SOVEREIGN/review-only/institutional-component/1\0" + codec.canonical([
            self.chain, self.head, self.height, self.epoch, self.edition, self.instrument,
            self.mode, self.retired, self.active, self.until, [list(x) for x in sorted(self.scope)],
            self.remaining, self.founder, self.reviewers, self.governors, self.consents,
            list(self.retired_families), role, action])


def assess(verifier, ctx, body, current, account, proofs):
    """Check the supplemental institutional component of a *specific* reserve act.

    No client can select a mode in its request. Limit this prototype to one
    existing mandate or its Class C successor. Native custody, execution,
    finality and independent standing are additional predicates.
    """
    role = current["role"]
    require(role in rm.ROLES and body["chain_id"] == ctx.chain, "wrong asset authority")
    require(ctx.mode in ("B", "G") and ctx.active and ctx.height <= ctx.until, "authority unavailable")
    require(ctx.mode == "G" and ctx.retired or ctx.mode == "B" and not ctx.retired,
            "conflicting or retired capacity")
    authority = account["founder_authority"]
    require(ctx.chain == verifier.chain_id and ctx.head == verifier.tip and ctx.height == verifier.height + 1
            and account == verifier.state and authority["policy"] == ctx.founder and not authority["suspended"]
            and authority[rm.FIELD].get(current["account"]) == current
            and tuple(account["retired_families"]) == ctx.retired_families
            and body["valid_until"] >= ctx.height, "stale action or binding")
    payload = body["payload"]
    is_change = body["kind"] == "founder_decision" and payload.get("decision") == rm.SET
    if is_change:
        L._object(payload, {"decision", "role", "predecessor", "expected_spent_atoms", "terms"})
        require(body["actor"] == authority["identity"] and payload["role"] == role and payload["predecessor"] == current["id"] and
                payload["expected_spent_atoms"] == current["spent_atoms"], "stale terms")
        # Reuse the installed ledger's checks for purpose, live funding and limits.
        accounts = account["accounts"]
        rm._record(role, current["account"], payload["terms"], account,
                   version=current["version"] + 1, first_height=ctx.height + 1)
        exposure = payload["terms"]["total_atoms"]
        require(exposure <= accounts[current["account"]]["balance"], "unfunded")
        kind = "class-C-mandate"
    else:
        require(body["kind"] == "transfer" and body["actor"] == current["account"], "not a reserve debit")
        L._object(payload, {"to", "amount", "fee", rm.PAYMENT_FIELD})
        require(payload["fee"] == verifier.genesis["native_fees"]["transfer"], "changed fee")
        rm.charge(deepcopy(current), body, ctx.height)
        exposure = payload["amount"] + payload["fee"]
        require(exposure <= account["accounts"][current["account"]]["balance"], "unfunded")
        kind = "mandated-debit"
    expected = verifier.transaction(body["kind"], body["actor"], payload,
                                    valid_for=body["valid_until"] - verifier.height)
    require(codec.canonical(body) == codec.canonical(expected), "not current native intent")
    if ctx.mode == "B":
        require((kind, role, current["terms"]["purpose"]) in ctx.scope and
                exposure <= ctx.remaining, "outside founding scope or budget")
        if is_change:
            require(payload["terms"]["purpose"] == current["terms"]["purpose"], "changed purpose")
    # Roster, required rights and independent capacities derive from the predecessor.
    # One person exercises F and B only under separate role-bound messages.
    required = {"custody": account["accounts"][current["account"]]["policy"]}
    required.update({"consent/" + k: p for k, p in ctx.consents.items()})
    if is_change:
        required["F"] = ctx.founder
    if ctx.mode == "B":
        required["B"] = ctx.founder
    roles = {"F": ctx.founder, **{r: p for r, p in required.items() if r not in ("F", "B")}}
    for prefix, roster, needed in (("G/", ctx.governors, ctx.mode == "G"), ("R/", ctx.reviewers, is_change)):
        members = {prefix + k: v for k, v in roster.items()}
        roles.update(members)
        if needed:
            present = members.keys() & proofs.keys()
            require(len(present) >= threshold(roster), "missing " + prefix[0] + " quorum")
            required.update({name: members[name] for name in present})
    seen = set()
    for policy in roles.values():
        verifier._unique_genesis_keys(policy, seen)
    require(set(proofs) == set(required), "missing or unexpected capacity")
    for name, policy in required.items():
        verifier._authorize(policy, proofs[name], ctx.message(name, body), list(ctx.retired_families),
                            all_keys=True)
    return dict(component=ctx.mode, governor_votes=sum(k.startswith("G/") for k in required),
                exposure_atoms=exposure, approval="REVIEW_ONLY", permissions=[],
                action_sha256=sha256(codec.canonical(body)).hexdigest())
