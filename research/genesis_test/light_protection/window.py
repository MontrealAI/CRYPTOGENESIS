"""Read-only duration and Scheduler policy checks for the five-host LIGHT layout.

Call from an already authorized observer. No deployment, permission change, key
access or eligibility decision. Inputs and per-resource details stay private.
"""
from collections import defaultdict
from functools import lru_cache
from datetime import datetime, timedelta, timezone
import json
import re

UTC = timezone.utc
REGION = "us-east-2"
INTERVAL = timedelta(hours=72)
STOP = "stopInstances"
IN = "revokeSecurityGroupIngress"
OUT = "revokeSecurityGroupEgress"


def need(ok):
    if not ok:
        raise ValueError("LIGHT review incomplete")


def stamp(when):
    need(when.tzinfo is not None and when.microsecond == 0)
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def unique(pairs):
    out = dict(pairs)
    need(len(out) == len(pairs))
    return out


def time_of(job):
    need(job.get("ScheduleExpressionTimezone", "UTC") == "UTC")
    value = job["ScheduleExpression"]
    at = datetime.strptime(value, "at(%Y-%m-%dT%H:%M:%S)").replace(tzinfo=UTC)
    need(at.second == 0 and value == at.strftime("at(%Y-%m-%dT%H:%M:%S)"))
    return at


def groups(rule):
    """Return the single TCP connection named by this EC2 rule."""
    need(rule["IpProtocol"] == "tcp")
    first, last = rule["FromPort"], rule["ToPort"]
    need(type(first) is int and first == last and type(last) is int and 1 <= first <= 65535)
    source = rule.get("ReferencedGroupInfo", {}).get("GroupId")
    cidr = rule.get("CidrIpv4")
    need(bool(source) != bool(cidr) and not rule.get("CidrIpv6") and not rule.get("PrefixListId"))
    selector = {"UserIdGroupPairs": [{"GroupId": source}]} if source else {"IpRanges": [{"CidrIp": cidr}]}
    return dict(IpProtocol="tcp", FromPort=first, ToPort=last, **selector)


def bind(jobs, rules, hosts, role, group, edge, private, endpoint):
    """Bind each primary and backup to the same observed rule. Reject extras."""
    m = re.fullmatch(r"arn:aws:iam::([0-9]{12}):role/[a-zA-Z0-9+=,.@_/-]+", role)
    need(m and len(set(hosts)) == len(hosts) == 5 and len({edge, private, endpoint}) == 3)
    account = m.group(1)
    base = "arn:aws:ec2:" + REGION + ":" + account + ":"
    ids = {r["SecurityGroupRuleId"]: r for r in rules}
    need(len(ids) == len(rules))
    actions, times, names = [], defaultdict(list), set()
    halt = None
    for job in jobs:
        when = time_of(job)
        need(job["State"] == "ENABLED" and job["FlexibleTimeWindow"] == {"Mode": "OFF"})
        need(not job.get("StartDate") and not job.get("EndDate"))
        name = job["Name"]
        need(name not in names and job["GroupName"] == group and
             job["Arn"] == f"arn:aws:scheduler:{REGION}:{account}:schedule/{group}/{name}")
        names.add(name)
        target = job["Target"]
        need(set(target) == {"RoleArn", "Arn", "RetryPolicy", "Input"} and target["RoleArn"] == role)
        need(target["RetryPolicy"] == {"MaximumEventAgeInSeconds": 60, "MaximumRetryAttempts": 0})
        op = target["Arn"].split(":")[-1]
        need(op in (STOP, IN, OUT) and target["Arn"] == "arn:aws:scheduler:::aws-sdk:ec2:" + op)
        payload = json.loads(target["Input"], object_pairs_hook=unique)
        if op == STOP:
            need(halt is None and set(payload) == {"InstanceIds"} and
                 sorted(payload["InstanceIds"]) == sorted(hosts))
            halt = when
            actions.extend(("stop", when, op, base + "instance/" + key) for key in sorted(hosts))
            continue
        g = payload["GroupId"]
        need(g in {edge, private, endpoint})
        by_id = "SecurityGroupRuleIds" in payload
        need(set(payload) == {"GroupId", "SecurityGroupRuleIds" if by_id else "IpPermissions"})
        candidates = [r for r in rules if r["GroupId"] == g and r["IsEgress"] is (op == OUT)]
        if by_id:
            hits = [r for r in candidates if [r["SecurityGroupRuleId"]] == payload["SecurityGroupRuleIds"]]
        else:
            hits = [r for r in candidates if r["IpProtocol"] == "tcp" and
                    r["FromPort"] == r["ToPort"] and [groups(r)] == payload["IpPermissions"]]
        need(len(hits) == 1)
        rule = hits[0]
        peer = groups(rule).get("UserIdGroupPairs", [{}])[0].get("GroupId")
        if g == edge and op == IN and rule.get("CidrIpv4") == "0.0.0.0/0" and rule["FromPort"] == 443:
            kind = "https"
        elif g == edge and op == IN and peer == endpoint and rule["FromPort"] == 22:
            kind = "edge"
        elif g == endpoint and op == OUT and peer == edge and rule["FromPort"] == 22:
            kind = "endpoint"
        else:
            need(g == private and op == IN and peer == edge)
            kind = "private"
        times[kind].append((when, rule["SecurityGroupRuleId"], by_id))
        actions.append((kind, when, op, base + "security-group/" + g))
    need(halt is not None and set(times) == {"https", "edge", "endpoint", "private"})
    for kind, rows in times.items():
        need(len(rows) == 2)
        primary, backup = sorted(rows)
        need(primary[0] == halt < backup[0] and primary[1] == backup[1])
        need(primary[2] == (kind != "private") and not backup[2])
    return halt, actions


