"""Read-only AWS evidence for the existing Mac controller.
Requires authenticated clients, an independently pinned transport and the
complete pre-window rule set. This does not start or stop infrastructure.
"""
from copy import deepcopy
from decimal import Decimal
from fresh_h45_provider import digest, inspect, verify
from fresh_h45_receipts import need
from payment_h4_live_readback import read_controls, check_closed


def check_storage(ec2, plan, spec, transport, transport_pin, phase):
    need(ec2.meta.region_name=="us-east-2" and digest(transport)==transport_pin
         and transport["account"]==spec["account"] and set(transport["seats"])==set(plan["seats"]))
    result=ec2.describe_instances(InstanceIds=spec["hosts"])
    owners=result["Reservations"]
    need(not result.get("NextToken") and all(r["OwnerId"]==spec["account"] for r in owners))
    rows=[i for r in owners for i in r["Instances"]]
    by_id={i["InstanceId"]:i for i in rows}
    need(len(rows)==len(by_id)==5 and set(by_id)==set(spec["hosts"]))
    expected={}
    for seat,binding in transport["seats"].items():
        host=binding["instance"]
        need(digest({"host":host})==plan["seats"][seat]["host"]
             and digest({"volume":binding["volume"]})==plan["seats"][seat]["volume"])
        for key,device in (("root_volume","/dev/sda1"),("volume","/dev/sdf")):
            volume=binding[key]
            need(volume not in expected)
            expected[volume]=(host,device)
        attached=by_id[host]["BlockDeviceMappings"]
        need(len(attached)==2 and all(m["Ebs"]["Status"]=="attached" and
             expected.get(m["Ebs"]["VolumeId"])==(host,m["DeviceName"]) for m in attached)
             and {m["Ebs"]["VolumeId"] for m in attached}=={binding["root_volume"],binding["volume"]})
    reply=ec2.describe_volumes(VolumeIds=sorted(expected))
    need(not reply.get("NextToken") and len(reply["Volumes"])==8 and
         {r["VolumeId"] for r in reply["Volumes"]}==set(expected))
    for row in reply["Volumes"]:
        host,device=expected[row["VolumeId"]]
        att,=row["Attachments"]
        need(row["State"]=="in-use" and att["State"]=="attached" and
             att["InstanceId"]==host and att["Device"]==device and
             (device!="/dev/sdf" or row["Encrypted"] is True))
    status={digest({"host":i}):r["State"]["Name"] for i,r in by_id.items()}
    need(set(status)==set(plan["stop"]["targets"]))
    for host,state in status.items():
        running=phase=="gateway-ready" or (phase=="validators-only" and host!=plan["gateway"]["host"])
        need(state==("running" if running else "stopped"))
    return status


def precondition(plan, spec, spec_pin, transport, transport_pin, phase,
                 ec2, scheduler, freetier, sts, clock):
    """Cross-check original AWS resources independently of the channel report."""
    inspect(plan)
    spec=deepcopy(spec)
    need(digest(spec)==spec_pin and phase in ("stopped","validators-only","gateway-ready","closed")
         and sts.get_caller_identity()["Account"]==spec["account"])
    account=freetier.get_account_plan_state()
    credit=account["accountPlanRemainingCredits"]
    need(account["accountId"]==spec["account"] and account["accountPlanType"]=="FREE"
         and account["accountPlanStatus"]=="ACTIVE" and credit["unit"]=="USD"
         and Decimal(str(credit["amount"]))>0
         and account["accountPlanExpirationDate"].timestamp()>plan["cleanup"]["at"])
    if phase=="closed":
        need(check_closed(ec2,spec,spec_pin,plan["baseline"],clock)=="five-stopped-and-baseline")
    else:
        controls=read_controls(scheduler,spec,spec_pin,clock)
        need(controls=={k:dict(plan[k],armed=True) for k in ("stop","cleanup")})
    states=check_storage(ec2,plan,spec,transport,transport_pin,phase)
    if phase!="closed":
        need(plan["approved_from"]<=int(clock())<plan["stop"]["at"])
    return states


def checked_observation(plan, phase, challenge, collect, clock, **clients):
    """collect must independently verify the host keys and private route."""
    start=int(clock())
    states=precondition(plan,phase=phase,clock=clock,**clients)
    record=verify(plan,collect(phase,challenge),challenge,phase,start,int(clock()))
    need({n:r["status"] for n,r in record["hosts"].items()}==states)
    return record
