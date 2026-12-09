"""Exhaustive bounded check of the constitutional lifecycle and evidence guards."""

from dataclasses import dataclass, fields, replace
from itertools import product


FIRST_HEIGHT = 1
LAST_HEIGHT = 2
EXPIRED_HEIGHT = LAST_HEIGHT + 1


@dataclass(frozen=True)
class State:
    holder: int = 0
    generation: int = 1
    stewardship: bool = False
    disputed: bool = False
    steward_permit: bool = False
    height: int = 0
    post_window_adopted: bool = False

    @property
    def within_window(self):
        return FIRST_HEIGHT <= self.height <= LAST_HEIGHT


@dataclass(frozen=True)
class Evidence:
    current: bool
    quorum: bool
    witness: bool
    recipient: bool
    incumbent: bool
    higher_designations_cleared: bool
    payment_in_scope: bool
    case_matches: bool
    post_window_witness: bool


def step(state, action, evidence):
    if action == "advance":
        height = min(EXPIRED_HEIGHT, state.height + 1)
        return replace(state, height=height, steward_permit=state.steward_permit and height <= LAST_HEIGHT)
    if not evidence.current:
        return state
    if action in ("resolve", "restore"):
        witness = (evidence.witness if state.within_window else
                   state.height == EXPIRED_HEIGHT and state.post_window_adopted and evidence.post_window_witness)
        if not (evidence.quorum and evidence.case_matches and witness):
            return state
        if action == "resolve" and state.disputed:
            return replace(state, disputed=False)
        if action == "restore" and state.stewardship and not state.disputed and evidence.incumbent:
            return replace(state, stewardship=False, steward_permit=False)
        return state
    if not state.within_window:
        return state
    if action == "steward-permit":
        if state.stewardship and not state.disputed and evidence.recipient and evidence.payment_in_scope:
            return replace(state, steward_permit=True)
        return state
    if not evidence.quorum:
        return state
    if action == "hold" and evidence.witness:
        return replace(state, disputed=True)
    if state.disputed:
        return state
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
        return State(holder=state.holder + 1, generation=state.generation + 1, height=state.height)
    return state


def check_model():
    actions = ("absence", "advance", "hold", "resolve", "restore", "steward", "steward-permit",
               "rekey", "retire", "succeed")
    witnesses = tuple(Evidence(*bits) for bits in product((False, True), repeat=len(fields(Evidence))))
    pending = [State(), State(post_window_adopted=True)]
    seen = set(pending)
    explored = 0
    while pending:
        before = pending.pop()
        for action in actions:
            for evidence in witnesses:
                after = step(before, action, evidence)
                explored += 1
                if (after.generation < before.generation or after.holder < before.holder
                        or after.holder + 1 > after.generation
                        or (after.steward_permit and not (after.stewardship and after.within_window))):
                    raise ValueError("invalid reachable constitutional state")
                if after.holder != before.holder:
                    if (action not in ("retire", "succeed") or before.disputed or not evidence.current
                            or not before.within_window or not evidence.quorum or not evidence.recipient
                            or not evidence.higher_designations_cleared
                            or after.steward_permit or after.stewardship
                            or (action == "retire" and not evidence.incumbent)
                            or (action == "succeed" and not evidence.witness)):
                        raise ValueError("authority moved without the certified succession evidence")
                if action == "absence" and before != after:
                    raise ValueError("unavailability changed constitutional state")
                if (after.steward_permit and not before.steward_permit
                        and (action != "steward-permit" or before.disputed or not evidence.current
                             or not before.within_window or not evidence.recipient or not evidence.payment_in_scope)):
                    raise ValueError("a new stewardship permit exceeded its authenticated scope")
                if before.height == EXPIRED_HEIGHT and after != before:
                    if (action not in ("resolve", "restore") or not before.post_window_adopted
                            or not (evidence.current and evidence.quorum and evidence.case_matches
                                    and evidence.post_window_witness)
                            or (action == "restore" and not evidence.incumbent)
                            or (after.holder, after.generation) != (before.holder, before.generation)):
                        raise ValueError("expiry created an unauthorized constitutional transition")
                if after not in seen:
                    pending.append(after)
                    seen.add(after)
    without_incumbent = Evidence(current=True, quorum=True, witness=True, recipient=True, incumbent=False,
                                 higher_designations_cleared=True, payment_in_scope=True, case_matches=True,
                                 post_window_witness=True)
    initial = State(height=FIRST_HEIGHT)
    successor = step(initial, "succeed", without_incumbent)
    if step(successor, "succeed", without_incumbent) != State(holder=2, generation=3, height=FIRST_HEIGHT):
        raise ValueError("the two-generation successor trace is unavailable")
    steward = step(initial, "steward", without_incumbent)
    if step(steward, "restore", replace(without_incumbent, incumbent=True)) != initial:
        raise ValueError("the authenticated restoration trace is unavailable")
    last_height = State(height=LAST_HEIGHT, post_window_adopted=True)
    held = step(last_height, "hold", without_incumbent)
    expired_hold = step(held, "advance", without_incumbent)
    absent_witness = replace(without_incumbent, post_window_witness=False)
    if step(expired_hold, "resolve", absent_witness) != expired_hold:
        raise ValueError("an expired event witness resolved a held case")
    if step(expired_hold, "resolve", without_incumbent) != replace(expired_hold, disputed=False):
        raise ValueError("the pre-enrolled witness cannot resolve a held case after expiry")
    expired_steward = step(step(last_height, "steward", without_incumbent), "advance", without_incumbent)
    incumbent = replace(without_incumbent, incumbent=True)
    if step(expired_steward, "restore", incumbent) != replace(expired_steward, stewardship=False):
        raise ValueError("the proven incumbent cannot restore authority after stewardship expires")
    no_route = replace(expired_steward, post_window_adopted=False)
    if step(no_route, "restore", incumbent) != no_route:
        raise ValueError("expiry itself conferred restoration authority")
    return {"reachable_states": len(seen), "candidate_transitions": explored, "generation_bound": 3}


if __name__ == "__main__":
    from json import dumps

    print(dumps(check_model(), sort_keys=True))
