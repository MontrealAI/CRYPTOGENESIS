"""Check the CI handoff between a full native producer and a separate cold runner."""
import argparse
import hashlib
import json
from pathlib import Path


SOURCE = "d3df0d8070f565a576dd78d08032e45286285b24"
HISTORICAL_HEAD = "3214170f6bbe308f80a7a2ac89031c4036953cace951649ecdac5af3059a6f37"
PROFILES = {
    "full": ((32776, 40960, 49152), (4684, 5855, 7027), 7032),
    "small": ((21, 35, 63), (4, 7, 12), 17),
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stable(value):
    # Each process times its own three waves and complete replay.
    return {**{k: v for k, v in value.items() if k != "cold_timings"},
            "cold_native_result": {k: v for k, v in value["cold_native_result"].items() if k != "elapsed_ms"}}


def check_campaign(observed, pin, profile):
    sizes, heights, terminal_height = PROFILES[profile]
    rows = observed["cohorts"]
    require(observed["schema"] == "stellar.native-state-wave-cold.v1" and observed["source"] == SOURCE,
            "unexpected source or native receipt")
    require(observed["head"] == observed["cold_native_result"]["head"] == pin and pin["height"] == terminal_height
            and observed["cold_native_result"]["certified_accounts"] == sizes[-1], "certified terminal head differs")
    require(tuple(row["certified_accounts"] for row in rows) == sizes
            and tuple(row["governed_reservation"] for row in rows) == sizes
            and tuple(row["head"]["height"] for row in rows) == heights, "fresh enrollment waves differ")
    require(tuple(m["capacity"] for m in observed["governance"]) == sizes
            and all(len(set(m["approvals"])) == 3 for m in observed["governance"])
            and [r["ordinal"] for r in observed["compared_refusals"]] == list(range(1, 9)), "governance or refusal evidence differs")
    opening = observed["funded_job_opening"]["job"]
    terminal = observed["terminal_job"]
    require(opening["status"] == "open" and opening["amount"] == opening["escrow"] == 15
            and all(r["funded_job"] == opening and r["native_supply"]["job_escrow"] == "15" for r in rows),
            "the same funded Job must retain its full escrow at each wave")
    require(all(terminal[k] == opening[k] for k in ("spec", "sponsor", "worker", "amount"))
            and terminal["status"] == "settled" and terminal["reason"] == "accepted" and terminal["escrow"] == 0
            and observed["cold_native_result"]["supply"]["job_escrow"] == "0"
            and all(r["native_supply"]["total"] == observed["cold_native_result"]["supply"]["total"] for r in rows),
            "funded Job settlement or native supply changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("producer", "consumer", "snapshot", "head", "historical_head", "source_profile", "output"):
        parser.add_argument("--" + arg.replace("_", "-"), dest=arg, type=Path, required=True)
    parser.add_argument("--head-sha256", required=True)
    parser.add_argument("--profile", choices=PROFILES, default="full")
    args = parser.parse_args()
    require(sha(args.head) == args.head_sha256, "independent original head SHA-256 differs")
    pin = read(args.head)
    require(sha(args.historical_head) == HISTORICAL_HEAD, "historical 49,152-account head differs")
    historical = read(args.historical_head)
    require(all(pin[k] != historical[k] for k in ("chain_id", "block_id", "state_root")),
            "fresh chain must differ from the previously published 49,152-account checkpoint")
    produced, received, restored = read(args.producer), read(args.consumer), read(args.snapshot)
    check_campaign(received, pin, args.profile)
    require(stable(produced) == stable(received), "cold readback differs from the producing runner")
    members = read(args.source_profile)
    require(members["commit"] == SOURCE and members["tree"] == "f42e7098ebe28f15d99a8bce8c3a47879a76583e"
            and len(members["files"]) == 544, "installed wheel members differ from the selected Git source")
    new_owners = received["cohorts"][-1]["new_owners"]
    require(restored["head"] == pin and restored["accounts"] == received["cold_native_result"]["certified_accounts"]
            and restored["terminal_job"] == "settled" and restored["funded_owners"]["count"] == new_owners
            and restored["funded_owners"]["distinct_signing_public_keys"] == 2 * new_owners,
            "independent keyless snapshot or original owner keys differ")
    report = {"schema": "stellar.hosted-full-state.cold.v1", "source": SOURCE, "source_tree": members["tree"],
              "head": pin, "head_sha256": args.head_sha256, "accounts": restored["accounts"], "new_owners": new_owners,
              "distinct_new_owner_signing_public_keys": 2 * new_owners, "governed_waves": list(PROFILES[args.profile][0]),
              "refusal_controls": len(received["compared_refusals"]), "funded_job": {"opening_escrow": 15, "terminal_escrow": 0, "status": "settled"},
              "stable_native_receipts_identical": True, "cold_receipt_sha256": sha(args.consumer), "snapshot_receipt_sha256": sha(args.snapshot),
              "distinct_from_historical_head_sha256": HISTORICAL_HEAD,
              "installed_source_members": len(members["files"]), "scope": "Separate GitHub-hosted runners under shared administration",
              "financial_authority": False}
    args.output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
