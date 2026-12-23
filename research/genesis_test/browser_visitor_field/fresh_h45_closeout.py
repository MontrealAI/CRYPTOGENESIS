"""Bounded AWS closeout for the existing private Ohio scope.
No creation, starting, policy update or schedule deletion. Never remove the
independent timeouts while host state or rule ownership remains uncertain.
"""
import time
from fresh_h45_firewall import exact_firewall
from payment_provider_stop_readback import need,digest,resource


class Closeout:
    def __init__(self,ec2,sts,scope,pin):
        from copy import deepcopy
        self.s=deepcopy(scope)
        s=self.s
        spec=s["controls"]
        need(digest(s)==pin and ec2.meta.region_name=="us-east-2"
             and sts.get_caller_identity()["Account"]==spec["account"]
             and len(set(spec["hosts"]))==len(spec["hosts"])==5
             and all(resource("i",host) for host in spec["hosts"])
             and digest(spec)==s["controls_pin"] and s["gateway"]!=s["endpoint"],
             "wrong closeout deployment")
        self.ec=ec2
        self.done=None
        self.bound={r["SecurityGroupRuleId"]:r for r in s["temporary"]}
        need(len(self.bound)==len(s["temporary"]) and len(self.bound)>0,"duplicate rule")
        exact_firewall(s["baseline"]+s["temporary"],s["baseline"],s["baseline_pin"],
                       spec,s["controls_pin"],s["gateway"],s["endpoint"],"mac" if len(s["addresses"])==1 else "cellular",s["addresses"])

    def inspect(self):
        s=self.s
        spec=s["controls"]
        result=self.ec.describe_instances(InstanceIds=spec["hosts"])
        rows=[i for r in result["Reservations"] for i in r["Instances"]]
        need(not result.get("NextToken") and len(rows)==5 and
             all(r["OwnerId"]==spec["account"] for r in result["Reservations"]) and
             {i["InstanceId"] for i in rows}==set(spec["hosts"]),"unexpected deployment")
        pages=self.ec.get_paginator("describe_security_group_rules").paginate(
            Filters=[dict(Name="group-id",Values=sorted([s["gateway"],s["endpoint"]]))])
        rules=[r for page in pages for r in page["SecurityGroupRules"]]
        return {i["InstanceId"]:i["State"]["Name"] for i in rows},rules

    def ensure_closed(self,run):
        s=self.s
        need(run==s["run"],"wrong run")
        states,rules=self.inspect()
        need(all(v=="stopped" for v in states.values()),"five stopped states required")
        exact_firewall(rules,s["baseline"],s["baseline_pin"],s["controls"],s["controls_pin"],
                       s["gateway"],s["endpoint"],"closed")
        self.done=dict(run=run,stopped=5,temporary=0,baseline=s["baseline_pin"])
        return self.done.copy()

    def stop_and_reconcile(self,run):
        s=self.s
        need(run==s["run"],"wrong run")
        if self.done is not None:
            return self.ensure_closed(run)
        spec=s["controls"]
        # The two safety actions must still be attempted if one request fails.
        errors=[]
        try:
            self.ec.stop_instances(InstanceIds=spec["hosts"])
        except Exception:
            errors.append("STOP response unavailable")
        try:
            _,rules=self.inspect()
            for row in rules:
                rid=row["SecurityGroupRuleId"]
                if rid not in self.bound:continue
                if row!=self.bound[rid]:
                    errors.append("rule changed")
                    continue
                try:
                    revoke=(self.ec.revoke_security_group_egress if row["IsEgress"]
                            else self.ec.revoke_security_group_ingress)
                    revoke(GroupId=row["GroupId"],SecurityGroupRuleIds=[rid])
                except Exception:
                    errors.append("removal response unavailable")
        except Exception:
            errors.append("readback unavailable")
        # No retry of an ambiguous write. Read through the scheduled cleanup.
        deadline=time.monotonic()+max(90,max(c["at"] for c in spec["cleanup"])+120-time.time())
        while True:
            try:
                receipt=self.ensure_closed(run)
                receipt["unconfirmed_responses"]=len(errors)
                return receipt
            except Exception:
                if time.monotonic()>=deadline:
                    raise RuntimeError("closeout unverified; retain schedules and reconcile") from None
                time.sleep(5)
