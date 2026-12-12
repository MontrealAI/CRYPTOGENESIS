"""Read back a pinned paired-cost receipt. No seal replay or live credit."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_pair(pair, repeat, cross):
    arms, common = pair["arms"], pair["common"]
    order = ["baseline", "lookup"]
    if (repeat + int(cross)) % 2:
        order.reverse()
    require(pair["repeat"] == repeat and [a["mode"] for a in arms] == order, "incorrect order")
    require(re.fullmatch("[0-9a-f]{64}", pair["signed_seals_sha256"]), "missing signed input pin")
    pins = pair["terminal"]["checkpoints"]
    require([p["height"] for p in pins] == ([2, 1] if cross else [1, 0]), "incorrect heights")
    require(all(re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}", p[k])
                for p in pins for k in ("tip", "chain_id", "state_root")), "invalid checkpoint")
    require(pair["terminal"]["cut"] == dict(domains=2, supply=2000, spendable=2000, in_transit=0,
            application_escrow=0, entitlements=dict(claimed=0, cancelled=0, pending=0, settled=int(cross), refunded=0)),
            "wrong terminal obligations")
    require(0 < common["signing_cpu_ns"] < common["producer_cpu_ns"], "missing signing charge")
    for field in ("follower_crypto_calls", "follower_crypto_hits", "reserved_public_bytes", "relay_record_bytes",
                  "alternate_tls_body_bytes"):
        require(arms[0][field] == arms[1][field], "unmatched " + field)
    for arm in arms:
        tls, enabled = arm["tls"], arm["mode"] == "lookup"
        blocks = 3 if cross else 1
        require(arm["verified_after_cache_loss"] is True and arm["alternate_tls_body_bytes"] > 0
                and arm["reserved_public_bytes"] > 0 and (arm["relay_record_bytes"] > 0) == cross
                and (arm["relay_cpu_ns"] > 0) == cross, "missing proof, relay or fallback")
        require(arm["follower_crypto_calls"] > arm["follower_crypto_hits"] >= 0
                and arm["follower_crypto_backend_ns"] > 0, "missing verification")
        require(arm["local_candidates"] == int(enabled) * blocks * 4, "wrong candidate count")
        if enabled:
            require(all(v == 0 for v in tls.values()) and arm["disposable_bytes"] == 64*blocks,
                    "local lookup accounting differs")
        else:
            require(tls["requests"] >= tls["bodies"] >= 4*blocks and tls["body_bytes"] > 0, "missing peer fetch")
        require(all(type(v) is int and v >= 0 for k, v in arm.items() if k.endswith("_ns"))
                and arm["end_to_end_ns"] > common["producer_wall_ns"]
                and arm["keyless_recovery_ns"] > 0 and arm["alternate_retrieval_ns"] > 0
                and arm["total_cpu_ns"] == common["producer_cpu_ns"] + arm["service_cpu_ns"]
                + arm["keyless_recovery_cpu_ns"] + arm["alternate_retrieval_cpu_ns"], "invalid timing or CPU total")


def check(raw, pin):
    require(sha256(raw).hexdigest() == pin, "cost receipt differs from pin")
    data = json.loads(raw)
    require(data["live_decision"] == "HOLD" and data["followers"] == 4 and data["repeats"] == 8
            and set(data["outcomes"]) == {"local", "cross"}, "wrong diagnostic scope")
    checks, inputs, chains = {}, set(), set()
    for name, result in data["outcomes"].items():
        rows = result["pairs"]
        require(len(rows) == 8, "incomplete pairs")
        for n, row in enumerate(rows):
            check_pair(row, n, name == "cross")
            inputs.add(row["signed_seals_sha256"])
            chains.update(p["chain_id"] for p in row["terminal"]["checkpoints"])
        summary = {}
        for mode in ("baseline", "lookup"):
            arms = [a for row in rows for a in row["arms"] if a["mode"] == mode]
            summary[mode] = dict(median_total_cpu_ns=median(a["total_cpu_ns"] for a in arms),
                                 p99_end_to_end_ns=max(a["end_to_end_ns"] for a in arms),
                                 max_keyless_recovery_ns=max(a["keyless_recovery_ns"] for a in arms),
                                 median_keyless_recovery_ns=median(a["keyless_recovery_ns"] for a in arms),
                                 max_alternate_retrieval_ns=max(a["alternate_retrieval_ns"] for a in arms),
                                 median_tls_body_bytes=median(a["tls"]["body_bytes"] for a in arms))
        require(result["summary"] == summary, "changed summary")
        old, new = summary["baseline"], summary["lookup"]
        flags = {"cpu": new["median_total_cpu_ns"] < old["median_total_cpu_ns"]}
        for field, key in (("tail", "p99_end_to_end_ns"), ("keyless", "max_keyless_recovery_ns"),
                           ("alternate", "max_alternate_retrieval_ns")):
            flags[field] = new[key] <= old[key]
        checks[name] = "PASS" if all(flags.values()) else "HOLD"
        require(flags == result["diagnostic_checks"] and checks[name] == result["diagnostic_decision"],
                "changed disposition")
    require(len(inputs) == 16 and len(chains) == 32, "reused fixture")
    return dict(consistent_pairs=16, diagnostic=checks, live_credit=0, launch_authorized=False)


def check_mutations(raw):
    """Rehash each changed record. A new file digest cannot repair inconsistent evidence."""
    changes = (
        lambda data, row, arm: data.update(live_decision="PASS"),
        lambda data, row, arm: data["outcomes"]["cross"]["pairs"].pop(),
        lambda data, row, arm: row["arms"].reverse(),
        lambda data, row, arm: row["terminal"]["cut"].update(in_transit=1),
        lambda data, row, arm: row["terminal"]["checkpoints"][0].update(height=54),
        lambda data, row, arm: arm.update(total_cpu_ns=1),
        lambda data, row, arm: arm.update(verified_after_cache_loss=False),
        lambda data, row, arm: arm.update(follower_crypto_calls=0),
        lambda data, row, arm: arm.update(alternate_tls_body_bytes=0),
        lambda data, row, arm: arm.update(local_candidates=0),
        lambda data, row, arm: arm.update(relay_record_bytes=0),
        lambda data, row, arm: data["outcomes"]["local"]["summary"]["lookup"].update(p99_end_to_end_ns=1),
        lambda data, row, arm: data["outcomes"]["cross"].update(diagnostic_checks={}),
    )
    for n, change in enumerate(changes):
        data = json.loads(raw)
        row = data["outcomes"]["cross"]["pairs"][0]
        change(data, row, row["arms"][0])
        altered = json.dumps(data).encode()
        try:
            check(altered, sha256(altered).hexdigest())
        except ValueError:
            continue
        raise ValueError(f"accepted changed measurement {n}")
    return len(changes)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    raw = args.receipt.read_bytes()
    print(json.dumps(dict(check(raw, args.sha256), changes_refused=check_mutations(raw)), sort_keys=True))
