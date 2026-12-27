"""Public window schedules. Create protections only, never start or expose hosts."""
import json
import re
import time
from secrets import token_hex
from fresh_h45_cloud import collect, public_status, digest, need
from fresh_h45_schedule import request
from fresh_h45_firewall import INGRESS, EGRESS
from payment_provider_stop_readback import controls


def permissions(cfg):
    g,e=cfg["gateway_group"],cfg["endpoint_group"]
    need(g!=e)
    def port(n,**k):
        return dict(IpProtocol="tcp",FromPort=n,ToPort=n,**k)
    return {
        "in":(g,INGRESS,port(22,UserIdGroupPairs=[dict(GroupId=e)])),
        "out":(e,EGRESS,port(22,UserIdGroupPairs=[dict(GroupId=g)])),
        "web":(g,INGRESS,port(443,IpRanges=[dict(CidrIp="0.0.0.0/0")])),
        "http":(g,INGRESS,port(80,IpRanges=[dict(CidrIp="0.0.0.0/0")]))}


def specification(cfg,run,role,stop,ids):
    need(re.fullmatch("[a-f0-9]{64}",run) and type(stop) is int and stop%60==0)
    need(len(cfg["hosts"])==5 and cfg["gateway"] in cfg["hosts"])
    prefix="public-"+run[:12]+"-"
    group=cfg["schedule_group"]
    need(role=="arn:aws:iam::"+cfg["account"]+":role/"+group+"-stop")
    spec=dict(account=cfg["account"],role=role,group=group,hosts=sorted(cfg["hosts"]),
              stop=dict(name=prefix+"stop",at=stop),cleanup=[])
    perms=permissions(cfg)
    need(set(ids)<=set(perms) and len(set(ids.values()))==len(ids))
    for k,rid in sorted(ids.items()):
        g,action,_=perms[k]
        need(re.fullmatch(r"sgr-(?:[0-9a-f]{8}|[0-9a-f]{17})",rid))
        spec["cleanup"].append(dict(name=prefix+"id-"+k,at=stop if k!="http" else stop-3000,
                                    group=g,action=action,rule=rid))
    return spec


def backups(cfg,spec,certificate):
    jobs=[]
    for k,(g,action,permission) in permissions(cfg).items():
        if k=="http" and not certificate:
            continue
        at=spec["stop"]["at"]+60-(3000 if k=="http" else 0)
        row=dict(name=spec["stop"]["name"][:-4]+k,at=at,action=action,group=g,rule="unused")
        job=request(dict(spec,cleanup=[row]),row)
        job["Target"]["Input"]=json.dumps(dict(GroupId=g,IpPermissions=[permission]),
                                             sort_keys=True,separators=(",",":"))
        jobs.append(job)
    return jobs


def verify(cfg,spec,raw,certificate,now):
    primary=[request(spec,row) for row in [spec["stop"],*spec["cleanup"]]]
    fallback=backups(cfg,spec,certificate)
    jobs=primary+fallback
    table={r["Name"]:r for r in raw}
    need(len(table)==len(raw)==len(jobs) and set(table)=={j["Name"] for j in jobs})
    for j in jobs:
        row=table[j["Name"]]
        need(row["Arn"]=="arn:aws:scheduler:us-east-2:"+cfg["account"]+":schedule/"+
             spec["group"]+"/"+j["Name"] and not row.get("StartDate") and not row.get("EndDate"))
        need(all(row.get(k)==v for k,v in j.items()))
    need(now<spec["stop"]["at"]-(3000 if certificate else 0))
    return [table[j["Name"]] for j in primary]


def arm(aws,plan,expected,clock=time.time):
    """Require pinned stopped inventory, independent readback and an empty group."""
    need(digest(plan)==expected)
    cfg=plan["cloud"]
    need(cfg["schedules"]==[] and plan["start"]<=clock()<plan["stop"]<=plan["start"]+3600
         and plan["stop"]+120<cfg["expires"])
    spec=specification(cfg,plan["run"],plan["role"],plan["stop"],{})
    def snapshot(c):
        t=int(clock())
        nonce=token_hex(32)
        raw=collect(aws,c,digest(c),nonce,clock)
        states=public_status(raw,c,digest(c),nonce,t,int(clock()))
        need(set(states.values())=={"stopped"} and digest(raw["rules"])==plan["baseline_pin"])
        return raw
    snapshot(cfg)
    scheduler=aws.client("scheduler",region_name="us-east-2")
    jobs=[request(spec,spec["stop"]),*backups(cfg,spec,True)]
    need(clock()<plan["stop"]-3000)
    for job in jobs:
        scheduler.create_schedule(**job)
    observed=dict(cfg,schedules=[j["Name"] for j in jobs])
    raw=snapshot(observed)
    verify(cfg,spec,raw["schedules"],True,int(clock()))
    return dict(run=plan["run"],stop=plan["stop"],schedules=digest(raw["schedules"]),
                observed_at=raw["observed_at"])
