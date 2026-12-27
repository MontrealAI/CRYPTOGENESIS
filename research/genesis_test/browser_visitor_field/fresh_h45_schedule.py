"""Private H45 Scheduler construction and readback. No rule changes, no start.

Call only from the authorized controller with private pinned inputs.
A verified STOP and permission-specific backup removal must precede temporary
ingress. Keep the backup until the rule-ID cleanup is proved or reconciled.
"""
from datetime import datetime, timezone
import json
from payment_provider_stop_readback import STOP, REVOKE, digest, need, controls


def request(spec, row):
    if row==spec["stop"]:
        verb, payload=STOP, {"InstanceIds":spec["hosts"]}
    else:
        need(row in spec["cleanup"] and row["action"] in REVOKE,"unexpected rule")
        verb=row["action"]
        payload={"GroupId":row["group"],"SecurityGroupRuleIds":[row["rule"]]}
    expression=datetime.fromtimestamp(row["at"], timezone.utc).strftime("at(%Y-%m-%dT%H:%M:%S)")
    target=dict(Arn="arn:aws:scheduler:::aws-sdk:ec2:"+verb,RoleArn=spec["role"],
                Input=json.dumps(payload,sort_keys=True,separators=(",",":")),
                RetryPolicy=dict(MaximumEventAgeInSeconds=60,MaximumRetryAttempts=0))
    return dict(Name=row["name"],GroupName=spec["group"],ScheduleExpression=expression,
                ScheduleExpressionTimezone="UTC",State="ENABLED",ActionAfterCompletion="NONE",
                FlexibleTimeWindow=dict(Mode="OFF"),Target=target)


def read_exact(scheduler, spec, spec_pin, clock):
    need(scheduler.meta.region_name=="us-east-2" and digest(spec)==spec_pin,"binding changed")
    rows=[spec["stop"],*spec["cleanup"]]
    raw=[scheduler.get_schedule(Name=r["name"],GroupName=spec["group"]) for r in rows]
    result=controls(spec,spec_pin,raw,int(clock()))
    for row,actual in zip(rows,raw):
        wanted=request(spec,row)
        need(all(actual.get(k)==v for k,v in wanted.items()),"unexpected scheduled operation")
    return result


def execution(spec, spec_pin, events, now):
    """Check authenticated EC2 management events, separately from closed state.
    Reject delayed or duplicate invocations rather than guessing the origin.
    """
    need(digest(spec)==spec_pin and type(now) is int,"wrong event scope")
    records={}
    for e in events:
        identity=e.get("userIdentity",{})
        issuer=identity.get("sessionContext",{}).get("sessionIssuer",{})
        if issuer.get("arn")!=spec["role"]:
            continue
        need(e["eventSource"]=="ec2.amazonaws.com" and e["awsRegion"]=="us-east-2"
             and e["recipientAccountId"]==spec["account"] and identity["type"]=="AssumedRole"
             and not e.get("errorCode") and not e.get("errorMessage")
             and e.get("eventID"),"untrusted or failed role invocation")
        ts=int(datetime.fromisoformat(e["eventTime"].replace("Z","+00:00")).timestamp())
        name=e["eventName"]
        req=e["requestParameters"]
        response=e["responseElements"]
        need(response.get("requestId"),"missing EC2 response")
        if name=="StopInstances":
            ids=[v["instanceId"] for v in req["instancesSet"]["items"]]
            need(sorted(ids)==sorted(spec["hosts"]) and not req.get("force")
                 and not req.get("hibernate") and not req.get("skipOsShutdown"),"wrong STOP")
            states=response["instancesSet"]["items"]
            need(sorted(i["instanceId"] for i in states)==sorted(ids) and all(
                i["currentState"]["name"] in ("stopping","stopped") for i in states),
                "not all machines accepted STOP")
            row=spec["stop"]
        else:
            need(name in ("RevokeSecurityGroupIngress","RevokeSecurityGroupEgress"),"wrong operation")
            ids=[v["securityGroupRuleId"] for v in req["securityGroupRuleIds"]["items"]]
            matches=[c for c in spec["cleanup"] if c["group"]==req["groupId"]
                     and [c["rule"]]==ids and c["action"]==name[0].lower()+name[1:]]
            need(len(matches)==1,"wrong cleanup")
            removed=response["revokedSecurityGroupRuleSet"]["items"]
            need(response.get("_return") is True and len(removed)==1 and
                 removed[0]["securityGroupRuleId"]==ids[0] and
                 removed[0]["groupId"]==req["groupId"] and
                 removed[0]["isEgress"] is (name=="RevokeSecurityGroupEgress"),
                 "rule removal not confirmed")
            row=matches[0]
        need(row["at"]<=ts<=min(row["at"]+60,now) and row["name"] not in records
             and e["eventID"] not in records.values(),"stale or repeated event")
        records[row["name"]]=e["eventID"]
    need(set(records)=={r["name"] for r in [spec["stop"],*spec["cleanup"]]},
         "incomplete execution evidence")
    return dict(stop=True,removed=len(spec["cleanup"]),events=digest(records))
