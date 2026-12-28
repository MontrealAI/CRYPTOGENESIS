"""Read-only #354 supplement. Verify native history separately from clock and custody."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from cryptography.exceptions import InvalidSignature
from continuity import GATE, OBSERVED, read_window, review_progress
from inventory import pin, require
from placement import CURRENT_PLAN, VALIDATORS, WITNESSES, assess, coverage, evidence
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


def replay(state, archive_path, origin, spans, now, *, full=None, snapshot=None):
    """Use the existing native trust-store audit, including all bilateral handovers."""
    require(snapshot is None or full is None)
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
        # Both native passes must process exactly the same independently pinned v1 bytes.
        options = {}
        if snapshot is not None:
            approved = archive.ArchivePin(*snapshot)
            require(approved.height == current["anchor"]["height"])
            options["snapshot"] = approved
        audited = renewal._audit(state, archive_path, origin, current, backend, **options)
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
            expected_tip=anchor["block_id"], crypto=backend, observe_state=observe, **options)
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


def check(folder, inventory_pin, policy_pin, placement_pin, origin, now, *, partial=False, full_limits=None, snapshot=None):
    require(snapshot is None or full_limits is None)
    policy_path = folder / "policy.json"
    verify = review_progress if partial else read_window
    result = verify(folder, inventory_pin, policy_path, policy_pin, now)
    rows = read_json(folder / "inventory.json", inventory_pin)["records"]

    def artifact(gate):
        row = read_json(folder / (gate+".json"), rows[gate])
        return read_json(folder / (gate+".artifact"), row["artifact"])

    spans = artifact(GATE)["intervals"]
    begin, end = spans[0]["begin"], spans[-1]["end"]
    current = result["window_schema"] == OBSERVED
    plan, ranges, _ = assess(folder, placement_pin, begin,
                             observed=end-begin if current else None)
    require((plan["schema"] == CURRENT_PLAN) == current)
    require(plan["policy"] == policy_pin and any(a <= begin <= b for a, b in ranges))
    shifts = {s: r["shifts"] for s, r in plan["seats"].items()}
    require(end <= plan["end"] and coverage(shifts, begin, end) == [[begin, end]])
    proof = artifact(CUSTODY)
    require(set(proof) == {"schema", "placement", "origin", "archive", "trust", "sources", "handovers"})
    expected = "sovereign.test.custody-observations.v1" if full_limits is None else "sovereign.test.custody-observations.v2"
    require(proof["schema"] == expected)
    require(proof["placement"] == placement_pin and proof["origin"] == origin)
    sources = proof["sources"]
    require(type(sources) is dict and set(sources) == SOURCES)
    # Hash identity is independent of the filename and attachment extension.
    # Placement reports were checked for uniqueness by assess().
    seen = set(plan["support"].values())
    seen.update(seat["review"] for seat in plan["seats"].values())
    for span in spans:
        require(span["observation"] not in seen)
        seen.add(span["observation"])
    for digest in sources.values():
        require(digest not in seen)
        evidence(folder, digest)
        seen.add(digest)
    state, archive_path = folder/"retained", folder/"archive.jsonl"
    require(not state.is_symlink())
    if full_limits is None:
        if snapshot is not None:
            require(type(snapshot) is tuple and len(snapshot) == 3)
            digest, size, height = snapshot
            require(pin(digest) and digest == proof["archive"])
            require(type(size) is int and type(height) is int and 0 < height <= size - 2
                    and size < 2**63 and height >= spans[-1]["to_height"])
            require(archive_path.stat().st_size == size)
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
    options = {} if snapshot is None else {"snapshot": snapshot}
    native = replay(state, archive_path, origin, spans, cutoff, full=full, **options)
    policy = read_json(policy_path, policy_pin)
    require(native["genesis"] == policy["genesis"] and not native["rehearsal"])
    for key, seats in (("validators", VALIDATORS), ("witnesses", WITNESSES)):
        require(native[key] == {plan["seats"][seat]["credential"] for seat in seats})
    transitions(folder, native["changes"], proof["handovers"], seen)
    require(native["native_renewals"] == result["declared_renewals"])
    result.update({k: native[k] for k in ("native_renewals", "retained_checkpoints", "policy_transitions")})
    result.update(scope="signed review, enrollment pins, native replay and recorded checkpoint times",
                  full_rounds=full_limits is not None, physical_offline_status="EXTERNAL REVIEW REQUIRED", verified_live_hours=None,
                  live_qualification="HOLD", authorization="NONE")
    if snapshot is not None:
        result["v1_snapshot"] = dict(sha256=snapshot[0], bytes=snapshot[1], height=snapshot[2])
    return result


def parse_args(args):
    partial = args[:1] == ["--progress"]
    if partial:
        args = args[1:]
    limits = snapshot = None
    if args[:1] == ["--full"]:
        require(len(args) == 8)
        limits = tuple(map(int, args[1:3]))
        args = args[3:]
    elif args[:1] == ["--snapshot"]:
        require(len(args) == 9)
        snapshot = args[1], int(args[2]), int(args[3])
        args = args[4:]
    require(len(args) == 5 and not any(v.startswith("--") for v in args))
    return args, partial, limits, snapshot


if __name__ == "__main__":
    try:
        args, partial, limits, snapshot = parse_args(sys.argv[1:])
    except ValueError:
        sys.exit("usage: native_window.py [--progress] [--full MAX_BYTES MAX_BLOCKS | "
                 "--snapshot SHA256 BYTES HEIGHT] DIRECTORY INVENTORY_SHA POLICY_SHA PLACEMENT_SHA INITIAL_NATIVE_PIN")
    try:
        result = check(Path(args[0]), *args[1:], int(time.time()), partial=partial,
                       full_limits=limits, snapshot=snapshot)
        print(json.dumps(result))
        sys.exit(2 if result["missing"] else 0)
    except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError,
            RecursionError, AttributeError, InvalidSignature):
        sys.exit("HOLD | missing native runtime or invalid field evidence")
