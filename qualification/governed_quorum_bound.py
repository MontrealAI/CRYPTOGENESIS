"""Check finite quorum and evidence bounds for the valueless governed peer."""

import argparse
from itertools import combinations, product
import json
from pathlib import Path

from cryptogenesis.codec import MAX_BYTES, MAX_INT
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

from .distributed_peer import ROUND_LIMIT
from .live_admission import MAX_MIGRATION_BYTES, MAX_PENDING
from .prepared_pq import RESERVE
from .restored_pq import REPLACEMENT
from .unified_network import GOVERNED_SEAL_FORMAT
from .unified_rules import UnifiedLedger


def _quorums(members, threshold):
    return [sum(1 << seat for seat in quorum) for quorum in combinations(members, threshold)]


def intersection_bound(count, threshold):
    """Model only signer overlap for two certificates on one certified parent."""
    original = _quorums(range(count), threshold)
    successor = _quorums(range(1, count + 1), threshold)
    overlaps = {left & right for left, right in product(original, repeat=2)}
    same_parent_minimum = min(mask.bit_count() for mask in overlaps)
    adjacent_roster_minimum = min((left & right).bit_count() for left, right in product(original, successor))
    if same_parent_minimum != 2 * threshold - count or adjacent_roster_minimum != same_parent_minimum - 1:
        raise RuntimeError("enumerated roster overlap differs from the quorum identity")

    masks = range(1 << count)
    overlap_survives = {capture: all(overlap & ~capture for overlap in overlaps) for capture in masks}
    assignments = mismatches = separate_route_checks_miss = 0
    for left, right in product(masks, repeat=2):
        assignments += 1
        effective_capture = left | right
        observed = overlap_survives[effective_capture]
        expected = effective_capture.bit_count() < same_parent_minimum
        mismatches += observed != expected
        separate_route_checks_miss += overlap_survives[left] and overlap_survives[right] and not observed
    if mismatches:
        raise RuntimeError("route capture union did not characterize the finite honest-intersection condition")

    # Each timeout packet may use its own eligible pair. The distinct seats
    # are counted after route choice, so the phase bound cannot be inferred.
    first_route = set(range((threshold + 1) // 2))
    second_route = set(range(len(first_route), threshold))
    counts = [len(first_route), len(second_route)]
    if max(counts) >= threshold or len(first_route | second_route) != threshold:
        raise RuntimeError("mixed timeout control failed")
    return {
        "n": count, "q": threshold, "same_parent_minimum_intersection": same_parent_minimum,
        "max_route_union_capture_for_honest_overlap": same_parent_minimum - 1,
        "adjacent_rosters_one_replacement_minimum_intersection": adjacent_roster_minimum,
        "quorum_pairs_checked": len(original) ** 2,
        "route_capture_pairs_checked": assignments,
        "independent_per_route_checks_miss_union_bound": separate_route_checks_miss,
        "mixed_timeout_witness": {"eligible_seats_per_route": counts, "distinct_timeout_seats": threshold,
                                  "phase_quorum_follows": False},
        "max_timeout_union_capture_for_one_honest_seat": threshold - 1,
    }


def _wire_size(value):
    return len(json.dumps(value, separators=(",", ":"), sort_keys=True).encode("ascii"))


def evidence_bound(count, threshold):
    """Bound locally emitted envelopes using the largest two signature encodings."""
    profiles = (*PQ_ONLY_ALGORITHMS, RESERVE, REPLACEMENT)
    sizes = {name: UnifiedLedger._SIGNATURE_SUITES[name].signature_bytes for name in profiles}
    pair = sorted(sizes, key=sizes.__getitem__, reverse=True)[:2]
    signatures = {name: "A" * (4 * ((sizes[name] + 2) // 3)) for name in pair}
    seats = [f"v{index:063d}" for index in range(count)]
    commitment = "a" * 96 + ":" + "a" * 96
    parent = {"chain_id": commitment, "height": MAX_INT, "parent": commitment,
              "epoch": MAX_INT, "roster": commitment}
    intent = "x" * MAX_MIGRATION_BYTES
    body = {"protocol": MAX_INT, "chain_id": commitment, "height": MAX_INT,
            "epoch": MAX_INT, "parent_hash": commitment, "state_root": commitment,
            "transactions": [intent]}
    proposal = {"kind": "proposal", "validator": seats[0], "round": ROUND_LIMIT,
                "proposal": commitment, "prior": ROUND_LIMIT - 1, "signatures": signatures}
    timeouts = [[{"kind": "timeout", "validator": seat, "round": number, "signatures": signatures}
                 for seat in seats[:threshold]] for number in range(ROUND_LIMIT)]

    def seal(committee_size):
        approvals = dict.fromkeys(seats[:committee_size], signatures)

        def phase(name, number):
            return {"round": number, "phase": name, "proposal": commitment, "signatures": approvals}

        return {"format": GOVERNED_SEAL_FORMAT, "anchor": parent, "proposal": proposal, "timeouts": timeouts,
                "prior_prevotes": phase("prevote", ROUND_LIMIT - 1), "prevotes": phase("prevote", ROUND_LIMIT),
                "precommits": phase("precommit", ROUND_LIMIT),
                "native_block": {"body": body, "certificate": approvals},
                "candidates": [body], "lock_observations": []}

    bounds = {
        "durable_seal": _wire_size({"source": "local-quorum", "seal": seal(threshold)}),
        "announcement_batch": _wire_size([{"body": body, "packet": proposal}] * (ROUND_LIMIT + 1)),
        "pending_queue": _wire_size([intent] * MAX_PENDING),
    }
    rounds = ROUND_LIMIT + 1
    own_packets = 3 * rounds + (rounds + count - 1) // count + 1
    relay_count = own_packets + (ROUND_LIMIT + 3) * threshold
    relay_bytes = 1 + relay_count * (1 + _wire_size(proposal))
    if max(bounds.values()) > MAX_BYTES:
        raise RuntimeError("a conservative locally emitted envelope size exceeds the wire budget")
    if relay_count > 100 or relay_bytes > MAX_BYTES:
        raise RuntimeError("the maximum retained-timeout relay cannot share the existing message endpoint")
    return {
        "max_round": ROUND_LIMIT, "wire_limit_bytes": MAX_BYTES,
        "largest_pair_raw_signature_bytes": {name: sizes[name] for name in pair},
        "local_upper_bounds_bytes": bounds,
        "local_minimum_headroom_bytes": MAX_BYTES - max(bounds.values()),
        "retained_timeout_relay_upper_bound": {"packets": relay_count, "bytes": relay_bytes},
        "all_roster_phase_and_native_approvals_upper_bound_bytes": _wire_size(seal(count)),
    }


def assess():
    return {
        "schema": "cryptogenesis.governed-quorum-bound.v1",
        "scope": "finite honest-intersection necessary condition and conservative local JSON size bounds",
        "cases": [{**intersection_bound(count, threshold), "evidence": evidence_bound(count, threshold)}
                  for count, threshold in ((4, 3), (7, 5))],
        "assumptions": [
            "The exact parent and roster are verified before any packet contributes to a quorum.",
            "A seat in the union of route capture sets can supply a conflicting signature on at least one route.",
            "Every other seat has one durable non-equivocating signer and retains its locks across rounds.",
            "This check does not model cryptography, delivery schedules, cross-round unlocking or operator deployment.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(assess(), indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(result, end="")
    else:
        with args.output.open("x", encoding="ascii") as output:
            output.write(result)


if __name__ == "__main__":
    main()
