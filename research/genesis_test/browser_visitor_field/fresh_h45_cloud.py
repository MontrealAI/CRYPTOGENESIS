"""Read-only provider worker for the authenticated Mac operator.

No writes, credential output, environment forwarding or signing. Feed the
result directly over a private pipe to the isolated controller. Provider
status is derived from live responses, never copied from a desired plan.
"""
import time
from decimal import Decimal
from hashlib import sha256
import json,re


def need(ok):
    if not ok:raise ValueError("provider observation rejected")


def digest(doc):
    return sha256(json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def collect(aws,config,expected,challenge,clock=time.time):
    need(digest(config)==expected and re.fullmatch("[a-f0-9]{64}",challenge))
    who=aws.client("sts",region_name="us-east-2").get_caller_identity()
    need(who["Account"]==config["account"] and digest({"operator":who["Arn"]})==config["operator"])
    free=aws.client("freetier",region_name="us-east-1").get_account_plan_state()
    c=free["accountPlanRemainingCredits"]
    end=int(free["accountPlanExpirationDate"].timestamp())
    need(free["accountId"]==who["Account"] and free["accountPlanType"]=="FREE"
         and free["accountPlanStatus"]=="ACTIVE" and c["unit"]=="USD"
         and Decimal(str(c["amount"]))>0 and end>config["expires"]>clock())
    ec=aws.client("ec2",region_name="us-east-2")
    ids=sorted(config["hosts"])
    need(len(ids)==len(set(ids))==5 and config["gateway"] in ids)
    response=ec.describe_instances(InstanceIds=ids)
    need(not response.get("NextToken") and all(r["OwnerId"]==who["Account"] for r in response["Reservations"]))
    rows=[i for r in response["Reservations"] for i in r["Instances"]]
    need(len(rows)==5 and sorted(i["InstanceId"] for i in rows)==ids)
    hosts={}
    for i in rows:
        ident=i["InstanceId"]
        need(not ec.describe_instance_attribute(InstanceId=ident,
             Attribute="disableApiStop")["DisableApiStop"]["Value"])
        devices={m["DeviceName"]:m["Ebs"]["VolumeId"] for m in i["BlockDeviceMappings"]
                 if m["Ebs"]["Status"]=="attached"}
        need(len(devices)==len(i["BlockDeviceMappings"]) and all(m["Ebs"]["DeleteOnTermination"] is False for m in i["BlockDeviceMappings"] if m["DeviceName"]=="/dev/sdf"))
        hosts[ident]=dict(state=i["State"]["Name"],devices=devices,
                          groups=sorted(x["GroupId"] for x in i["SecurityGroups"]),
                          private=i.get("PrivateIpAddress"),public=i.get("PublicIpAddress"))
    volumes=sorted(v for h in hosts.values() for v in h["devices"].values())
    need(len(volumes)==len(set(volumes))==9)
    reply=ec.describe_volumes(VolumeIds=volumes)
    need(not reply.get("NextToken") and sorted(v["VolumeId"] for v in reply["Volumes"])==volumes)
    for v in reply["Volumes"]:
        a,=v["Attachments"]
        need(a["State"]=="attached" and v["State"]=="in-use" and
             hosts[a["InstanceId"]]["devices"][a["Device"]]==v["VolumeId"] and
             v["Encrypted"] is True)
    for ident,host in hosts.items():
        need(host["groups"]==config["hosts"][ident]["groups"]
             and host["devices"]==config["hosts"][ident]["devices"])
    ep,=ec.describe_instance_connect_endpoints(InstanceConnectEndpointIds=[config["endpoint"]])["InstanceConnectEndpoints"]
    need(ep["InstanceConnectEndpointId"]==config["endpoint"] and ep["State"]=="create-complete"
         and ep["SecurityGroupIds"]==[config["endpoint_group"]])
    groups=sorted([config["endpoint_group"],config["gateway_group"]])
    need(hosts[config["gateway"]]["groups"]==[config["gateway_group"]])
    pages=ec.get_paginator("describe_security_group_rules").paginate(
        Filters=[dict(Name="group-id",Values=groups)])
    rules=sorted([r for page in pages for r in page["SecurityGroupRules"]],key=lambda r:r["SecurityGroupRuleId"])
    need(all(r["GroupOwnerId"]==who["Account"] and r["GroupId"] in groups for r in rules))
    scheduler=aws.client("scheduler",region_name="us-east-2")
    listed=scheduler.list_schedules(GroupName=config["schedule_group"])
    need(not listed.get("NextToken"))
    names=sorted(x["Name"] for x in listed["Schedules"])
    need(names==sorted(config["schedules"]))
    schedules=[]
    for name in names:
        item=scheduler.get_schedule(GroupName=config["schedule_group"],Name=name)
        for k in ("ResponseMetadata","CreationDate","LastModificationDate"):
            item.pop(k,None)
        need(not item.get("StartDate") and not item.get("EndDate"))
        schedules.append(item)
    return dict(observed_at=int(clock()),challenge=challenge,configuration=expected,hosts=hosts,
                rules=rules,schedules=schedules,free_until=end,operator=config["operator"])


def public_status(observation,config,config_pin,challenge,start,now):
    need(digest(config)==config_pin==observation["configuration"] and
         observation["challenge"]==challenge and start<=observation["observed_at"]<=now
         and observation["operator"]==config["operator"] and now<config["expires"]<observation["free_until"])
    need(set(config["hosts"])==set(observation["hosts"]) and
         all(config["hosts"][i]==dict(groups=h["groups"],devices=h["devices"])
             for i,h in observation["hosts"].items()))
    return {digest({"host":i}):h["state"] for i,h in observation["hosts"].items()}
