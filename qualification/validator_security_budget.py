"""Model validator coverage and a finite security budget in exact SOV atomic units."""

import argparse
import json
from pathlib import Path

from cryptogenesis.wallet import read_json


PROPOSED_SUPPLY_ATOMS = 10**18


def amount(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}")
    return value


def domain_threshold(counts, needed):
    covered = 0
    for rank, seats in enumerate(sorted(counts, reverse=True), start=1):
        covered += seats
        if covered >= needed:
            return rank
    raise ValueError("threshold exceeds the supplied voting seats")


def evaluate(config):
    domains = config["domains"]
    if type(domains) is not list or not domains:
        raise ValueError("supply a nonempty, declared grouping of voting seats")
    names, counts = set(), []
    cost = 0
    for domain in domains:
        name = domain["name"]
        if type(name) is not str or not name or name in names:
            raise ValueError("each declared domain needs a unique name")
        names.add(name)
        counts.append(amount(domain["seats"], "seats", 1))
        items = domain["costs_atoms_per_period"]
        if type(items) is not dict or not items:
            raise ValueError("each domain needs itemized costs per period")
        cost += sum(amount(value, item) for item, value in items.items())
    seats = sum(counts)
    quorum = 2 * seats // 3 + 1
    reserve = amount(config["authorized_reserve_atoms"], "authorized reserve")
    if reserve > PROPOSED_SUPPLY_ATOMS:
        raise ValueError("the authorized reserve cannot exceed the proposed fixed supply")
    fee = amount(config["validator_share_atoms_per_finalized_outcome"], "retained fee")
    paid = amount(config["realized_fee_paying_outcomes_per_period"], "paid outcomes")
    services = amount(config["realized_service_receipts_atoms_per_period"], "service receipts")
    periods = amount(config["periods"], "periods", 1)
    income = fee * paid + services
    shortfall = max(0, cost - income)
    fee_target = max(0, cost - services)
    minimum_paid = (fee_target + fee - 1) // fee if fee else None
    if fee_target == 0:
        minimum_paid = 0
    return {
        "seats": seats, "quorum": quorum, "modeled_shared_domains": len(domains),
        "seat_unavailability_to_stop_finality": seats - quorum + 1,
        "largest_declared_domain_seats": max(counts),
        "domains_to_form_quorum": domain_threshold(counts, quorum),
        "domains_to_stop_finality": domain_threshold(counts, seats - quorum + 1),
        "cost_atoms_per_period": str(cost), "income_atoms_per_period": str(income),
        "shortfall_atoms_per_period": str(shortfall),
        "break_even_fee_paying_outcomes_per_period": minimum_paid,
        "complete_deficit_periods_fundable": reserve // shortfall if shortfall else None,
        "remaining_authorized_reserve_at_horizon_atoms": str(max(0, reserve - shortfall * periods)),
        "unfunded_cost_at_horizon_atoms": str(max(0, shortfall * periods - reserve)),
        "assumed_new_native_issuance_atoms": "0",
        "scope": "Input-defined shared domains and per-period accounting. Operator attribution, independence, "
                 "reported costs, reserve authority and realized receipts require external evidence.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(read_json(args.inputs)), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
