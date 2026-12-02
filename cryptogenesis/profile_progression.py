"""Monotonic, in-place application admission on an explicitly valueless genesis."""

import re
from copy import deepcopy

from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _integer, _object

FIELD = "valueless_profile_progression"
KIND = "advance_profile"
STAGES = ("compute", "commerce")
HISTORY = "profile_reviews"
EVIDENCE_FIELDS = {"stage", "release", "evidence", "parent", "state_root"}


def configure(ledger, genesis, state, seen_keys, admitted):
    from sovereign_compute import native, omega_commerce, omega_meter, omega_protocol

    if ("financial_authority" in genesis or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or "native_fees" not in genesis):
        raise LedgerError("profile progression requires an opted-in valueless sustained foundation")
    config = _object(genesis.get("native_compute"), label="staged Compute settings")
    if (config.get("profile") != native.STRICT_PROFILE or config.get("omega_assets") != omega_protocol.PROFILE
            or not omega_commerce.enabled(config) or not omega_meter.enabled(config)):
        raise LedgerError("profile progression requires the complete valueless strict commerce settings")
    native.validate_config(config)
    reviewers = _object(genesis[FIELD], set(STAGES), "stage review policies")
    for policy in reviewers.values():
        ledger._policy(policy, state["retired_families"], expected_version=1, admitted=admitted)
        ledger._unique_genesis_keys(policy, seen_keys)
    state[HISTORY] = []


def active_config(genesis, state):
    config = genesis.get("native_compute")
    if FIELD not in genesis:
        return config
    log = state[HISTORY]
    if not log:
        return None
    if len(log) == 1:
        return {key: value for key, value in config.items() if not key.startswith("omega_")}
    return config


def review_keys(genesis):
    return {key for policy in genesis.get(FIELD, {}).values() for key in policy["keys"].values()}


def _evidence(entry, stage):
    from sovereign_compute.native import commitment

    if entry["stage"] != stage or type(entry["release"]) is not str or not re.fullmatch("[a-f0-9]{40}", entry["release"]):
        raise LedgerError("profile review requires the exact next stage and source revision")
    for key in ("parent", "state_root", "evidence"):
        commitment(entry[key])


def requirements(ledger, state, payload):
    log = state.get(HISTORY)
    if log is None or len(log) >= len(STAGES):
        raise LedgerError("no further profile is authorized by this genesis")
    _object(payload, EVIDENCE_FIELDS, "profile endorsement")
    _evidence(payload, STAGES[len(log)])
    if payload["parent"] != ledger.tip or payload["state_root"] != ledger.state_commitment(state):
        raise LedgerError("profile endorsement does not match the exact current head")
    return ledger._genesis[FIELD][payload["stage"]]


def activate(ledger, state, payload, height):
    from sovereign_compute import native

    state[HISTORY].append({**deepcopy(payload), "height": height})
    if payload["stage"] == STAGES[0]:
        native.initialize(state, active_config(ledger._genesis, state))


def validate_snapshot(genesis, state, height):
    if FIELD not in genesis:
        return
    log = state.get(HISTORY)
    if type(log) is not list or len(log) > len(STAGES) or bool(log) != ("compute" in state):
        raise LedgerError("snapshot application state differs from its admitted profile")
    previous = 0
    for expected, entry in zip(STAGES, log):
        _object(entry, EVIDENCE_FIELDS | {"height"}, "profile history entry")
        _evidence(entry, expected)
        previous = _integer(entry["height"], previous + 1, height, "profile admission height")
