"""Mac CloudShell orchestration of the first public H5 provider window.

Caller supplies the measured certificate installer and independent HTTPS probe.
No SSH keys, signer inputs, new instances or IAM writes.
"""
import time
from secrets import token_hex
from fresh_h45_cloud import collect, digest, need, public_status
from fresh_h45_schedule import request
from community_protections import arm, permissions, backups, specification, verify
from community_public_guard import live, public_rules
from fresh_h45_firewall import EGRESS
from payment_provider_stop_readback import controls


class Provider:
    def __init__(self,aws,plan,expected,record):
        need(digest(plan)==expected and digest(plan["baseline"])==plan["baseline_pin"])
        self.aws,self.plan,self.expected,self.record=aws,plan,expected,record
        self.cfg=plan["cloud"]
        self.ec=aws.client("ec2",region_name="us-east-2")
        self.scheduler=aws.client("scheduler",region_name="us-east-2")
        self.ids={}
        self.certificate=True
        self.started=False
        self.ip=None

    def spec(self):
        p=self.plan
        need(digest(p)==self.expected)
        return specification(self.cfg,p["run"],p["role"],p["stop"],self.ids)

    def observe(self,stage):
        spec=self.spec()
        primary=[spec["stop"],*spec["cleanup"]]
        extra=backups(self.cfg,spec,self.certificate)
        cfg=dict(self.cfg,schedules=[j["name"] for j in primary]+[j["Name"] for j in extra])
        nonce=token_hex(32)
        start=int(time.time())
        raw=collect(self.aws,cfg,digest(cfg),nonce)
        now=int(time.time())
        public_status(raw,cfg,digest(cfg),nonce,start,now)
        jobs=verify(cfg,spec,raw["schedules"],self.certificate,now)
        for ident,r in raw["hosts"].items():
            gateway=ident==cfg["gateway"]
            need(r["state"]==("running" if stage=="live" or gateway and stage=="gateway" else "stopped"))
            if gateway and self.ip is not None:
                need(r["public"]==self.ip)
        current={r["SecurityGroupRuleId"]:r for r in raw["rules"]}
        need(len(current)==len(raw["rules"]))
        for name,rid in self.ids.items():
            row=current.pop(rid)
            group,action,perm=permissions(cfg)[name]
            need(row["GroupId"]==group and row["IsEgress"]==(action==EGRESS) and
                 all(row[k]==perm[k] for k in ("IpProtocol","FromPort","ToPort")))
            if "IpRanges" in perm:
                need(row.get("CidrIpv4")=="0.0.0.0/0" and not row.get("ReferencedGroupInfo"))
            else:
                need(row["ReferencedGroupInfo"]["GroupId"]==perm["UserIdGroupPairs"][0]["GroupId"]
                     and not row.get("CidrIpv4"))
        need(digest([current[k] for k in sorted(current)])==self.plan["baseline_pin"])
        if not self.certificate and "web" in self.ids:
            public_rules(cfg,self.plan["baseline"],self.plan["baseline_pin"],raw["rules"],spec)
            controls(spec,digest(spec),jobs,now)
        return cfg,raw

    def add(self,name):
        need(name not in self.ids and (name!="web" or not self.certificate))
        self.observe("gateway")
        group,action,permission=permissions(self.cfg)[name]
        add=self.ec.authorize_security_group_egress if action==EGRESS else self.ec.authorize_security_group_ingress
        row,=add(GroupId=group,IpPermissions=[permission])["SecurityGroupRules"]
        rid=row["SecurityGroupRuleId"]
        self.ids[name]=rid
        self.record("rule-"+name,dict(id=rid,group=group))
        spec=self.spec()
        target,=[r for r in spec["cleanup"] if r["rule"]==rid]
        self.scheduler.create_schedule(**request(spec,target))
        self.observe("gateway")

    def retire_http(self):
        spec=self.spec()
        rid=self.ids["http"]
        group=self.cfg["gateway_group"]
        self.ec.revoke_security_group_ingress(GroupId=group,SecurityGroupRuleIds=[rid])
        rules=self.ec.describe_security_group_rules(Filters=[dict(Name="group-id",Values=[group])])
        need(not rules.get("NextToken") and all(r["SecurityGroupRuleId"]!=rid and
            (r["IsEgress"] or r.get("FromPort")!=80) for r in rules["SecurityGroupRules"]))
        job,=[r for r in spec["cleanup"] if r["rule"]==rid]
        fallback,=[j for j in backups(self.cfg,spec,True) if j["Name"].endswith("-http")]
        for wanted in (request(spec,job),fallback):
            ref=dict(GroupName=spec["group"],Name=wanted["Name"])
            actual=self.scheduler.get_schedule(**ref)
            need(all(actual[k]==v for k,v in wanted.items()))
            self.scheduler.delete_schedule(**ref)
        self.ids.pop("http")
        self.certificate=False
        self.observe("gateway")

    def start(self,issue,probe):
        need(not self.started and callable(issue) and callable(probe))
        self.started=True
        self.record("launch",self.plan)
        self.record("armed",arm(self.aws,self.plan,self.expected))
        self.observe("stopped")
        gateway=self.cfg["gateway"]
        def boot(hosts):
            self.ec.start_instances(InstanceIds=hosts)
            self.ec.get_waiter("instance_running").wait(InstanceIds=hosts,
                WaiterConfig=dict(Delay=5,MaxAttempts=max(1,int((self.plan["stop"]-time.time())/5))))
        boot([gateway])
        self.ip=self.observe("gateway")[1]["hosts"][gateway]["public"]
        need(self.ip)
        for name in ("in","out","http"):
            self.add(name)
        try:
            leaf=issue(self.ip,self.plan["run"],self.plan["stop"])
        finally:
            self.retire_http()
        need(type(leaf) is str and len(leaf)==64)
        self.add("web")
        cfg,raw=self.observe("gateway")
        self.record("seven",dict(schedules=digest(raw["schedules"]),rules=digest(raw["rules"])))
        need(probe(self.ip,leaf,self.plan["run"],self.plan["stop"]) is True)
        self.observe("gateway")
        boot(sorted(set(cfg["hosts"])-{gateway}))
        final=dict(self.plan,cloud=cfg,controls=self.spec(),rule_ids=dict(self.ids),gateway_ip=self.ip)
        evidence=live(self.aws,final,digest(final))
        self.record("active",final)
        self.record("readback",evidence)
        return final,evidence
