"""Docket 184. Prospective single-host envelopes. No multi-site admission."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

if __package__:
    from . import federation_capacity as cap
else:
    import federation_capacity as cap

EPOCHS = {250: 160, 500: 160, 1000: 203}
# Lower bounds only. The independently measured reservation includes alternatives.
LOW = {250: 340347999, 500: 497204444, 1000: 860844480}
WHEEL = "db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc"
INVENTORY = "1e650daef6e9227c3a8984dd3fbf4a4502fc935879ac813a2b0097ff7cbfbd67"
PROVIDER = "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"
GIB = 1 << 30


def geometry(n):
    epochs = EPOCHS[n]
    end = 2*n + 2*(epochs-2)
    return dict(operators=n, epochs=epochs, first=2*n+1, last=end, terminal=end+3,
                duties=2*(4+5*(epochs-3)), founding=4, election_sizes=[5, 4]+[5]*(epochs-2),
                quorum_by_size={"4": 3, "5": 4}, coverage_first=True, disjoint=True)


def budget(n, host, source, tree):
    """Initial staging area includes private stores, shared pool and sampled logs.
    Archive/replay copies have their own headroom outside the runtime allocation.
    Estimate from the larger accepted 100 high-water marks through h519.
    """
    stage = geometry(n)
    free = host["free_bytes"]
    floor = max(2*GIB, free//12)
    projected = 6775377920*n*stage["terminal"]//51900
    # Cover temporary public output, profiles, archive/download and readback.
    # Signature subsets and page indexes are included again for export.
    copy = 2*LOW[n] + stage["terminal"]*n*320
    reserve = 5*copy + projected//8
    working = free - floor - reserve
    # The proof pool is *within* the working area, never added twice.
    proof = max(0, working - max(0, projected - LOW[n]))
    memory = host["available_kib"]
    keep = max(1024**2, memory//8)
    pss = memory - keep
    limits = dict(cap.LIMITS, peak_pss_kib=pss, max_average_cpu_cores=host["effective_cores"],
                  minimum_workspace_free_bytes=floor+reserve)
    reasons = []
    if proof < 2*LOW[n]:
        reasons.append("insufficient scratch for projected stores, proof alternatives and replay")
    if pss < 3416170*n//100:
        reasons.append("insufficient net RAM for projected runtime PSS")
    if host["free_inodes"] < 3*n*stage["terminal"] + 100*n:
        reasons.append("insufficient free inodes for per-role histories and staging")
    if host["fd_soft"] < n+100 or host["spare_tasks"] is not None and host["spare_tasks"] < 4*n+50:
        reasons.append("descriptor or process allocation")
    if host["busy_fraction"] > .25 or host["effective_cores"] <= 0:
        reasons.append("CPU allocation or competing load")
    return dict(asset="TEST", schema="docket-184-shared-v1", stage=stage, host=host, limits=limits,
                source=source, tree=tree, wheel=WHEEL, inventory=INVENTORY, provider=PROVIDER,
                runtime=dict(cap.PLAN["runtime"], public_proof_reservation_bytes=proof),
                storage=dict(os_floor=floor, staging_replay=reserve, working=working,
                             observed_100_scaled=projected, lower_bound=LOW[n]),
                os_reserve_kib=keep, hold=reasons)


def measure(directory):
    def value(name):
        path = Path("/sys/fs/cgroup") / name
        return path.read_text().strip() if path.exists() else "max"

    def counters():
        fields = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
        return sum(fields), fields[3]

    before = counters()
    time.sleep(4)
    after = counters()
    cpu = sorted(os.sched_getaffinity(0))
    quota = value("cpu.max").split()
    total = len(cpu) if quota[0] == "max" else min(len(cpu), int(quota[0])/int(quota[1]))
    memory = int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
    if value("memory.max") != "max":
        memory = min(memory, (int(value("memory.max"))-int(value("memory.current")))//1024)
    fs = os.statvfs(directory)
    if os.stat(directory).st_dev != os.stat(os.environ["RUNNER_TEMP"]).st_dev:
        raise ValueError("workspace and private stores must share measured storage")
    spare = None if value("pids.max") == "max" else int(value("pids.max"))-int(value("pids.current"))
    return dict(run=int(os.environ["GITHUB_RUN_ID"]), attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),
                sampled_at=int(time.time()), affinity=cpu, cpu_max=quota, effective_cores=total,
                busy_fraction=round(1-(after[1]-before[1])/(after[0]-before[0]), 5),
                available_kib=memory, free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                fd_soft=resource.getrlimit(resource.RLIMIT_NOFILE)[0], spare_tasks=spare,
                pressure={k: Path("/proc/pressure", k).read_text() for k in ("cpu","memory","io")})


def validate(plan, n, source, tree):
    if plan.get("schema") == "docket-184-exact-v2":
        if __package__:
            from . import exact_ladder
        else:
            import exact_ladder
        return exact_ladder.validate(plan,n,source,tree)
    if (plan["hold"] or plan["host"]["attempt"] != 1 or plan["host"]["run"] <= 0
            or cap.fingerprint(plan) != cap.fingerprint(budget(n, plan["host"], source, tree))):
        raise ValueError("unapproved TEST host plan")


def check_receipt(row, plan, binding):
    stage = plan["stage"]
    n, epochs = stage["operators"], stage["epochs"]
    validate(plan, n, plan["source"], plan["tree"])
    if row["scope"] != cap.LIVE_STAGE or row["campaign_export"] != binding or binding["diagnostic"] is not False:
        raise ValueError("wrong stage or evidence binding")
    if (binding["source"] != plan["source"] or binding["tree"] != plan["tree"]
            or binding["checkpoint_sha256"] != cap.fingerprint(row["duty_audit"]["checkpoint"])
            or binding["envelope"] != cap.fingerprint(plan)):
        raise ValueError("wrong producer, plan or checkpoint")
    cap._validate_stage(row, n, epochs, 2*n, stage["duties"], disjoint=True,
                        limits=plan["limits"], proof_bytes=plan["runtime"]["public_proof_reservation_bytes"])
    if plan["schema"] == "docket-184-exact-v2":
        m = row["metrics"]
        if (not 0 <= cap._integer(m["p95_offer_to_verified_ms"]) <= cap._integer(m["p99_offer_to_verified_ms"])
                <= m["p99_offer_to_retention_ms"] or m["p95_offer_to_verified_ms"] > m["p95_offer_to_retention_ms"]):
            raise ValueError("unbound verified finality")
    draws = row["duty_audit"]["verified_elections"]
    roles = sorted(f"seat-{i}" for i in range(n))
    included = row["duty_window"]["certificate_included"]
    if (row["duty_window"]["performed"] != roles or draws[0]["outgoing"] != sorted(f"seat-{i}" for i in range(stage["founding"]))
            or [len(d["incoming"]) for d in draws] != stage["election_sizes"]
            or not included or included != sorted(set(included)) or not set(included) <= set(roles)
            or not 2*sum(stage["quorum_by_size"][str(k)] for k in stage["election_sizes"][1:-1]) <= row["duty_audit"]["counts"]["certificate_included_duties"] <= stage["duties"]):
        raise ValueError("wrong TEST roster or vote counts")


def bind(plan, report, forecast, audit):
    stage = plan["stage"]
    n = stage["operators"]
    validate(plan, n, report["source"], report["tree"])
    if (not forecast["disjoint_required"] or not forecast["disjoint"]
            or forecast["rotations"] != audit["verified_elections"]
            or forecast["eligible"] != sorted(f"seat-{i}" for i in range(n))
            or report["contact_records"] != n or report["peer_instances"] != n
            or report["hosts"] != 1 or report["administrators"] != 1 or report["batch_pages"]
            or not all(report[k] is True for k in ("incremental_payees", "bounded_follower_sync",
                                                     "shared_runtime_code", "shared_public_proofs"))
            or [report[k] for k in ("founding_size","fault_committee_size","duty_committee_size")] != (
                [stage["founding"],stage["election_sizes"][0],stage["election_sizes"][-1]])):
        raise ValueError("wrong campaign or schedule")
    for b in report["blocks"]:
        quorum = stage["quorum_by_size"][str(len(b["outgoing"]))]
        if (any(len(b[k]) < quorum for k in ("prevote_signers","precommit_signers","application_signers"))
                or stage["first"] <= b["height"] <= stage["last"] and b["eligible"] != n):
            raise ValueError("wrong quorum or eligible population")
    return dict(envelope=cap.fingerprint(plan), schedule=cap.fingerprint(forecast),
                roster=cap.fingerprint(forecast["eligible"]))


def terminal(reconciliation, report):
    rows = reconciliation["transitions"]
    balances = rows[-1]["after"]["balances"]
    payee = "payee-" + report["permanently_exited"]
    paid = report["retirement_retained_paid_reward"]
    if (reconciliation["test_supply"] != report["test_supply"] or report["test_supply"] != 1000
            or len(rows) != report["checkpoint"]["height"]
            or any(row["after"]["balances"][payee] != paid for row in rows[-4:])
            or paid <= 0 or rows[-1]["balance_changes"]["bob"] != 19
            or balances["bob"] != 67 or balances["alice"] != 633 or balances["fees"] != 0
            or sum(balances.values()) != 1000 or any(row["after"]["escrow"] != 0 for row in rows)):
        raise ValueError("TEST settlement, paid exit or supply mismatch")


if __name__ == "__main__":
    n, dest = int(sys.argv[1]), Path(sys.argv[2])
    plan = budget(n, measure(dest.parent), os.environ["GITHUB_SHA"],
                  subprocess.check_output(["git","rev-parse","HEAD^{tree}"],text=True).strip())
    with dest.open("x") as f:
        json.dump(plan, f, indent=2, sort_keys=True)
    print(dest.read_text())
    if plan["hold"]:
        sys.exit("HOLD " + ", ".join(plan["hold"]))
