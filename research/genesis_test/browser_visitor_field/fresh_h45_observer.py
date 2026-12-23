"""Derive the private operator's observations from the authenticated AWS SDK.
Run inside the controller only. Never load a captured provider response from disk.
An early shutdown and complete scheduler retirement are distinct events.
"""
from fresh_h45_provider import inspect,verify,digest
from fresh_h45_cloud import collect,public_status
from fresh_h45_firewall import exact_firewall
from fresh_h45_schedule import request
from payment_provider_stop_readback import controls
from fresh_h45_receipts import need
from hashlib import sha256
from base64 import b64decode


def hosts(readback,keys):
    seen={}
    for ident,h in readback.items():
        k=b64decode(keys[ident],validate=True)
        need(len(k)==51 and k.startswith(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'))
        vol=h['devices'].get('/dev/sdf')
        seen[digest({'host':ident})]=dict(status=h['state'],fingerprint=sha256(k).hexdigest(),
                                         volume=digest({'volume':vol}) if vol else None)
    need(len(seen)==len(set(v['fingerprint'] for v in seen.values()))==5
         and set(keys)==set(readback))
    return seen


def bound_controls(rows,spec,pin,now):
    values=controls(spec,pin,rows,now)
    by_name={r['Name']:r for r in rows}
    for record in [spec['stop'],*spec['cleanup']]:
        actual=by_name[record['name']]
        need(all(actual.get(k)==v for k,v in request(spec,record).items()))
    return values


def observe(aws,plan,scope,pin,phase,challenge,clock):
    """scope binds the independent Mac inventory, SSH keys and route approvals.
    Closed requires schedules already retired. Never infer closure from a timeout.
    """
    start=int(clock())
    need(digest(scope)==pin and phase in ('gateway-ready','closed'))
    cfg=scope['cloud']
    spec=scope['controls']
    active=phase=='gateway-ready'
    need(cfg['account']==spec['account'] and cfg['schedule_group']==spec['group']
         and sorted(cfg['hosts'])==sorted(spec['hosts']) and cfg['expires']>plan['cleanup']['at']
         and digest({'host':cfg['gateway']})==plan['gateway']['host']
         and digest(spec)==scope['controls_pin'] and scope['run']==plan['run'])
    names=[s['name'] for s in [spec['stop'],*spec['cleanup']]]
    cfg=dict(cfg,schedules=names if active else [])
    from fresh_h45_sdk_pipe import Observer
    raw=(aws.read(cfg,digest(cfg),challenge,clock) if isinstance(aws,Observer) else
         collect(aws,cfg,digest(cfg),challenge,clock))
    now=int(clock())
    public_status(raw,cfg,digest(cfg),challenge,start,now)
    route=scope['addresses']
    need(len(route) in (1,2) and digest(dict(run=plan['run'],source=route[-1]+'/32',port=443))
         ==plan['phone_route'])
    fw=exact_firewall(raw['rules'],scope['baseline'],plan['baseline'],spec,scope['controls_pin'],
                      cfg['gateway_group'],cfg['endpoint_group'],('mac' if len(route)==1 else 'cellular') if active else 'closed',
                      route if active else ())
    if active:
        need(raw['hosts'][cfg['gateway']]['public']==scope['gateway_ip']
             and bool(scope['gateway_ip']) and fw['addresses']==len(route))
        timers=bound_controls(raw['schedules'],spec,scope['controls_pin'],now)
    else:
        need(not raw['schedules'] and not fw['temporary'])
        timers={k:dict(plan[k],armed=False) for k in ('stop','cleanup')}
    result=dict(phase=phase,challenge=raw['challenge'],observed_at=raw['observed_at'],
                plan_sha=inspect(plan)['plan_sha'],hosts=hosts(raw['hosts'],scope['keys']),
                temporary_rules=bool(fw['temporary']),gateway_private=active,
                baseline=digest(scope['baseline']),free_plan=True,budget_cad_cents=0,**timers)
    return verify(plan,result,challenge,phase,start,int(clock()))
