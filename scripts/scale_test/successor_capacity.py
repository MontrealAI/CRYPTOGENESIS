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
import exact_ladder as exact
import gzip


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
    nxt = exact.successor(n)
    h = (ladder.geometry(n) if n == 250 else exact.geometry(n))["terminal"]
    return _project(n,nxt,h,metrics,seconds,selected_bytes,subset_bytes)


def recovery_projection():
    r = exact.recovery_basis()
    m = {k:r[k] for k in ("shared_pool_bytes","peak_pss_kib","cpu_seconds")}
    m["peak_workspace_growth_bytes"] = r["peak_profiled_workspace_bytes"]
    # One entire extra proof set plus the unpacked full repeat and expanded trace.
    out = _project(100,250,519,m,r["timing"]["profiled_elapsed_s"],
                   r["unpacked_public_bytes"]+r["expanded_samples_bytes"],r["shared_pool_bytes"])
    # Docket 184, d94a5981cf181eac6e079144d5793a2d0cac2bb1, first-join
    # SHA256SUMS c3baf63e3a85cdfda5637bef4da4d0b9482b791ffce50b8336539e39ced942a6.
    # Extra public receipt work was outside the matched enrollment wait.
    # Price all non-founders through the terminal height, without deducting
    # any avoided reopen work. Never score these diagnostics as throughput.
    stage = out["geometry"]
    roles = stage["operators"]-stage["founding"]
    delta = 27886525122-22319772637
    seconds = scale(delta,roles*stage["terminal"],494*10**9)
    wall = ceil(seconds*r["timing"]["profiled_elapsed_s"]/m["cpu_seconds"])
    out["prefix_overhead"] = dict(height=494,observed_extra_ns=delta,
                                  projected_cpu_seconds=seconds,comparable_seconds=wall)
    out["projected_cpu_seconds"] += seconds
    out["comparable_host_seconds"] += wall
    a = r["adverse"]
    require(out["peak_pss_kib"] >= a["peak_pss_kib"] and out["working_bytes"] >= a["peak_workspace_growth_bytes"]
            and out["projected_cpu_seconds"] >= a["cpu_seconds"]
            and out["comparable_host_seconds"] >= a["elapsed_s"],"below observed 250 lower bound")
    return out


def _project(n,nxt,h,metrics,seconds,selected_bytes,subset_bytes):
    stage = exact.geometry(nxt)
    end = stage["terminal"]
    rule = exact.POLICY["capacity"]
    a, b = nxt*end, n*h
    margin = 100 + rule["projection_margin_percent"]
    used = metrics["shared_pool_bytes"]
    proof = scale(max(used, subset_bytes), a*margin, b*100)
    working = scale(metrics["peak_workspace_growth_bytes"], a*margin, b*100)
    working += max(0, proof - scale(used, a*margin, b*100))
    one = scale(selected_bytes, a*margin, b*100) + proof
    if nxt == 250:
        # Reproduce the original, immutable 250 plan only.
        staging = rule["staging_copies"]*one + max(proof,ceil(working/8))
        overlap = {}
    else:
        # Producer terminal evidence, segmented parts, grouped ZIPs coexist.
        # Retain the expanded sample trace in the estimate. The clean reader
        # has separate storage, accounted for in route_budget.verifier.
        overlap = dict(terminal_export=one, parts=one, groups=one)
        staging = sum(overlap.values())
    cpu = metrics["cpu_seconds"]
    require(all(type(t) in (int,float) and isfinite(t) and t > 0 for t in (cpu, seconds)), "invalid timing")
    return dict(predecessor=n, target=nxt, geometry=stage,
                measurements=dict(metrics={k:metrics[k] for k in ("shared_pool_bytes",
                    "peak_workspace_growth_bytes","peak_pss_kib","cpu_seconds")}, seconds=seconds,
                    selected_bytes=selected_bytes, subset_bytes=subset_bytes),
                peak_pss_kib=scale(metrics["peak_pss_kib"], nxt, n), proof_bytes=proof,
                projected_cpu_seconds=ceil(cpu*a/b), comparable_host_seconds=ceil(seconds*a/b),
                working_bytes=working, staging_replay_bytes=staging,
                workspace_before_os_bytes=working+staging, admission=False,
                **(dict(producer_overlap=overlap) if overlap else {}))


def from_verified(root, *, inventory_pin, host_pin, verified, verified_pin, source, tree, run, n):
    """Consume only the independent verified.json paired with its original stage inventory."""
    exact.successor(n)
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
    if plan["schema"] == exact.SCHEMA:
        import exact_duty
        draw, _ = exact_duty.require_draw(native, plan["stage"], v["draw_sha256"])
        require(exact_duty.fp(draw) == v["binding"]["schedule"]
                and v["participation"]["receipt_sha256"] == v["receipt_sha256"], "different original draw or receipt")
        exact_duty.require_account(v["participation"], plan, receipt, host_pin, v["draw_sha256"])
        if n == 250:
            import combined_readback
            require(exact_duty.fp(v["combined_service"]) == exact_duty.fp(
                combined_readback.verify(stage, plan, receipt, read(native/"report.json")["blocks"])), "different clean service evidence")
    profile = read(stage/"profile-summary.json")
    m = v["metrics"]
    require(profile["return_code"] == 0 and not profile["workspace_disk_floor_hit"]
            and profile.get("safety_stop") is None
            and (plan["schema"] != exact.SCHEMA or v["duration_s"] == profile["elapsed_s"])
            and profile["peak_sampled_process_pss_kib"] == m["peak_pss_kib"]
            and profile["peak_sampled_workspace_growth_bytes"] == m["peak_workspace_growth_bytes"]
            and profile["child_cpu_seconds"] == m["cpu_seconds"]
            and profile["child_cpu_seconds"]/profile["elapsed_s"] == m["mean_cpu_cores"],
            "profile and replay disagree")
    inventory = read(root/"inventory.json")
    prefix = f"stage-{n}/native/proof-subsets/"
    transport = sum(v[0] for k,v in inventory.items() if k.startswith(prefix))
    selected = sum(v[0] for v in inventory.values()) - transport
    # Include expanded profile logs even when the archive happens to compress well.
    trace = stage/"profile-samples.jsonl.gz"
    if trace.is_file():
        with gzip.open(trace,"rb") as f:
            selected += sum(len(block) for block in iter(lambda:f.read(1<<20),b""))
    require(transport > m["shared_pool_bytes"] and selected > 0, "incomplete export")
    return dict(project(n,m,profile["elapsed_s"],selected,transport),
                prior=dict(n=n,inventory_pin=inventory_pin, host_pin=host_pin, verified_pin=verified_pin,
                           run=run, source=source, tree=tree, selected_bytes=selected,
                           subset_transport_bytes=transport, receipt=v["receipt_sha256"]))


def check(v, plan, receipt):
    stage = plan["stage"]
    n = stage["operators"]
    ladder.check_receipt(receipt, plan, v["binding"])
    if plan["schema"] == exact.SCHEMA:
        require(v["administrators"] == 1 and v["independent_sites_verified"] == 0
                and v["duration_s"] > 0, "wrong stage scope")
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
    fit = exact.assess(projection,host,seconds)
    return dict(admission=False, original_holds=fit["hold"], **fit["deficits"])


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
