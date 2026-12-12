"""Read both installed nine-role TEST exports after independent diagnostic replay."""
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import sys


def require(test, error):
    if not test:
        raise ValueError(error)


def arm(root, mode):
    folder = root / mode
    public = folder / "native"
    read = lambda name: json.loads((public / (name + ".json")).read_bytes())
    bridge = json.loads((folder / "receipt-bridge.json").read_bytes())
    report, trace, gate = (read(key) for key in ("report", "operator-lab", "verified-local-stage"))
    audit = read("keyless-duty-audit")
    checkpoint = audit["checkpoint"]
    require(bridge["diagnostic"] is True and bridge["qualifying_trials"] == 0
            and gate["gate_pass"] is True and all(gate["checks"].values()) and mode == trace["mode"]
            and bridge["source"] == report["source"] and bridge["tree"] == report["tree"]
            and bridge["receipt_sha256"] == sha256((public / "verified-local-stage.json").read_bytes()).hexdigest()
            and bridge["metrics"] == gate["metrics"] and report["checkpoint"] == checkpoint
            and checkpoint["height"] == bridge["replayed"] == 41 and audit == gate["duty_audit"],
            "the diagnostic must be complete and bound to the external replay")
    rows = trace["offer_to_first_certified_status_ms"]
    require(len(rows) == len(report["blocks"]) == 41 and all(
        h == block["height"] == index and tip == block["checkpoint"]["tip"]
        and 0 < ms <= block["submission_to_retention_ms"]
        for index, ((h, ms, tip), block) in enumerate(zip(rows, report["blocks"]), 1)),
        "unbound finality trace")
    hits = 0
    if mode == "shared":
        deliveries = trace["accepted_by_height"]
        require(trace["killed_and_cache_removed_after"] == 16 and trace["offline_heights"] == [17, 18]
                and [i["keyless_height"] for i in trace["starts"]] == [0, 18]
                and 0 < trace["starts"][-1]["recovery_ms"] <= 30000
                and [h for h, n in deliveries] == [h for h in range(1, 42) if h not in (17, 18)]
                and all(type(n) is int and 0 <= n <= 9 for h, n in deliveries)
                and any(n for h, n in deliveries if h <= 16) and any(n for h, n in deliveries if 19 <= h <= 38),
                "missing service fault, replay or installed consumer evidence")
        hits = sum(n for h, n in deliveries)
    duty = audit["counts"]
    people = audit["duty_identities"]
    require(len(set(people["performed"])) == 9 and duty["performed_duties"] == duty["scheduled_duties"] == 98,
            "unmatched post-fault load")
    workload = [[x["height"], x["operation"], len(x["outgoing"]), len(x["resulting"]), x["election_epoch"]]
                for x in report["blocks"]]
    costs = bridge["metrics"]
    latency = sorted(ms for h, ms, tip in rows)
    return (report["source"], report["tree"], workload), checkpoint["chain_id"], {
        "verified_duties": duty["performed_duties"], "performers": len(set(people["performed"])),
        "certificate_included": len(set(people["certificate_included"])),
        "included_duties": duty["certificate_included_duties"], "receipt_sha256": bridge["receipt_sha256"],
        "replay_height": bridge["replayed"], "service_installs": hits,
        "service_recovery_ms": None if mode == "direct" else trace["starts"][-1]["recovery_ms"],
        "parked_restart_ms": read("parked-restart")["start_to_visible_ms"],
        "first_certified_ms": {f"p{p}": latency[ceil(p * len(latency) / 100) - 1] for p in (95, 99)},
        "costs": costs}


def compare(root):
    direct, a, baseline = arm(root, "direct")
    shared, b, prototype = arm(root, "shared")
    require(direct == shared and a != b, "expected the same work on distinct fresh TEST chains")
    return {"source": direct[0], "tree": direct[1], "workload_sha256": sha256(
        json.dumps(direct[2], separators=(",", ":")).encode()).hexdigest(),
        "scope": "Same installed wheel, sequential arms on one TEST runner. Same operations and roster sizes. "
        "Fresh keys, entropy, assignments and certificate subsets. No claim of independent operators. "
        "Observed finality ends at first locally certified status matching the final seal. "
        "Whole-campaign PSS and disk growth are sampled, writes are lower bounds. No automatic promotion.",
        "direct": baseline, "shared": prototype, "promotion_authorized": False, "qualifying_trials": 0}


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2, sort_keys=True))