def simulate(iam, role, action, resource, when):
    """One AWS resource per simulation. A summary for several is ambiguous."""
    reply = iam.simulate_principal_policy(
        PolicySourceArn=role, ActionNames=[action], ResourceArns=[resource],
        ContextEntries=[
            dict(ContextKeyName="aws:CurrentTime", ContextKeyValues=[stamp(when)], ContextKeyType="date"),
            dict(ContextKeyName="aws:RequestedRegion", ContextKeyValues=[REGION], ContextKeyType="string")])
    need(not reply.get("IsTruncated", False) and len(reply["EvaluationResults"]) == 1)
    entry = reply["EvaluationResults"][0]
    need(entry["EvalResourceName"] == resource and entry["EvalActionName"].lower() == action.lower())
    need(not entry.get("MissingContextValues"))
    decision = entry["EvalDecision"]
    need(decision in ("allowed", "implicitDeny", "explicitDeny"))
    return decision


def inspect(iam, role, jobs, rules, hosts, group, edge, private, endpoint, now, start, expires):
    """Evaluate observed times and a hypothetical shift. No schedule writes."""
    need(now <= start and all(stamp(t) for t in (now, start)))
    need(start.second == 0 and expires.tzinfo is not None)
    halt, actions = bind(jobs, rules, hosts, role, group, edge, private, endpoint)
    need(now < halt)
    finish = start + INTERVAL
    gap = max(timedelta(), finish - halt)
    # No projection can turn a failed current window into a covered one.
    # The two edge-ingress rules share an IAM group. Preserve both rows
    # while avoiding duplicate calls for the same action, resource and second.
    @lru_cache(maxsize=None)
    def query(action, resource, at):
        return simulate(iam, role, action, resource, at)

    def probe(record):
        kind, when, op, resource = record
        action = "ec2:" + op[0].upper() + op[1:]
        def checks(base):
            return [query(action, resource, base + timedelta(seconds=s)) for s in (0, 59)]
        current = checks(when)
        shifted = checks(when + gap) if gap else current
        return dict(target=kind, at=stamp(when), observed_minute=current,
                    hypothetical_at=stamp(when + gap), hypothetical_minute=shifted)

    evidence = [probe(item) for item in sorted(actions)]

    end = max(a[1] for a in actions) + timedelta(seconds=59)
    def holds(name):
        return sorted(x["target"] for x in evidence if x[name] != ["allowed", "allowed"])
    return dict(
        observed_at=stamp(now), start=stamp(start), finish=stamp(finish), stop=stamp(halt),
        last_start_by_timer_only=stamp(halt - INTERVAL), last_cleanup_second=stamp(end),
        shortfall_seconds=int(gap.total_seconds()), current_denials=holds("observed_minute"),
        hypothetical_denials=holds("hypothetical_minute"), plan_covers_cleanup=expires > end,
        plan_covers_shifted_cleanup=expires > end + gap, resource_checks=evidence,
        model="IAM principal, instance or security group, start and end of invocation minute",
        decision="HOLD", authority="NONE", executed=False, qualified_seconds=0)
