"""Reconcile native fee receipts and declared operator costs against signed history."""

from argparse import ArgumentParser
from pathlib import Path

from . import archive, custody
from .codec import canonical
from .wallet import read_json


def report(path, *, chain_id, start_tip, end_tip, costs=None, seals=None, expected_height=None):
    """Use exact checkpoints and preserve whole units throughout reconciliation."""
    custody._commitment(chain_id, "chain ID")
    custody._commitment(start_tip, "start block")
    custody._commitment(end_tip, "end block")
    collector = None
    starting_balance = None
    starting_height = None
    fees = {"transfer": 0, "sponsor_account": 0}
    counts = {"transfer": 0, "sponsor_account": 0}
    credits = {}
    compute_fees = {}
    prior = None

    def observe(ledger, block):
        nonlocal collector, starting_height, starting_balance, prior
        if block is None:
            policy = ledger.genesis.get("native_fees")
            if policy is None:
                raise ValueError("fee reconciliation requires a genesis fee policy")
            collector = policy["collector"]
        if "compute" not in fees and ledger.compute_config() is not None:
            fees["compute"] = counts["compute"] = 0
        if starting_height is not None and block is not None:
            for transaction in block["body"]["transactions"]:
                body = transaction["body"]
                if body["kind"] in fees:
                    charge = body["payload"]["fee"]
                    if body["kind"] == "compute":
                        action = body["payload"]["action"]
                        compute_fees[action] = compute_fees.get(action, 0) + charge
                    fees[body["kind"]] += charge
                    counts[body["kind"]] += 1
                    for payee, amount in ledger.split_fee(prior, charge).items():
                        credits[payee] = credits.get(payee, 0) + amount
        if ledger.tip == start_tip:
            starting_height = ledger.height
            starting_balance = ledger.state["accounts"][collector]["balance"]
        prior = ledger.state if "validator_economics" in ledger.genesis else {}

    if seals is None:
        if expected_height is not None:
            raise ValueError("supply the expected height with native round seals")
        result = archive.verify_archive(Path(path), expected_chain_id=chain_id, expected_tip=end_tip,
                                        observe_state=observe)
    else:
        from qualification.native_history import observe_history

        pin = {"chain_id": chain_id, "height": expected_height, "block_id": end_tip}
        result = observe_history(path, seals, pin, observe)
    if starting_height is None:
        raise ValueError("start checkpoint is outside the verified history")
    end_balance = result.state["accounts"][collector]["balance"]
    total = sum(fees.values())
    record = {
        "schema": "cryptogenesis.native-fee-reconciliation.v1",
        "chain_id": chain_id,
        "from_exclusive": {"height": starting_height, "block_id": start_tip},
        "through_inclusive": {"height": result.height, "block_id": end_tip},
        "fees_base_units": {**{name: str(value) for name, value in fees.items()}, "total": str(total)},
        "certified_operations": counts,
        "collector": {"account": collector, "start_base_units": str(starting_balance),
                      "end_base_units": str(end_balance),
                      "net_non_fee_flows_base_units": str(end_balance - starting_balance - credits.get(collector, 0))},
    }
    if seals is not None:
        record["finality_evidence"] = "native-round-seals"
    if "compute" in fees:
        record["compute_fees_by_action_base_units"] = {k: str(v) for k, v in sorted(compute_fees.items())}
    distribution = "validator_economics" in result.genesis
    if distribution:
        record["fee_credits_base_units"] = {account: str(amount) for account, amount in credits.items()}
    if costs is not None:
        if (type(costs) is not dict or not costs or len(costs) > 64
                or any(type(name) is not str or not name or len(name) > 64 or
                       type(value) is not int or value < 0 for name, value in costs.items())):
            raise ValueError("provide a bounded map of declared nonnegative costs in the same native base units")
        declared = sum(costs.values())
        validator_credits = total - credits.get(collector, 0) if distribution else 0
        record["declared_operator_costs"] = {
            "coverage_basis": "validator fee credits" if distribution else "collector fee receipts",
            "validator_fee_credits_base_units": str(validator_credits),
            "validator_fee_credits_minus_declared_costs_base_units": str(validator_credits - declared),
            "individual_base_units": {name: str(value) for name, value in costs.items()},
            "total_base_units": str(declared),
            "coverage_delta_base_units": str((validator_credits if distribution else total) - declared),
        }
    return record


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path, help="streaming native-block certificate archive")
    source.add_argument("--genesis", type=Path, help="genesis for a sealed native-round history")
    parser.add_argument("--seals", type=Path, help="certified native-round directory")
    parser.add_argument("--expected-height", type=int, help="independently retained terminal round height")
    parser.add_argument("--expected-chain-id", required=True)
    parser.add_argument("--expected-start-tip", required=True)
    parser.add_argument("--expected-tip", required=True)
    parser.add_argument("--declared-costs", type=Path, help="local JSON map of same-unit operator costs")
    args = parser.parse_args(argv)
    if args.genesis is not None:
        if args.seals is None or args.expected_height is None:
            parser.error("--genesis requires --seals and --expected-height")
    elif args.seals is not None or args.expected_height is not None:
        parser.error("--seals and --expected-height require --genesis")
    try:
        costs = read_json(args.declared_costs) if args.declared_costs else None
        print(canonical(report(args.genesis or args.archive, chain_id=args.expected_chain_id,
                               start_tip=args.expected_start_tip, end_tip=args.expected_tip, costs=costs,
                               seals=args.seals, expected_height=args.expected_height)).decode())
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
