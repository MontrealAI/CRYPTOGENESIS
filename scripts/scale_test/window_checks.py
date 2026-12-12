"""Cross-check the advance TEST draw against every replayed election and live position."""


def check_schedule(plan, window, audit, samples, required, epochs):
    roles = plan["eligible"]
    rotations = plan["rotations"]
    if (not epochs or epochs < 3 or len(roles) != required or sorted(set(roles)) != roles
            or plan["missing"] or plan["chain_id"] != audit["checkpoint"]["chain_id"]
            or not plan["generated_at_ms"] <= window["start_utc_ms"] < window["end_utc_ms"]
            or not epochs == plan["last_epoch"] == window["last_selection_epoch"]
            == window["selection_epoch_limit"] == len(rotations)
            or rotations != audit["verified_elections"]
            or [r["epoch"] for r in rotations] != list(range(1, epochs + 1))
            or any(window[key] != roles for key in ("common_synchronized", "scheduled", "performed"))):
        return False
    start, end = window["start_after_height"], window["end_height"]
    expected = list(range(start + 1, end + 1))
    if (not audit["handoff"] or audit["handoff"]["height"] != rotations[1]["height"]
            or plan["disjoint"] != audit["handoff"]["disjoint"]
            or ((required >= 100 or plan["disjoint_required"]) and not plan["disjoint"])
            or start != rotations[1]["height"] + 3 or end != start + 2 * (epochs - 2)
            or end + 3 != audit["checkpoint"]["height"]
            or expected != audit["observed_heights"]
            or [r["height"] for r in rotations[2:]] != expected[1::2]):
        return False
    rows = (sample for sample in samples if start < sample["height"] <= end)
    pids = None
    for index, height in enumerate(expected):
        row = next(rows, None)
        if row is None or row["height"] != height:
            return False
        current = {role: worker["pid"] for role, worker in row["runtimes"].items()}
        if sorted(current) != roles or len(set(current.values())) != required or (pids and current != pids):
            return False
        pids = current
        rotation = rotations[2 + index // 2]
        active = sorted(key for key, worker in row["runtimes"].items() if worker["active"])
        if (active != rotation["incoming" if index % 2 else "outgoing"]
                or (index % 2 and row["tip"] != rotation["tip"])):
            return False
    if next(rows, None) is not None:
        return False
    expected_votes = sum(2 * len(r["outgoing"]) for r in rotations[2:])
    return (audit["counts"]["scheduled_duties"] == audit["counts"]["performed_duties"] == expected_votes
            and audit["certified_duty_heights"] == len(expected))
