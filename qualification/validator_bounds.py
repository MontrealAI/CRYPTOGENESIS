"""Calculate validator quorum and full-mesh exchange bounds without allocating a roster."""

from argparse import ArgumentParser
import json

from cryptogenesis.ledger import EXPANDABLE_VALIDATOR_LIMIT, VALIDATORS


HORIZONS = (1, 4, 7, 13, 100, 1_000, 1_000_000, 1_000_000_000, 1_000_000_000_000)


def bounds(seats):
    if type(seats) is not int or seats < 1:
        raise ValueError("validator seats must be a positive integer")
    threshold = (2 * seats) // 3 + 1
    faults = (seats - 1) // 3
    return {
        "seats_considered": seats,
        "quorum": threshold,
        "minimum_quorum_overlap": 2 * threshold - seats,
        "byzantine_fault_budget": faults,
        "directed_full_mesh_exchanges_per_phase": seats * (seats - 1),
        "native_genesis_seat_count_supported": seats in (VALIDATORS, 7),
        "within_bounded_test_roster_limit": VALIDATORS <= seats <= EXPANDABLE_VALIDATOR_LIMIT,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("seats", type=int, nargs="*", help="one or more positive active committee sizes")
    args = parser.parse_args()
    try:
        projections = [bounds(seats) for seats in (args.seats or HORIZONS)]
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps({
        "schema": "sovereign.validator-bounds.v1",
        "scope": "static equal-weight active committee and all-to-all phase arithmetic",
        "projections": projections,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
