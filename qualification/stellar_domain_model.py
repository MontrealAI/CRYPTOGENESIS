"""Independent finite-state cross-domain custody specification. No keys, network or ledger writes."""
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from typing import NamedTuple


PLAN = Path(__file__).with_name("stellar_genesis_bounds.json")
PROFILE = Path(__file__).with_name("stellar_domain_model_profile.json")
PLAN_HASH = "27d5baabaafc7f11cdf1d8e71d5d5178115bd1b967410838f06614678b32c39e"
PROFILE_HASH = "bc3832906a0eee7649a47e2acec672945cf1b4d0c622c917c46cfaa6d24c73a4"
OPERATIONS = ("fund", "grant", "deliver_grant", "use", "return", "deliver_use", "deliver_return", "pay", "refund",
              "timeout", "invalid_authority", "wrong_binding")
CONTROL = ("origin_stop", "origin_restore", "origin_stale", "recipient_stop", "recipient_restore", "recipient_stale",
           "disconnect", "connect")
ORIGIN, RECIPIENT, LINK = 1, 2, 4


def require(condition, description):
    if not condition:
        raise ValueError(description)


class State(NamedTuple):
    live: int
    funded: int
    grants: int
    received: int
    uses: int
    returns: int
    source_uses: int
    source_returns: int
    paid: int
    refunded: int
    origin: int
    beneficiary: int
    collector: int
    vaults: tuple


class Model:
    def __init__(self, principals, fee, opening):
        self.amounts, self.fee, self.opening = tuple(principals), fee, opening
        self.mask = (1 << len(principals)) - 1
        self.initial = State(7, 0, 0, 0, 0, 0, 0, 0, 0, 0, opening, 0, 0, (0,) * len(principals))
        self.actions = tuple((label, i) for i in range(len(principals)) for label in OPERATIONS)
        self.actions += tuple((label, None) for label in CONTROL)

    def step(self, state, action, i=None):
        if i is None:
            compartment = LINK if action in ("disconnect", "connect") else (ORIGIN if action.startswith("origin_") else RECIPIENT)
            if action.endswith("_stale"):
                return state, "stale_refused"
            down = action.endswith("_stop") or action == "disconnect"
            live = state.live & ~compartment if down else state.live | compartment
            return state._replace(live=live), "control" if live != state.live else "duplicate"
        bit, amount, fee = 1 << i, self.amounts[i], self.fee
        if action in ("timeout", "invalid_authority", "wrong_binding"):
            return state, action + "_refused"
        receiver = RECIPIENT if action in ("deliver_grant", "use", "return") else ORIGIN
        if not state.live & receiver:
            return state, "endpoint_offline"
        if action.startswith("deliver_") and not state.live & LINK:
            return state, "partitioned"
        if action == "fund":
            if state.funded & bit:
                return state, "duplicate"
            if state.origin < amount + 2 * fee:
                return state, "insufficient"
            vaults = list(state.vaults)
            vaults[i] += amount + fee
            return state._replace(funded=state.funded | bit, origin=state.origin - amount - 2 * fee,
                                  collector=state.collector + fee, vaults=tuple(vaults)), "funded"
        if action in ("pay", "refund"):
            use = action == "pay"
            permission = state.source_uses if use else state.source_returns
            if not permission & bit:
                return state, "no_matching_authorization"
            if (state.paid | state.refunded) & bit:
                return state, "duplicate"
            vaults = list(state.vaults)
            vaults[i] -= amount + fee
            return state._replace(paid=state.paid | bit if use else state.paid,
                                  refunded=state.refunded if use else state.refunded | bit,
                                  beneficiary=state.beneficiary + (amount if use else 0),
                                  origin=state.origin + (0 if use else amount),
                                  collector=state.collector + fee, vaults=tuple(vaults)), action
        field, prerequisite = {
            "grant": ("grants", "funded"), "deliver_grant": ("received", "grants"),
            "use": ("uses", "received"), "return": ("returns", "received"),
            "deliver_use": ("source_uses", "uses"), "deliver_return": ("source_returns", "returns"),
        }[action]
        if not getattr(state, prerequisite) & bit:
            return state, "prerequisite_absent"
        if (action == "use" and state.returns & bit) or (action == "return" and state.uses & bit):
            return state, "opposite_decision_refused"
        existing = getattr(state, field)
        if existing & bit:
            return state, "duplicate"
        return state._replace(**{field: existing | bit}), action

    def invariant(self, state):
        masks = state[1:10]
        require(all(0 <= m <= self.mask for m in masks) and 0 <= state.live <= 7, "identity or authority escaped enrollment")
        for issued, observed in ((state.funded, state.grants), (state.grants, state.received),
                                 (state.received, state.uses | state.returns), (state.uses, state.source_uses),
                                 (state.returns, state.source_returns), (state.source_uses, state.paid),
                                 (state.source_returns, state.refunded)):
            require(not observed & ~issued, "accepted evidence lacks its authorized predecessor")
        require(not state.uses & state.returns and not state.paid & state.refunded, "incompatible exclusive rights")
        native = [state.origin, state.beneficiary, state.collector, *state.vaults]
        require(min(native) >= 0 and sum(native) == self.opening, "physical monetary conservation")
        source, paid, fees, pending, worker_claim, return_claim, fee_reserve = self.opening, 0, 0, 0, 0, 0, 0
        for i, amount in enumerate(self.amounts):
            bit = 1 << i
            funded, settled, returned = (bool(bit & m) for m in (state.funded, state.paid, state.refunded))
            source -= (amount + 2 * self.fee) * funded
            source += amount * returned
            paid += amount * settled
            fees += self.fee * (funded + settled + returned)
            outstanding = funded and not (settled or returned)
            require(state.vaults[i] == ((amount + self.fee) if outstanding else 0), "physical per-operation backing")
            if outstanding:
                fee_reserve += self.fee
                if state.uses & bit:
                    worker_claim += amount
                elif state.returns & bit:
                    return_claim += amount
                else:
                    pending += amount
        require((state.origin, state.beneficiary, state.collector) == (source, paid, fees),
                "independent per-identity principal or fee reconstruction differs")
        require(source + paid + fees + pending + worker_claim + return_claim + fee_reserve == self.opening,
                "exclusive logical custody double-counted backing or lost an outstanding claim")

    def completion(self, state, i, choice):
        bit = 1 << i
        require(state.funded & bit and not ((state.returns if choice == "use" else state.uses) & bit),
                "completion witness selected an incompatible final decision")
        for op in ("origin_restore", "recipient_restore", "connect"):
            state, _ = self.step(state, op)
        for op in ("grant", "deliver_grant", choice, "deliver_" + choice, "pay" if choice == "use" else "refund"):
            state, _ = self.step(state, op, i)
        require((state.paid if choice == "use" else state.refunded) & bit, "no finite authorized completion")
        self.invariant(state)


