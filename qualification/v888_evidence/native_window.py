"""Read-only #354 supplement. Verify native history separately from clock and custody."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from cryptography.exceptions import InvalidSignature
from continuity import GATE, WINDOW, read_window, review_progress
from inventory import require
from placement import VALIDATORS, WITNESSES, assess, coverage, evidence
from verify_reviews import digest_file, read_json

CUSTODY = "operations.custody"
SOURCES = {"restore", "exclusion", "journal", "mac", "ubuntu", "cost", "cleanup"}
ALLOCATION_BPS = {"frontier-reserve": 5000, "network-security": 2000,
                  "ecosystem": 1500, "treasury": 978, "founder": 522}


def opening(genesis):
    roles = genesis["founder_authority"]["allocation_accounts"]
    require(type(roles) is dict and roles.keys() == ALLOCATION_BPS.keys())
    expected = {roles[k]: v * 10**14 for k, v in ALLOCATION_BPS.items()}
    actual = {k: v["balance"] for k, v in genesis["accounts"].items() if v["balance"]}
    require(len(expected) == 5 and actual == expected and sum(actual.values()) == 10**18)


def chronology(records, spans, now):
    """Consume native-audited checkpoints in retention order, never sort by claimed time."""
    begin, end = spans[0]["begin"], spans[-1]["end"]
    require(begin < end <= now and records)
    # Use the checkpoint in force at entry. Do not count it as a renewal.
    active = None
    events = []
    for record in records:
        checked = record["verified_at"]
        statement = record["checkpoint"]["statement"]
        issued, expires = statement["issued_at"], statement["valid_until"]
        require(issued <= checked < expires and checked <= now)
        if checked <= begin:
            # The observer can lead a retained checkpoint, never roll back behind it.
            require(statement["height"] <= spans[0]["from_height"])
            active = (checked, issued, expires)
        elif checked < end:
            require(active is not None and active[0] < checked <= active[2])
            require(active[1] < issued and issued >= begin)
            active = (checked, issued, expires)
            events.append((checked, statement["height"]))
    require(active is not None and active[2] >= end)
    # Attribute by recorded verification time. Boundary events belong to the next span.
    pos = 0
    for span in spans:
        start = pos
        while pos < len(events) and events[pos][0] < span["end"]:
            checked, height = events[pos]
            require(span["begin"] <= checked and height <= span["to_height"])
            pos += 1
        require(pos - start == span["renewals"])
    require(pos == len(events))
    return pos


def replay(state, archive_path, origin, spans, now, *, full=None):
    """Use the existing native trust-store audit, including all bilateral handovers."""
    from cryptogenesis import archive, codec, crypto, history, history_renewal as renewal

    def fingerprint(value):
        return sha256(codec.canonical(value)).hexdigest()

    changes = {"validators": [], "witnesses": []}
    last = {}

    def roster(group, position, policies):
        identities = sorted(fingerprint(v) for v in policies.values())
        require(len(set(identities)) == (4 if group == "validators" else 3))
        if group in last and last[group] != identities:
            changes[group].append({"position": position, "credentials": identities})
        last[group] = identities

    # Match every observation boundary, including non-checkpoint heights.
    tips = {}
    for span in spans:
        for side in ("from", "to"):
            h, tip = span[side+"_height"], span[side+"_tip"]
            require(tips.setdefault(h, tip) == tip)

    def observe(ledger, block):
        require(ledger.quorum == 3)
        roster("validators", ledger.height, ledger._state["validators"])
        if ledger.height in tips:
            require(ledger.tip == tips.pop(ledger.height))

    if full is not None:
        from qualification import native_archive
        trust, digest, byte_limit, height_limit = full
        verified, final, records = native_archive.replay(
            archive_path, state, origin, trust, digest, max_bytes=byte_limit,
            max_blocks=height_limit, observe=observe)
        require(not tips and verified["full_rounds"])
    else:
        # Preserve the original v1 historical rehearsal path.
        backend = crypto.OpenSSLCrypto()
        current = renewal._read_state(state / renewal.STATE_NAME, backend)
        audited = renewal._audit(state, archive_path, origin, current, backend)
        require(audited["verified"] is True)
        cursor = current["evidence_digest"]
        records = []
        for _ in range(audited["retained_records"]):
            entry = renewal._read_evidence(state, cursor)
            policy = entry["policy"]
            require(len(policy["witnesses"]) == 3 and policy["witness_threshold"] == 2)
            history.require_dual_family_witnesses(policy)
            records.append(entry)
            cursor = entry["prior_evidence"]
        require(cursor is None)
        records.reverse()
        anchor = audited["anchor"]
        final = archive.verify_archive(archive_path, expected_chain_id=anchor["chain_id"],
            expected_tip=anchor["block_id"], crypto=backend, observe_state=observe)
        require(not tips and final.height == anchor["height"])
    count = chronology(records, spans, now)
    for record in records:
        policy = record["policy"]
        roster("witnesses", policy["version"], policy["witnesses"])
    genesis = final.genesis
    require(genesis["native_asset"] == {"symbol": "TEST", "decimals": 9}
            and len(genesis["validators"]) == 4 and final.quorum == 3
            and "financial_authority" not in genesis)
    opening(genesis)

    return dict(genesis=fingerprint(genesis),
                validators={fingerprint(v) for v in genesis["validators"].values()},
                witnesses={fingerprint(w) for w in records[0]["policy"]["witnesses"].values()},
                rehearsal=genesis["constitutional_test"]["scope"] == "isolated-valueless-test",
                changes=changes, native_renewals=count, retained_checkpoints=len(records),
                policy_transitions=sum(r["renewal"] is not None for r in records))


def transitions(folder, changes, handovers, seen):
    require(type(handovers) is dict and handovers.keys() == changes.keys())
    for group, expected in changes.items():
        reviews = handovers[group]
        require(type(reviews) is list and len(reviews) == len(expected))
        for review, actual in zip(reviews, expected, strict=True):
            require(type(review) is dict and set(review) == {"position", "credentials", "review"})
            require(type(review["position"]) is int and review["position"] == actual["position"])
            require(review["credentials"] == actual["credentials"])
            receipt = review["review"]
            require(receipt not in seen)
            evidence(folder, receipt)
            seen.add(receipt)


def check(folder, inventory_pin, policy_pin, placement_pin, origin, now, *, partial=False, full_limits=None):
    policy_path = folder / "policy.json"
    verify = review_progress if partial else read_window
    result = verify(folder, inventory_pin, policy_path, policy_pin, now)
    rows = read_json(folder / "inventory.json", inventory_pin)["records"]

    def artifact(gate):
        row = read_json(folder / (gate+".json"), rows[gate])
        return read_json(folder / (gate+".artifact"), row["artifact"])

    spans = artifact(GATE)["intervals"]
    begin, end = spans[0]["begin"], spans[-1]["end"]
    plan, ranges, _ = assess(folder, placement_pin, begin)
    require(plan["policy"] == policy_pin and any(a <= begin <= b for a, b in ranges))
    # Longer reports must also have quorum coverage beyond the first 72 hours.
    if end-begin > WINDOW:
        shifts = {s: r["shifts"] for s, r in plan["seats"].items()}
        require(end <= plan["end"] and coverage(shifts, begin, end) == [[begin, end]])
    proof = artifact(CUSTODY)
    require(set(proof) == {"schema", "placement", "origin", "archive", "trust", "sources", "handovers"})
    expected = "sovereign.test.custody-observations.v1" if full_limits is None else "sovereign.test.custody-observations.v2"
    require(proof["schema"] == expected)
    require(proof["placement"] == placement_pin and proof["origin"] == origin)
    sources = proof["sources"]
    require(type(sources) is dict and set(sources) == SOURCES)
    require(len(set(sources.values())) == len(SOURCES))
    for digest in sources.values():
        evidence(folder, digest)
    state, archive_path = folder/"retained", folder/"archive.jsonl"
    require(not state.is_symlink())
    if full_limits is None:
        digest_file(archive_path, proof["archive"])
    else:
        require(all(type(n) is int and n > 0 for n in full_limits) and len(full_limits) == 2)
    digest_file(state/"trust.json", proof["trust"])
    cutoff = now
    for gate in (GATE, CUSTODY):
        row = read_json(folder / (gate+".json"), rows[gate])
        envelope = read_json(folder / (gate+".review.json"), row["review"])
        cutoff = min(cutoff, envelope["issued"])
    require(cutoff >= end)
    full = (proof["trust"], proof["archive"], *full_limits) if full_limits is not None else None
    native = replay(state, archive_path, origin, spans, cutoff, full=full)
    policy = read_json(policy_path, policy_pin)
    require(native["genesis"] == policy["genesis"] and not native["rehearsal"])
    for key, seats in (("validators", VALIDATORS), ("witnesses", WITNESSES)):
        require(native[key] == {plan["seats"][seat]["credential"] for seat in seats})
    # A pre-agreed placement report cannot establish a later handover.
    seen = set(sources.values()) | set(plan["support"].values())
    seen.update(seat["review"] for seat in plan["seats"].values())
    transitions(folder, native["changes"], proof["handovers"], seen)
    require(native["native_renewals"] == result["declared_renewals"])
    result.update({k: native[k] for k in ("native_renewals", "retained_checkpoints", "policy_transitions")})
    result.update(scope="signed review, enrollment pins, native replay and recorded checkpoint times",
                  full_rounds=full_limits is not None, physical_offline_status="EXTERNAL REVIEW REQUIRED", verified_live_hours=None,
                  live_qualification="HOLD", authorization="NONE")
    return result


if __name__ == "__main__":
    args = sys.argv[1:]
    partial = args[:1] == ["--progress"]
    if partial:
        args = args[1:]
    limits = None
    if args[:1] == ["--full"] and len(args) == 8:
        limits = tuple(map(int, args[1:3]))
        args = args[3:]
    if len(args) != 5:
        sys.exit("usage: native_window.py [--progress] [--full MAX_BYTES MAX_BLOCKS] DIRECTORY INVENTORY_SHA POLICY_SHA PLACEMENT_SHA INITIAL_NATIVE_PIN")
    try:
        result = check(Path(args[0]), *args[1:], int(time.time()), partial=partial, full_limits=limits)
        print(json.dumps(result))
        sys.exit(2 if result["missing"] else 0)
    except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError,
            RecursionError, AttributeError, InvalidSignature):
        sys.exit("HOLD | missing native runtime or invalid field evidence")
