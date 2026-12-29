"""Restricted, zero-spend, valueless TEST institutional decisions.

The enclosing native transaction verifies the chain, signer eligibility,
separation of keys, signatures on the entire action, height and finality.
Only verified identities reach apply(). State is reconstructed by replay.
Control and terms commitments require independent examination off chain.
"""
from copy import deepcopy
import hashlib
import re

from cryptogenesis.codec import canonical


R311 = "87a02b34af942bbcb7b3fe67376ac623a960f0c96ae366f038bea16bddaf2950"
EDITION_DOMAIN = b"sovereign/test/proposed-edition/v1\x00"
SCHEMA = "sovereign.test.founding.v1"
SCOPE = ["nominate-test-review", "accept-test-report"]
_FIELDS = {"record": {"subject"}, "authorize": {"subject"},
           "appoint": {"seat", "terms", "control", "available"},
           "ready": set(), "terminate": set()}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pin(value):
    _require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
             and value != "0" * 64, "expected a nonzero SHA-256 commitment")


def verify_edition(path):
    """Check a local archive without unpacking, publishing or adopting it."""
    with open(path, "rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").digest()
    _require(hashlib.sha256(EDITION_DOMAIN + checksum).hexdigest() == R311,
             "review archive does not match the proposed edition")
    return R311


def _ids(values):
    _require(type(values) in (list, tuple) and all(
        type(s) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", s)
        and s not in ("founder", "governance") for s in values), "invalid identity")
    _require(len(values) == len(set(values)), "duplicate identity")
    return set(values)


def _quorum(body, votes):
    _require(votes <= set(body) and len(votes) >= 2 * len(body) // 3 + 1,
             "missing full-roster quorum or ineligible identity")


def instrument(network, build, authority, *, opening=1, reviewers=(), through=None):
    """Bind a unique TEST name, qualified build and pre-existing authority.

    The outer native Genesis commits this descriptor and all role policies.
    The authority commitment is an input, never proof of its own admission.
    """
    _require(type(network) is str and network.isascii() and network.isprintable()
             and 0 < len(network) <= 160 and network == network.strip(),
             "expected a distinct TEST name")
    _pin(build)
    _pin(authority)
    _require(type(opening) is int and opening > 0, "invalid opening roster")
    _require(through is None or type(through) is int and through > 0,
             "invalid terminal height")
    data = {"schema": SCHEMA, "network": network, "build": build, "authority": authority,
            "edition": R311, "scope": SCOPE.copy(), "budget_atoms": 0, "opening": opening,
            "reviewers": sorted(_ids(reviewers)), "through": through}
    canonical(data)
    return data


def initial(instrument_data):
    _require(type(instrument_data) is dict and set(instrument_data) == {
        "schema", "network", "build", "authority", "edition", "scope", "budget_atoms",
        "opening", "reviewers", "through"}, "incomplete instrument")
    expected = instrument(**{k: instrument_data[k] for k in (
        "network", "build", "authority", "opening", "reviewers", "through")})
    _require(canonical(instrument_data) == canonical(expected), "unadmitted instrument")
    return {"instrument": expected, "mode": "founding", "retired_at": None,
            "epoch": 0, "sequence": 0, "roster": {}, "last": None}


def predecessor(state):
    return hashlib.sha256(b"sovereign/test/founding/state/v1\x00" + canonical(state)).hexdigest()


def action(state, kind, **fields):
    if kind == "appoint":
        fields.setdefault("available", [])
    return {**fields, "kind": kind, "predecessor": predecessor(state), "epoch": state["epoch"]}


def mode_at(state, height):
    _require(type(height) is int and height > 0, "invalid decision height")
    end = state["instrument"]["through"]
    if state["mode"] == "founding" and (state["retired_at"] is not None
                                       or end is not None and height > end):
        return "held"
    return state["mode"]


def apply(state, action, *, height, founder, seats=(), reviewers=(), consents=()):
    """Return one successor or raise ValueError. No transferable permits are issued."""
    _require(type(founder) is bool and type(action) is dict, "invalid authorization")
    kind = action.get("kind")
    _require(type(kind) is str and kind in _FIELDS and set(action)
             == {"kind", "predecessor", "epoch"} | _FIELDS[kind], "unauthorized action")
    _require(type(action["epoch"]) is int and action["epoch"] == state["epoch"]
             and action["predecessor"] == predecessor(state), "stale authority")
    mode = mode_at(state, height)
    _require(state["last"] is None or height >= state["last"]["height"], "height rollback")
    voters, checks, accepts = map(_ids, (seats, reviewers, consents))
    cfg = state["instrument"]
    _require(not (checks & (voters | accepts)), "self-review")
    _require(not accepts or kind == "appoint", "unexpected consent")
    _require(not voters or kind in ("appoint", "ready", "authorize"), "unexpected seat proof")
    if kind in ("appoint", "ready", "authorize"):
        _quorum(cfg["reviewers"], checks)
    else:
        _require(not checks, "unexpected review")

    new = deepcopy(state)
    roster = new["roster"]
    if mode != state["mode"]:
        new.update(mode=mode, retired_at=cfg["through"] + 1)
    capacity, votes = "founder", 0
    activating = False
    if kind == "appoint":
        # The nominee's terms commit the key policy, term, independent
        # assessment, duties, consent and other applicable conditions.
        seat = action["seat"]
        _ids([seat])
        _require(founder and accepts == {seat} and seat not in roster
                 and seat not in cfg["reviewers"], "invalid additive appointment")
        _pin(action["terms"])
        _pin(action["control"])
        _require(action["control"] not in {r["control"] for r in roster.values()},
                 "shared control")
        roster[seat] = {"terms": action["terms"], "control": action["control"]}
        new["epoch"] += 1
        _require(type(action["available"]) is list and action["available"] == sorted(voters),
                 "readiness differs from signed appointment")
        activating = bool(voters)
    elif kind == "ready":
        _require(not founder, "readiness is not founder assent")
        capacity, activating = "readiness", True
    elif kind == "terminate":
        _require(founder and mode == "founding", "no founding authority to retire")
        new.update(mode="held", retired_at=height)
    else:
        # Nomination and recording a report confer no right to execute it.
        _pin(action["subject"])
        if mode == "founding":
            _require(founder and not voters, "requires distinct founding authorization")
            capacity = "founding"
        else:
            _require(mode == "ordinary" and kind == "authorize" and not founder,
                     "mandate inactive")
            _quorum(roster, voters)
            capacity, votes = "ordinary", len(voters)
    if activating:
        _require(mode != "ordinary" and len(roster) >= cfg["opening"],
                 "opening roster incomplete or already active")
        _quorum(roster, voters)
        new.update(mode="ordinary", retired_at=new["retired_at"] or height)
    new["sequence"] += 1
    new["last"] = {"height": height, "kind": kind, "capacity": capacity,
                   "governor_votes": votes, "ready_seats": sorted(voters) if activating else [],
                   "reviewers": sorted(checks), "subject": action.get("subject"),
                   "predecessor": action["predecessor"]}
    return new
