"""Offline LIGHT review only. No provider writes, remote sessions or credentials.

Pass the independently measured inputs from the sole controller, never an
untrusted deadline from the payload under review. All timestamps are UTC.
"""
from datetime import timedelta
from window import UTC, INTERVAL, bind, inspect, need, stamp

KINDS = frozenset(("https", "edge", "endpoint", "private"))


def calendar(start, *, readback_minutes=1):
    """Planning only. Preserve the observed offsets and six-minute permission horizon."""
    need(start.tzinfo == UTC and start.second == start.microsecond == 0)
    need(type(readback_minutes) is int and readback_minutes > 0)
    end = start + INTERVAL
    stop = end + timedelta(minutes=readback_minutes)
    return dict(start=stamp(start), end=stamp(end), stop=stamp(stop),
                primary=stamp(stop), fallback=stamp(stop + timedelta(minutes=1)),
                private_fallback=stamp(stop + timedelta(minutes=2)),
                last_invocation_second=stamp(stop + timedelta(seconds=179)),
                proposed_permission_expiry=stamp(stop + timedelta(minutes=6)),
                authority="NONE", executed=False, decision="HOLD")


def review(iam, role, jobs, rules, hosts, group, edge, private, endpoint, *,
           now, start, plan_expiry, private_port, temporary_ids, deadlines,
           approved_stop, cost, earliest_interruption):
    """One authenticated inventory. No projection or prior result is admissible as a successor.

    Cost fields are independently documented upper bounds in USD microdollars,
    with headroom for other consumption and unbilled usage. Unknowns fail closed.
    This function does not authenticate those inputs or grant operation.
    """
    need(type(private_port) is int and 1 <= private_port <= 65535)
    need(len(temporary_ids) == len(set(temporary_ids)) == 4)
    allowed = set(temporary_ids)
    chosen = [r for r in rules if r["SecurityGroupRuleId"] in allowed]
    need(len(chosen) == 4 and len(set(r["SecurityGroupRuleId"] for r in rules)) == len(rules))
    need([r["FromPort"] for r in chosen if r["GroupId"] == private] == [private_port])
    halt, actions = bind(jobs, chosen, hosts, role, group, edge, private, endpoint)
    # Reject a matching backup that would also match a non-temporary rule.
    need(bind(jobs, rules, hosts, role, group, edge, private, endpoint) == (halt, actions))
    need(len(actions) == 13 and halt == approved_stop)
    for kind in KINDS:
        due = sorted(when for k, when, _, _ in actions if k == kind)
        need(due == [halt, halt + timedelta(minutes=2 if kind == "private" else 1)])
    for dt in [now, start, halt, earliest_interruption, approved_stop, *deadlines.values()]:
        need(dt.tzinfo == UTC and dt.microsecond == 0)
    need(plan_expiry.tzinfo == UTC)
    need(set(deadlines) == {"controller", "gateway", "owner", "certificate", "stop",
                            "private", "https", "endpoint", "edge", "trust", "funding"})
    observed = inspect(iam, role, jobs, rules, hosts, group, edge, private, endpoint,
                       now, start, plan_expiry)
    last = max(row[1] for row in actions) + timedelta(seconds=59)
    issues = []
    if halt <= start + INTERVAL:
        issues.append("no final observation before STOP")
    if earliest_interruption < halt:
        issues.append("earlier shutdown or cleanup")
    for key, until in deadlines.items():
        if key in {"gateway", "owner", "certificate"}:
            through = halt
        elif key in {"stop", *KINDS}:
            through = max(at for kind, at, _, _ in actions if kind == key) + timedelta(seconds=59)
        else:
            through = last
        if until <= through:
            issues.append(key + " expiry")
    if observed["current_denials"]:
        issues.append("permission not demonstrated")
    if not observed["plan_covers_cleanup"]:
        issues.append("plan expiry")
    fields = {"active_free_plan", "eligible_only", "bounded", "credits", "unbilled",
              "other_use", "operation", "cleanup", "cash_due"}
    if not (type(cost) is dict and set(cost) == fields
            and all(cost[k] is True for k in ("active_free_plan", "eligible_only", "bounded"))
            and all(type(cost[k]) is int and cost[k] >= 0 for k in
                    ("credits", "unbilled", "other_use", "operation", "cleanup", "cash_due"))
            and cost["cash_due"] == 0 and cost["operation"] > 0
            and cost["credits"] > sum(cost[k] for k in ("unbilled", "other_use", "operation", "cleanup"))):
        issues.append("C$0 envelope missing or insufficient")
    return dict(stop=stamp(halt), last_possible_invocation=stamp(last),
                observed_denials=observed["current_denials"], issues=sorted(issues),
                decision="HOLD", authority="NONE", qualified_seconds=0, executed=False)
