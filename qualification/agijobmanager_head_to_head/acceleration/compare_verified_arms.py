"""Tie producer timing records to independently replayed fresh-chain economic results."""

from argparse import ArgumentParser
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json

from cryptogenesis import wallet
from cryptogenesis.codec import canonical, digest

from producer_replay import PLAN_CALLS, economic_projection, pinned_json, public_policy_keys


def read_arm(root, producer_sha, replay_path, replay_sha):
    producer = pinned_json(root / "producer.json", producer_sha)
    verified = pinned_json(replay_path, replay_sha)
    genesis = pinned_json(root / "genesis.json", producer["pins"]["genesis.json"])
    for file in ("opening.json", "binding.json", "terminal.json"):
        pinned_json(root / file, producer["pins"][file])
    pinned_json(root / "frozen-plan.json", producer["prospective_plan_sha256"])
    report = verified["raw_keyless_economic_report"]
    projection = economic_projection(report, genesis)
    if (verified["status"] != "PASS_FRESH_SIGNED_WORKLOAD_KEYLESS"
            or producer["opening"] != report["opening"] or producer["terminal"] != report["terminal_checkpoint"]
            or producer["prospective_plan_sha256"] != report["plan_sha256"]
            or producer["terminal"]["chain_id"] != digest("genesis", genesis)
            or producer["terminal"]["height"] != verified["public_certificate_count"]
            or len(producer["calls"]) != PLAN_CALLS
            or [call["outcome"] for call in producer["calls"]] != report["calls"]
            or verified["normalized_economic_sha256"] != sha256(canonical(projection)).hexdigest()):
        raise ValueError("producer report differs from its independently verified signed history")
    return producer, projection, public_policy_keys(genesis)


def main():
    parser = ArgumentParser(description=__doc__)
    for variant in ("baseline", "candidate"):
        parser.add_argument("--" + variant, type=Path, required=True)
        parser.add_argument("--" + variant + "-producer-sha256", required=True)
        parser.add_argument("--" + variant + "-replay", type=Path, required=True)
        parser.add_argument("--" + variant + "-replay-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    baseline, base_economics, base_keys = read_arm(args.baseline, args.baseline_producer_sha256,
                                                  args.baseline_replay, args.baseline_replay_sha256)
    candidate, new_economics, new_keys = read_arm(args.candidate, args.candidate_producer_sha256,
                                                  args.candidate_replay, args.candidate_replay_sha256)
    if base_keys & new_keys or baseline["terminal"]["chain_id"] == candidate["terminal"]["chain_id"]:
        raise ValueError("producer comparison arms did not use independently regenerated fixture keys")
    if canonical(base_economics) != canonical(new_economics):
        raise ValueError("normalized producer comparison arms differ economically")
    if (baseline["worker"] != "stock" or candidate["worker"] == "stock"
            or baseline["local_cpu_affinity"] != candidate["local_cpu_affinity"]
            or baseline["implementation_sha256"]["producer"] != candidate["implementation_sha256"]["producer"]
            or baseline["implementation_sha256"]["fresh_fixture"] != candidate["implementation_sha256"]["fresh_fixture"]
            or baseline["execution_specification"] != candidate["execution_specification"]
            or baseline["execution_dependencies"] != candidate["execution_dependencies"]):
        raise ValueError("producer runs do not meet the common benchmark configuration")
    before = baseline["workload_resources"]["elapsed_ns"]
    after = candidate["workload_resources"]["elapsed_ns"]
    result = {"schema": "sovereign.acceleration.signed-producer-pair/v1", "status": "PASS_MATCHED_SIGNED_PRODUCER_PAIR",
              "scope": "Single matched run per configuration with common administration. Both histories are valueless.",
              "frozen_call_count": PLAN_CALLS, "normalized_economic_sha256": sha256(canonical(base_economics)).hexdigest(),
              "distinct_chain_ids": [baseline["terminal"]["chain_id"], candidate["terminal"]["chain_id"]],
              "distinct_public_policy_keys_per_arm": [len(base_keys), len(new_keys)],
              "producer_report_sha256": {"baseline": args.baseline_producer_sha256, "candidate": args.candidate_producer_sha256},
              "separate_stock_replay_sha256": {"baseline": args.baseline_replay_sha256, "candidate": args.candidate_replay_sha256},
              "matched_cpu_affinity": baseline["local_cpu_affinity"],
              "baseline_wall_ns": before, "candidate_wall_ns": after,
              "baseline_to_candidate_wall_ratio": format(Decimal(before) / after, ".3f")}
    wallet.write_json(args.output, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
