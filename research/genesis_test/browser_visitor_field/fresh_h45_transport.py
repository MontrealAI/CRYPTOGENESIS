"""Pinned inactive H45 delivery. No validator startup or grant activation.
Use only after a separate provider and private TLS readback. The transport
decision is distinct from the final four-report owner decision.
"""
import re
from pathlib import Path, PurePosixPath
from types import ModuleType
from cryptogenesis.codec import canonical
import fresh_h45_provider as provider
import payment_boot_delivery as wire
from fresh_h45_delivery import derive, SOURCE, BOOT
from payment_h4_controller import (need,shape,pin,rid,path,h,trusted_host_keys,
                                   ready_route,_claim,_pinned_ssh)
from fresh_h45_schedule import read_exact
from fresh_h45_firewall import exact_firewall


def validate_plan(plan, decision_raw, decision_sha, transport, known_hosts, now):
    """The pinned decision must be independently acquired, never generated here."""
    plan_sha=provider.inspect(plan)['plan_sha']
    need(plan['bundle']==SOURCE and plan['bootstrap']==BOOT,
         'wrong inactive archive or bootstrap in provider plan')
    need(pin(decision_sha) and h(decision_raw)==decision_sha,'unauthenticated H45 decision bytes')
    decision=shape(wire.decode(decision_raw),'schema plan run transport action approved_from expires')
    need(decision['schema']=='community-00001-private-h45-inactive-controller-decision/1'
         and decision['plan']==plan_sha and decision['run']==plan['run']
         and decision['transport']==provider.digest(transport)
         and canonical(decision['action'])==canonical(provider.ACTION)
         and decision['approved_from']==plan['approved_from'] and decision['expires']==plan['expires']
         and type(now) is int and decision['approved_from']<=now<plan['stop']['at'],
         'wrong, expired or not-yet-current H45 authority')
    shape(transport,'account operator endpoint aws known_hosts identity known_hosts_sha seats')
    need(type(transport['account']) is str and re.fullmatch('[0-9]{12}',transport['account'])
         and pin(transport['operator']) and rid('eice',transport['endpoint'])
         and all(path(transport[k]) for k in ('aws','known_hosts','identity'))
         and PurePosixPath(transport['aws']).name=='aws'
         and transport['known_hosts']!=transport['identity']
         and pin(transport['known_hosts_sha']) and h(known_hosts)==transport['known_hosts_sha'],
         'unbound private Mac transport')
    shape(transport['seats'],' '.join(sorted(provider.SEATS)))
    for n,row in transport['seats'].items():
        shape(row,'instance volume root_volume node')
        p=plan['seats'][n]
        need(rid('i',row['instance']) and rid('vol',row['volume']) and rid('vol',row['root_volume'])
             and row['volume']!=row['root_volume']
             and isinstance(row['node'],str) and re.fullmatch('/dev/nvme[0-9]+n[0-9]+',row['node'])
             and provider.digest({'host':row['instance']})==p['host']
             and provider.digest({'volume':row['volume']})==p['volume'],
             'transport endpoint is outside the four original seats')
    root={x['root_volume'] for x in transport['seats'].values()}
    need(len(root)==4 and not root.intersection(x['volume'] for x in transport['seats'].values()),
         'original boot and state volume fences overlap')
    trusted_host_keys(known_hosts,plan['seats'])
    need(plan["gateway_build"]!="0"*64 and decision_raw==canonical(decision)
         and type(decision["approved_from"]) is type(decision["expires"]) is int,
         "unbound gateway or ambiguous decision")
    return plan_sha


def checked_rules(ec2,scheduler,plan,spec,spec_pin,baseline,groups,addresses,clock):
    need(ec2.meta.region_name=="us-east-2" and len(groups)==2 and len(addresses) in (1,2),
         "wrong private deployment")
    controls=read_exact(scheduler,spec,spec_pin,clock)
    need(controls=={k:dict(plan[k],armed=True) for k in ("stop","cleanup")}
         and provider.digest(dict(run=plan["run"],source=addresses[-1]+"/32",port=443))
         ==plan["phone_route"],"wrong run or cellular address")
    pages=ec2.get_paginator("describe_security_group_rules").paginate(
        Filters=[dict(Name="group-id",Values=sorted(groups))])
    rows=[r for page in pages for r in page["SecurityGroupRules"]]
    return exact_firewall(rows,baseline,plan["baseline"],spec,spec_pin,*groups,"mac" if len(addresses)==1 else "cellular",addresses)


def prepare(plan,decision,decision_sha,transport,known_hosts,who,seat,observation,
            route,gateway,challenge,earliest,now,templates,guest):
    scope=validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    need(seat in provider.SEATS and who["Account"]==transport["account"]
         and re.fullmatch(r"arn:aws:(?:sts|iam)::"+transport["account"]+r":[A-Za-z0-9+=,.@_/-]+",who["Arn"])
         and provider.digest({"operator":who["Arn"]})==transport["operator"],"operator mismatch")
    provider.verify(plan,observation,challenge,"gateway-ready",earliest,now)
    ready_route(plan,route,gateway,challenge,earliest,now)
    receipt=canonical(observation)
    binding=transport["seats"][seat]
    case=dict(schema="community-00001-h45-inactive-seat-stage/1",seat=seat,run=plan["run"],
              decision=decision_sha,provider_plan=scope,stop_readback=h(receipt),
              expires=plan["stop"]["at"],**{k:binding[k] for k in ("node","volume","root_volume")})
    raw=canonical(case)+b"\n"
    stage,code=derive(templates["payment_boot_source_stage.py"],templates["payment_boot_delivery.py"])
    adapter=ModuleType("inactive_h45_delivery")
    exec(code,adapter.__dict__)
    files={"payment_boot_source_stage.py":stage,"pending_boot_installer.py":templates["pending_boot_installer.py"],
           "seat-case.json":raw,"stop-receipt.json":receipt}
    need(len(guest)==34 and all(k=="payment_guest_bootstrap.py" or k.startswith("sources/") for k in guest),
         "invalid source inventory")
    files.update({"bundle/"+k:v for k,v in guest.items()})
    data=adapter.make_archive(files,h(raw),plan["run"],seat)
    command=adapter.fixed_remote_command(data,h(raw),plan["run"],seat,h(data))
    return _pinned_ssh(transport,plan,seat,command,now),data


def claim_delivery(directory,*,clock,read_live,plan,transport,decision,decision_sha,seat,
                   templates,guest,known_hosts):
    """read_live must use checked_observation and checked_rules on the current connection."""
    from secrets import token_hex
    challenge=token_hex(32)
    start=int(clock())
    need(Path(transport["known_hosts"]).read_bytes()==known_hosts,"host pins changed")
    who,observation,route,gateway=read_live(challenge)
    argv,data=prepare(plan,decision,decision_sha,transport,known_hosts,who,seat,observation,
                      route,gateway,challenge,start,int(clock()),templates,guest)
    need(int(clock())<plan["stop"]["at"],"window closed")
    _claim(directory,dict(plan=plan,seat=seat,decision_sha=decision_sha),"fresh-source",h(data))
    return argv,data
