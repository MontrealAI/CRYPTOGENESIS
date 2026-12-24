"""Mac provider readback for Community 00001 public HTTPS. No AWS writes."""
import time
from secrets import token_hex
from fresh_h45_cloud import collect, public_status, digest, need
from fresh_h45_firewall import rules_by_id, INGRESS, EGRESS
from payment_provider_stop_readback import controls
from community_protections import specification, backups, verify


def public_rules(cfg, baseline, baseline_pin, rows, spec):
    gateway,endpoint=cfg["gateway_group"],cfg["endpoint_group"]
    groups={gateway,endpoint}
    need(len(groups)==2 and spec["account"]==cfg["account"])
    before=rules_by_id(baseline,groups,cfg["account"])
    after=rules_by_id(rows,groups,cfg["account"])
    need(digest([before[k] for k in sorted(before)])==baseline_pin and
         all(after.get(k)==v for k,v in before.items()))
    for r in before.values():
        if r["GroupId"]==gateway and not r["IsEgress"]:
            need(r["IpProtocol"]=="tcp" and r["FromPort"]==r["ToPort"]==22 and
                 r.get("CidrIpv4","").endswith("/32"))
    jobs={x["rule"]:x for x in spec["cleanup"]}
    need(len(jobs)==len(spec["cleanup"])==3 and set(jobs)==set(after)-set(before))
    seen=set()
    for key,job in jobs.items():
        r=after[key]
        out=r["IsEgress"]
        port=r["FromPort"]
        need(r["IpProtocol"]=="tcp" and port==r["ToPort"] and not r.get("CidrIpv6")
             and not r.get("PrefixListId") and job["group"]==r["GroupId"]==(endpoint if out else gateway)
             and job["action"]==(EGRESS if out else INGRESS))
        if port==22:
            need(not r.get("CidrIpv4") and r["ReferencedGroupInfo"]["GroupId"]==(gateway if out else endpoint))
        else:
            need(port==443 and not out and r["CidrIpv4"]=="0.0.0.0/0" and not r.get("ReferencedGroupInfo"))
        seen.add((out,port))
    need(seen=={(False,443),(True,22),(False,22)})


class NativeReadback:
    """Serialize the watch and seat observations on one inherited local socket."""
    def __init__(self,fd,stop):
        from fresh_h45_sdk_pipe import Observer
        from threading import Lock
        self._observer=Observer(fd,stop)
        self._lock=Lock()
        self._closed=False

    def collect(self,cfg,challenge,clock):
        with self._lock:
            need(not self._closed)
            self._closed=True
            result=self._observer.read(cfg,digest(cfg),challenge,clock)
            self._closed=False
            return result

    def close(self):
        self._closed=True
        self._observer.close()


def live(aws,plan,expected,clock=time.time):
    """After certificate validation and before any witness or sponsor operation."""
    need(digest(plan)==expected)
    spec,cfg=plan["controls"],plan["cloud"]
    jobs=[spec["stop"],*spec["cleanup"]]
    extra=backups(cfg,spec,False)
    need(spec==specification(cfg,plan["run"],spec["role"],plan["stop"],plan["rule_ids"]))
    need(sorted(cfg["hosts"])==sorted(spec["hosts"]) and cfg["schedule_group"]==spec["group"]
         and sorted(cfg["schedules"])==sorted([j["name"] for j in jobs]+[j["Name"] for j in extra])
         and all(j["name"].startswith("public-"+plan["run"][:12]+"-") for j in jobs))
    challenge=token_hex(32)
    start=int(clock())
    raw=(aws.collect(cfg,challenge,clock) if type(aws) is NativeReadback else
         collect(aws,cfg,digest(cfg),challenge,clock))
    now=int(clock())
    states=public_status(raw,cfg,digest(cfg),challenge,start,now)
    need(set(states.values())=={"running"} and raw["hosts"][cfg["gateway"]]["public"]==plan["gateway_ip"])
    primary=verify(cfg,spec,raw["schedules"],False,now)
    evidence=controls(spec,digest(spec),primary,now)
    need(plan["start"]<=start<=now<evidence["stop"]["at"]==plan["stop"]<=plan["start"]+3600
         and evidence["cleanup"]["at"]+120<cfg["expires"])
    by_id={r["SecurityGroupRuleId"]:r for r in raw["rules"]}
    for label,rid in plan["rule_ids"].items():
        need(by_id[rid]["FromPort"]==(443 if label=="web" else 22))
    public_rules(cfg,plan["baseline"],plan["baseline_pin"],raw["rules"],spec)
    return dict(run=plan["run"],observed_at=now,challenge=challenge,plan=expected,**evidence)
