"""Read-only, no credentials or launches. Size the next TEST rung from its verified predecessor.

The controller provides externally authenticated pins from the original plan,
complete inventory and independent replay. Always remeasure on the actual new host.
"""
import argparse
import json
from math import ceil, isfinite
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import host_ladder as ladder
import ladder_index


def require(value, why):
    if not value:
        raise ValueError(why)


def read(path, pin=None):
    if pin is not None:
        require(len(pin) == 64 and ladder_index.digest(path) == pin, "wrong external pin")
    return json.loads(path.read_bytes())


def scale(v, numerator, denominator):
    require(type(v) is int and v > 0, "positive measured bytes or KiB required")
    return (v*numerator+denominator-1)//denominator


def project(n, metrics, seconds, selected_bytes, subset_bytes):
    """Keep the measured fixed costs in the scaled estimate as a margin.

    The selected history grows with terminal height. Budget exports and
    scratch at the larger operator*height factor. The observed ratio of all
    subset bytes to the retained forecast cannot be silently discarded.
    """
    stages = sorted(ladder.EPOCHS)
    require(n in stages[:-1], "need 250 or 500 as predecessor")
    nxt = stages[stages.index(n)+1]
    h, end = (ladder.geometry(k)["terminal"] for k in (n, nxt))
    a, b = nxt*end, n*h
    used = metrics["shared_pool_bytes"]
    proof = max(2*ladder.LOW[nxt], scale(used, end, h),
                scale(used, ladder.LOW[nxt], ladder.LOW[n]), scale(subset_bytes, end, h))
    working = scale(metrics["peak_workspace_growth_bytes"], a, b)
    # Only add the increment above proof bytes already in measured workspace.
    working += max(0, proof - scale(used, a, b))
    # Retain selected seals, subset transport, a raw archive, extracted copy
    # and independent replay space. No assumed benefit from compression.
    one = scale(selected_bytes, a, b) + max(proof, scale(subset_bytes, a, b))
    staging = 5*one + max(proof, ceil(working/8))
    cpu = metrics["cpu_seconds"]
    require(all(type(t) in (int,float) and isfinite(t) and t > 0 for t in (cpu, seconds)), "invalid timing")
    return dict(predecessor=n, target=nxt, geometry=ladder.geometry(nxt),
                peak_pss_kib=scale(metrics["peak_pss_kib"], nxt, n), proof_bytes=proof,
                projected_cpu_seconds=ceil(cpu*a/b), comparable_host_seconds=ceil(seconds*a/b),
                working_bytes=working, staging_replay_bytes=staging,
                workspace_before_os_bytes=working+staging, admission=False)


def from_verified(root, *, inventory_pin, host_pin, verified, verified_pin, source, tree, run, n):
    """Consume only the independent verified.json paired with its original stage inventory."""
    require(n in (250, 500), "no later registered rung")
    ladder_index.index(root, inventory_pin)
    plan = read(root/"host.json", host_pin)
    ladder.validate(plan, n, source, tree)
    require(plan["host"]["run"] == run and plan["host"]["attempt"] == 1, "wrong campaign")
    stage = root/f"stage-{n}"
    native = stage/"native"
    v = read(verified, verified_pin)
    require(v["host_sha256"] == host_pin and read(stage/"stage-plan.json", host_pin) == plan
            and v["source"] == source and v["tree"] == tree, "wrong installed evidence")
    receipt = read(native/"verified-local-stage.json", v["receipt_sha256"])
    check(v, plan, receipt)
    require(ladder_index.digest(native/"proof-subsets/manifest.json") == v["subsets"]["manifest_sha256"]
            and ladder_index.digest(stage/"campaign-stdout.json") == ladder_index.digest(native/"report.json")
            == v["binding"]["report_sha256"], "changed subset, stdout or report")
    profile = read(stage/"profile-summary.json")
    m = v["metrics"]
    require(profile["return_code"] == 0 and not profile["workspace_disk_floor_hit"]
            and profile["peak_sampled_process_pss_kib"] == m["peak_pss_kib"]
            and profile["peak_sampled_workspace_growth_bytes"] == m["peak_workspace_growth_bytes"]
            and profile["child_cpu_seconds"] == m["cpu_seconds"]
            and profile["child_cpu_seconds"]/profile["elapsed_s"] == m["mean_cpu_cores"],
            "profile and replay disagree")
    inventory = read(root/"inventory.json")
    prefix = f"stage-{n}/native/proof-subsets/"
    transport = sum(v[0] for k,v in inventory.items() if k.startswith(prefix))
    selected = sum(v[0] for v in inventory.values()) - transport
    require(transport > m["shared_pool_bytes"] and selected > 0, "incomplete export")
    return dict(project(n,m,profile["elapsed_s"],selected,transport),
                prior=dict(inventory=inventory_pin, host=host_pin, verified=verified_pin,
                           run=run, source=source, tree=tree, selected_bytes=selected,
                           subset_transport_bytes=transport, receipt=v["receipt_sha256"]))


def check(v, plan, receipt):
    stage = plan["stage"]
    n = stage["operators"]
    ladder.check_receipt(receipt, plan, v["binding"])
    audit = receipt["duty_audit"]
    subset = v["subsets"]
    require(v["diagnostic"] is False and v["qualifying_trials"] == 1 and v["refused_mutations"] == 70
            and v["operators"] == v["simultaneous"] == v["performers"] == n
            and v["epochs"] == stage["epochs"] and v["replayed"] == stage["terminal"]
            and subset["complete"] is True and subset["checkpoint"] == audit["checkpoint"]
            and subset["logical_bytes"] == receipt["metrics"]["shared_pool_bytes"]
            and v["included_identities"] == len(receipt["duty_window"]["certificate_included"])
            and v["duties"] == audit["counts"] and v["metrics"] == receipt["metrics"]
            and v["fingerprint"] == ladder.cap.fingerprint(receipt), "not a verified predecessor")


def compare(projection, host, seconds):
    """Return deficits only. No inference of site, authorization or physical reservation."""
    base = ladder.budget(projection["target"], host, "", "")
    store = base["storage"]
    working = max(projection["working_bytes"],store["observed_100_scaled"] + store["lower_bound"])
    staging = max(projection["staging_replay_bytes"],store["staging_replay"])
    require(host["effective_cores"] > 0, "no CPU allocation")
    clock = max(projection["comparable_host_seconds"],
                ceil(projection["projected_cpu_seconds"]/host["effective_cores"]))
    return dict(admission=False, original_holds=base["hold"],
                additional_workspace_bytes=max(0,working+staging+store["os_floor"]-host["free_bytes"]),
                additional_pss_kib=max(0,projection["peak_pss_kib"]-base["limits"]["peak_pss_kib"]),
                additional_campaign_seconds=max(0,clock-seconds))


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__, "isolated interpreter required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--verified", type=Path, required=True)
    for name in ("inventory-pin","host-pin","verified-pin","source","tree"):
        p.add_argument("--"+name, required=True)
    for name in ("run","n"):
        p.add_argument("--"+name, type=int, required=True)
    print(json.dumps(from_verified(**vars(p.parse_args())),indent=2,sort_keys=True))
