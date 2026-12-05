"""Exercise approval verifier controls using retained public research evidence."""

from argparse import ArgumentParser
from hashlib import sha256
import gzip
import json
from pathlib import Path
from runpy import run_path


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verifier", type=Path, required=True)
    cli.add_argument("--expiry-history", type=Path, required=True)
    cli.add_argument("--expiry-seal", type=Path, required=True)
    cli.add_argument("--accelerated-approval-step", type=Path, required=True)
    cfg = cli.parse_args()

    code = run_path(str(cfg.verifier))
    actual = cfg.expiry_history
    fixture = json.loads((actual / "fixture-pins.json").read_bytes())
    start = json.loads((actual / "HOLD-START.json").read_bytes())
    expiry = json.loads((actual / "HOLD-FINISH-EXPIRY.json").read_bytes())
    genesis = json.loads((actual / "genesis.json").read_bytes())
    seal = json.loads(gzip.decompress(cfg.expiry_seal.read_bytes()))["seal"]
    manager = start["addresses"]["AGIJobManager"]
    token = start["addresses"]["MockERC20"]
    roles = {role: int(fixture["actors"][role], 16) for role in code["TOKEN_ROLES"]}
    step = cfg.accelerated_approval_step.read_bytes()
    paid = json.loads(step)["receipt"]["evm"]["logs"]
    helper = code["check_payout_logs"]
    inputs = (manager, token, roles, 1, (8_000_000, 30_000_000, 10_000_000, 52_000_000),
              expiry["liabilities_micro_units"], 0)
    credits = helper(paid, *inputs)
    duplicated = paid + [event for event in paid if event["address"] == token][:1]
    for altered in (paid[:-1], duplicated):
        try:
            helper(altered, *inputs)
        except ValueError:
            continue
        raise ValueError("altered public event list unexpectedly accepted")

    origin = expiry["collection_anchor"]["observed_after_collection_monotonic_ns"]
    seats = set(seal["native_block"]["certificate"])
    clock = code["peer_clocks"](actual, expiry["peers"], seats, genesis["certified_time"], expiry["timestamp"],
                                origin + expiry["same_boot_observed_elapsed_ns_before_submission"])
    if seats != clock.keys():
        raise ValueError("expiry certificate seats differ from the clock sample cohort")
    print(json.dumps({
        "status": "PASS_VERIFIER_CONTROLS",
        "verifier_source_sha256": sha256(cfg.verifier.read_bytes()).hexdigest(),
        "clock_scope": "original physically elapsed h46 expiry only",
        "payout_scope": "accelerated original manager proof fixture only",
        "accelerated_receipt_sha256": sha256(step).hexdigest(),
        "accelerated_case_height": 47,
        "fixture_credits_micro_units": credits,
        "removed_completion_and_duplicate_token_event_refused": True,
        "h46_certifying_seat_clock_samples": clock,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
