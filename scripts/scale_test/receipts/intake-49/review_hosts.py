"""Private, read-only review of existing 2 x 49 TEST owner records before link probes.

Use the schedule from protected intake on stdin. Supply each existing host
fingerprint independently. No signatures, probes, reservations or live credit.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"site-49"))
from site_reader import op, r, require, wallet, PINS

cap = r.cap
PLAN = json.loads(PINS.read_bytes())
CUSTODY = ("operator_acceptance_sha256", "exclusive_custody_sha256",
           "journal_custody_sha256", "storage_allocation_sha256")
AUTHORITY = ("site_acceptance_sha256", "administrator_sha256", "operator_group_sha256")
INVALID = (KeyError, TypeError, AttributeError, IndexError, ValueError, OverflowError)


def owner(host, slot, window, now):
    """Check the existing signed allocation's contents, independently of its peer."""
    _, pools, available, support = cap._host(host, 2, members=49)
    require(pools == {slot} and host["run_id"] == window["run_id"]
            and host["pool_count"] == 2, "wrong allocation")
    require(host["exclusive_journals"] is True and host["exclusive_signers"] is True,
            "missing exclusive custody")
    for name in AUTHORITY:
        r.DIGEST(host[name])
    require(len({r.DIGEST(host[k]) for k in CUSTODY}) == len(CUSTODY), "reused custody")
    start, end = window["valid_from_ms"], window["expires_ms"]
    m = host["measured_per_pool"]
    need = r.requirements(m, 1)
    # The native support reserve already includes zip and extracted data.
    # Compare to the combined floor separately, without charging copies twice.
    required = {k: need[k]+support[k] for k in cap.RESOURCES}
    required["workspace_bytes"] = max(required["workspace_bytes"], PLAN["planning_floor_bytes"]+1)
    gap = {k: max(0, required[k]-available[k]) for k in cap.RESOURCES}
    gap["relay_bps"] = max(0, need["relay_bps"]-cap._integer(host["net_relay_bps"]))
    gap["run_ms"] = max(0, need["duration_ms"]-(end-start))
    gap["late_start_ms"] = max(0, cap._integer(host["reserved_from_ms"],1)-start)
    gap["early_end_ms"] = max(0, window["verification_until_ms"]-cap._integer(host["reserved_until_ms"],1))
    # Lower bounds only. The exact link budgets and fresh store come from
    # the final measured intersite records in the original admission check.
    local, remote = (PLAN["retained"][n]["pin"] for n in (slot,1-slot))
    archive = max(local["bytes"],cap._integer(m["backup_bytes"],1))+local["archive_bytes"]
    for role, floor in (("archive",archive),("witness",remote["archive_bytes"]+remote["bytes"]+1)):
        gap[role+"_reserve_bytes"] = max(0,floor-host["support_reserve"][role]["workspace_bytes"])
    issues = []
    if not (cap._integer(host["measured_at_ms"],1) <= min(now,start)
            and max(start,now) < cap._integer(host["measurement_valid_until_ms"],1)):
        issues.append("measurement does not cover review and setup")
    if now >= end:
        issues.append("run expired")
    if not any(gap.values()) and not issues:
        cap.reservation_window([host],window)
    return dict(slot=slot, issues=issues, minimum_shortfall={k:v for k,v in gap.items() if v})


def review(hosts, window, pins, now):
    """Return only role numbers, generic reasons and private minimum deficits."""
    require(window["network"] == "TEST" and window["profile"]["members"] == 49
            and window["profile"]["pools"] == 2 and type(window["run_id"]) is str and window["run_id"]
            and cap._integer(window["valid_from_ms"],1) < cap._integer(window["expires_ms"],1)
            <= cap._integer(window["verification_until_ms"],1), "wrong schedule")
    require(type(hosts) is list and len(hosts) <= 2 and len(pins) == 2, "wrong slot count")
    rows, distinct, matched = [], [], {}
    for slot, pin in enumerate(pins):
        candidates = [h for h in hosts if h.get("pool_ids") == [slot]]
        if len(candidates) != 1 or not pin:
            reason = "missing or duplicate owner record" if len(candidates) != 1 else "missing independent pin"
            rows.append(dict(slot=slot, issues=[reason]))
            continue
        h = candidates[0]
        if r.FP(h) != r.DIGEST(pin):
            rows.append(dict(slot=slot, issues=["owner fingerprint mismatch"]))
            continue
        try:
            rows.append(owner(h,slot,window,now))
            matched[slot] = h
        except INVALID:
            rows.append(dict(slot=slot, issues=["invalid allocation, custody or resource record"]))
    if len(matched) == 2:
        a,b = matched[0],matched[1]
        if a["host_id"] == b["host_id"]:
            distinct.append("same host")
        if {a[k] for k in AUTHORITY} & {b[k] for k in AUTHORITY}:
            distinct.append("overlapping site or administration")
        if {a[k] for k in CUSTODY} & {b[k] for k in CUSTODY}:
            distinct.append("overlapping custody, acceptance or storage")
    clean = not distinct and all(not row["issues"] and not row["minimum_shortfall"] for row in rows)
    return dict(decision="HOLD", launch_authorized=False, live_credit=0, owner_records=rows,
                pair_issues=distinct, preliminary_checks_clear=clean)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("hosts",type=Path)
    parser.add_argument("--pin-0")
    parser.add_argument("--pin-1")
    args = parser.parse_args()
    try:
        result = review(wallet.read_json(args.hosts),json.load(sys.stdin),
                        [args.pin_0,args.pin_1],op.now())
    except (*INVALID, OSError, RecursionError):
        result = dict(decision="HOLD", launch_authorized=False, live_credit=0,
                      preliminary_checks_clear=False, error="unreadable or invalid input")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["preliminary_checks_clear"] else 1


if __name__ == "__main__":
    sys.exit(main())