def explore():
    require(sha256(PLAN.read_bytes()).hexdigest() == PLAN_HASH and sha256(PROFILE.read_bytes()).hexdigest() == PROFILE_HASH,
            "frozen prospective inputs differ")
    p = json.loads(PROFILE.read_bytes())
    model = Model(p["principals"], p["native_fee"], p["origin_principal"] + p["origin_fee_budget"])
    ids, queue = {model.initial: 0}, deque([(model.initial, 0)])
    counts, economic, max_depth, progress = Counter(), set(), 0, 0
    edges = sha256()
    while queue:
        state, depth = queue.popleft()
        model.invariant(state)
        max_depth = max(depth, max_depth)
        if state[1:] not in economic:
            economic.add(state[1:])
            for i in range(len(model.amounts)):
                bit = 1 << i
                if not state.funded & bit:
                    continue
                for choice, opposite in (("use", state.returns), ("return", state.uses)):
                    if not opposite & bit:
                        model.completion(state, i, choice)
                        progress += 1
        for n, (action, i) in enumerate(model.actions):
            changed, reason = model.step(state, action, i)
            if changed not in ids:
                require(len(ids) < p["max_states"], "prospective state resource bound exceeded")
                ids[changed] = len(ids)
                queue.append((changed, depth + 1))
            counts[reason] += 1
            if state == changed:
                counts["self_loops"] += 1
            else:
                require(all((before & after) == before for before, after in zip(state[1:10], changed[1:10])),
                        "a durable authorization or economic effect was erased")
            edges.update(pack(">IHI", ids[state], n, ids[changed]))
    require(all(counts[k] > 0 for k in ("funded", "insufficient", "pay", "refund", "partitioned", "duplicate",
                                        "opposite_decision_refused", "endpoint_offline", "timeout_refused", "stale_refused")),
            "prospective transcript coverage was incomplete")
    partial = sum(bool((s.paid | s.refunded) and s.funded & ~(s.paid | s.refunded)) for s in ids)
    require(partial and max_depth > 0, "partial resolution was unreachable")
    return {"reachable_states": len(ids), "economic_states": len(economic), "actions_per_state": len(model.actions),
            "enumerated_transitions": len(ids) * len(model.actions), "max_shortest_path_length": max_depth,
            "partial_resolution_states": partial, "conditional_completion_witnesses": progress,
            "transition_counts": dict(sorted(counts.items())), "ordered_edge_sha256": edges.hexdigest()}


def abstract_controls():
    # One symbolic entitlement and two possibly distinct signed rights. This is a model mutant, with no wire operations.
    controls = {}
    for rule in ("timeout", "unfenced_restoration"):
        start = (False, False, False)  # durable choice present, recipient right, source return right
        agenda = deque([(start, ())])
        seen = {start}
        while agenda:
            (durable, recipient, source), trace = agenda.popleft()
            if recipient and source:
                controls[rule] = {"shortest_abstract_witness": list(trace), "recognized_claims": 2, "funded_lots": 1}
                break
            steps = []
            if not durable:
                steps.append(("authorize_recipient", (True, True, source)))
                steps.append(("authorize_return", (True, recipient, True)))
            if rule == "timeout" and not source:
                steps.append(("unguarded_timeout_credit", (durable, recipient, True)))
            if rule == "unfenced_restoration" and durable:
                steps.append(("forget_durable_decision", (False, recipient, source)))
            for action, nxt in steps:
                if nxt not in seen:
                    seen.add(nxt)
                    agenda.append((nxt, trace + (action,)))
        require(rule in controls, "weakened abstract safety control did not produce a witness")
    return controls
