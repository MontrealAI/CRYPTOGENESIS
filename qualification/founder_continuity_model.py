"""Exhaustive bounded check of the constitutional lifecycle and evidence guards."""

from dataclasses import dataclass, replace
from itertools import product


@dataclass(frozen=True)
class State:
    holder: int = 0
    generation: int = 1
    stewardship: bool = False
    disputed: bool = False
    steward_permit: bool = False


@dataclass(frozen=True)
class Evidence:
    current: bool
    within_window: bool
    quorum: bool
    witness: bool
    recipient: bool
    incumbent: bool
    higher_designations_cleared: bool
    payment_in_scope: bool


def step(state, action, evidence):
    if action == "expiry":
        return replace(state, steward_permit=False)
    if not (evidence.current and evidence.within_window):
        return state
    if action == "steward-permit":
        if state.stewardship and not state.disputed and evidence.recipient and evidence.payment_in_scope:
            return replace(state, steward_permit=True)
        return state
    if not evidence.quorum:
        return state
    if action == "hold" and evidence.witness:
        return replace(state, disputed=True)
    if action == "resolve" and evidence.witness:
        return replace(state, disputed=False)
    if state.disputed:
        return state
    if action == "restore" and state.stewardship and evidence.witness and evidence.incumbent:
        return replace(state, stewardship=False, steward_permit=False)
    if not (evidence.recipient and evidence.higher_designations_cleared):
        return state
    if action == "steward" and not state.stewardship and evidence.witness:
        return replace(state, stewardship=True)
    if state.generation == 3:
        return state
    if action == "rekey" and evidence.witness:
        return replace(state, generation=state.generation + 1, steward_permit=False)
    if ((action == "succeed" and evidence.witness)
            or (action == "retire" and evidence.incumbent and not state.stewardship)):
        return State(holder=state.holder + 1, generation=state.generation + 1)
    return state


def check_model():
    actions = ("absence", "expiry", "hold", "resolve", "restore", "steward", "steward-permit",
               "rekey", "retire", "succeed")
    witnesses = tuple(Evidence(*bits) for bits in product((False, True), repeat=8))
    initial = State()
    pending = [initial]
    seen = {initial}
    explored = 0
    while pending:
        before = pending.pop()
        for action in actions:
            for evidence in witnesses:
                after = step(before, action, evidence)
                explored += 1
                if (after.generation < before.generation or after.holder < before.holder
                        or after.holder + 1 > after.generation
                        or (after.steward_permit and not after.stewardship)):
                    raise ValueError("invalid reachable constitutional state")
                if after.holder != before.holder:
                    if (action not in ("retire", "succeed") or before.disputed or not evidence.current
                            or not evidence.within_window or not evidence.quorum or not evidence.recipient
                            or not evidence.higher_designations_cleared
                            or after.steward_permit or after.stewardship
                            or (action == "retire" and not evidence.incumbent)
                            or (action == "succeed" and not evidence.witness)):
                        raise ValueError("authority moved without the certified succession evidence")
                if action == "absence" and before != after:
                    raise ValueError("unavailability changed constitutional state")
                if (after.steward_permit and not before.steward_permit
                        and (action != "steward-permit" or before.disputed or not evidence.current
                             or not evidence.within_window or not evidence.recipient or not evidence.payment_in_scope)):
                    raise ValueError("a new stewardship permit exceeded its authenticated scope")
                if after not in seen:
                    pending.append(after)
                    seen.add(after)
    without_incumbent = Evidence(True, True, True, True, True, False, True, True)
    successor = step(initial, "succeed", without_incumbent)
    if step(successor, "succeed", without_incumbent) != State(holder=2, generation=3):
        raise ValueError("the two-generation successor trace is unavailable")
    steward = step(initial, "steward", without_incumbent)
    if step(steward, "restore", replace(without_incumbent, incumbent=True)) != initial:
        raise ValueError("the authenticated restoration trace is unavailable")
    return {"reachable_states": len(seen), "candidate_transitions": explored, "generation_bound": 3}


if __name__ == "__main__":
    from json import dumps

    print(dumps(check_model(), sort_keys=True))
