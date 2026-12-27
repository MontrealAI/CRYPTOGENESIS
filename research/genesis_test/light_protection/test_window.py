"""Offline tests. No SDK, credentials, operator state or network."""
from datetime import datetime, timedelta, timezone
import json
import unittest

from window import inspect, IN, OUT, STOP

UTC = timezone.utc
START = datetime(2026, 12, 28, tzinfo=UTC)
NOW = START - timedelta(hours=2)
END = START + timedelta(hours=72)
OLD = END - timedelta(hours=30, minutes=35)
ROLE = "arn:aws:iam::000000000000:role/test"
HOSTS = list("abcde")


class Local:
    def simulate_principal_policy(self, **kw):
        resource, = kw["ResourceArns"]
        action, = kw["ActionNames"]
        assert kw["PolicySourceArn"] == ROLE
        at = kw["ContextEntries"][0]["ContextKeyValues"][0]
        deny = resource.endswith("/private") and at >= "2026-12-29T17:31:00Z"
        return {"EvaluationResults": [dict(EvalResourceName=resource, EvalActionName=action,
                EvalDecision="implicitDeny" if deny else "allowed")]}


def records(at):
    jobs, rules = [], []
    def add(op, offset, payload):
        name = "review" + str(len(jobs))
        jobs.append(dict(State="ENABLED", Name=name, GroupName="test",
            Arn="arn:aws:scheduler:us-east-2:000000000000:schedule/test/" + name,
            FlexibleTimeWindow={"Mode": "OFF"},
            ScheduleExpression=(at + timedelta(minutes=offset)).strftime("at(%Y-%m-%dT%H:%M:%S)"),
            Target=dict(Arn="arn:aws:scheduler:::aws-sdk:ec2:" + op, RoleArn=ROLE,
                RetryPolicy=dict(MaximumEventAgeInSeconds=60, MaximumRetryAttempts=0),
                Input=json.dumps(payload))))
    add(STOP, 0, dict(InstanceIds=HOSTS))
    for op, group, port, peer in [(IN, "edge", 443, None), (IN, "edge", 22, "endpoint"),
                                  (OUT, "endpoint", 22, "edge"), (IN, "private", 1111, "edge")]:
        key = "test-rule-" + str(len(rules))
        protocol = dict(IpProtocol="tcp", FromPort=port, ToPort=port)
        rule = dict(**protocol, GroupId=group, IsEgress=op == OUT, SecurityGroupRuleId=key)
        if peer:
            rule["ReferencedGroupInfo"] = dict(GroupId=peer)
            protocol["UserIdGroupPairs"] = [dict(GroupId=peer)]
        else:
            rule["CidrIpv4"] = "0.0.0.0/0"
            protocol["IpRanges"] = [dict(CidrIp="0.0.0.0/0")]
        rules.append(rule)
        backup = dict(GroupId=group, IpPermissions=[protocol])
        add(op, 0, backup if group == "private" else dict(GroupId=group, SecurityGroupRuleIds=[key]))
        add(op, 2 if group == "private" else 1, backup)
    return jobs, rules


def review(data, client=None, start=START, expiry=END + timedelta(days=1)):
    return inspect(client or Local(), ROLE, *data, HOSTS, "test", "edge", "private", "endpoint",
                   NOW, start, expiry)


class Checks(unittest.TestCase):
    def test_endpoints(self):
        result = review(records(OLD))
        self.assertEqual(result["shortfall_seconds"], 110100)
        self.assertEqual(result["current_denials"], [])
        self.assertEqual(result["hypothetical_denials"], ["private", "private"])
        self.assertEqual(len(result["resource_checks"]), 13)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["decision"], "HOLD")
        self.assertNotIn(ROLE, json.dumps(result))

    def test_shift_does_not_inherit_permissions(self):
        result = review(records(END))
        self.assertEqual(result["shortfall_seconds"], 0)
        self.assertEqual(result["current_denials"], ["private", "private"])
        self.assertFalse(result["executed"])
        self.assertEqual(result["qualified_seconds"], 0)

    def test_plan_expires_during_backup(self):
        self.assertFalse(review(records(END), expiry=END + timedelta(seconds=179))["plan_covers_cleanup"])

    def test_valid_simulation_still_holds(self):
        class AllAllowed(Local):
            def simulate_principal_policy(self, **kw):
                reply = super().simulate_principal_policy(**kw)
                reply["EvaluationResults"][0]["EvalDecision"] = "allowed"
                return reply
        result = review(records(END), client=AllAllowed())
        self.assertEqual(result["current_denials"], [])
        self.assertEqual(result["shortfall_seconds"], 0)
        self.assertEqual(result["decision"], "HOLD")
        self.assertTrue(result["plan_covers_cleanup"])
        self.assertEqual(result["qualified_seconds"], 0)

    def test_binding_changes(self):
        for change in [
            lambda j, r: j.pop(), lambda j, r: j.append(j[0]),
            lambda j, r: j[0].update(State="DISABLED"),
            lambda j, r: j[2].update(ScheduleExpression=j[0]["ScheduleExpression"]),
            lambda j, r: j[3].update(ScheduleExpressionTimezone="America/Toronto"),
            lambda j, r: j[0].update(EndDate=OLD),
            lambda j, r: j[0].update(FlexibleTimeWindow={"Mode": "FLEXIBLE"}),
            lambda j, r: j[1]["Target"].update(RoleArn=ROLE + "-other"),
            lambda j, r: j[0]["Target"].update(Input=json.dumps(dict(InstanceIds=HOSTS[:-1]))),
            lambda j, r: j[0]["Target"].update(Input=json.dumps(dict(InstanceIds=HOSTS, DryRun=True))),
            lambda j, r: j[0]["Target"].update(Input='{"InstanceIds":[],"InstanceIds":["a","b","c","d","e"]}'),
            lambda j, r: j[-1]["Target"].update(Input=j[2]["Target"]["Input"]),
            lambda j, r: r[0].update(CidrIpv4="127.0.0.1/32"),
            lambda j, r: r[2].update(IsEgress=False),
            lambda j, r: r.append(dict(r[0],SecurityGroupRuleId="extra")),
            lambda j, r: r[3].update(ReferencedGroupInfo={"GroupId":"different"}),
        ]:
            with self.subTest(line=change.__code__.co_firstlineno):
                data = records(OLD)
                change(*data)
                with self.assertRaises(ValueError):
                    review(data)

    def test_partial_policy_response(self):
        class Partial(Local):
            def simulate_principal_policy(self, **kw):
                answer = super().simulate_principal_policy(**kw)
                answer["EvaluationResults"][0]["MissingContextValues"] = ["absent"]
                return answer
        with self.assertRaises(ValueError):
            review(records(OLD), Partial())

    def test_checks_upper_boundary(self):
        class Edge(Local):
            def simulate_principal_policy(self, **kw):
                answer = super().simulate_principal_policy(**kw)
                if kw["ContextEntries"][0]["ContextKeyValues"][0].endswith("17:25:59Z"):
                    answer["EvaluationResults"][0]["EvalDecision"] = "explicitDeny"
                return answer
        self.assertEqual(len(review(records(OLD), Edge())["current_denials"]), 9)

    def test_no_backdating(self):
        with self.assertRaises(ValueError):
            review(records(OLD), start=NOW-timedelta(minutes=1))


if __name__ == "__main__":
    unittest.main()
