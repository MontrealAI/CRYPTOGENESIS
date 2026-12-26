"""Derive a private desktop deployment from separately authenticated live
observations. No provider, network, shutdown, approval or signer operations.
"""
from copy import deepcopy
from fresh_h45_provider import digest,inspect,ACTION,SEATS,H3,GENESIS,RUNTIME
from fresh_h45_observer import hosts,bound_controls
from fresh_h45_firewall import exact_firewall
from fresh_h45_link import binding,need
from fresh_h45_receipts import scope as sponsor
from fresh_h45_delivery import SOURCE,BOOT
from fresh_h45_cloud import public_status
from fresh_h45_review import split_jobs
from fresh_h45_publication import pin


def compose(*,cfg,cfg_pin,baseline,baseline_pin,spec,spec_pin,backups,backup_pin,
            snapshot,challenge,start,now,run,approved_from,mac,keys,keys_pin,
            transport,transport_pin,expected,expected_pin,owner_source,client,server,
            funded,ttl):
    need(digest(cfg)==cfg_pin and digest(spec)==spec_pin and digest(transport)==transport_pin
         and digest(keys)==keys_pin and digest(baseline)==baseline_pin
         and digest(backups)==backup_pin and digest(expected)==expected_pin
         and pin(run) and pin(challenge) and pin(owner_source) and set(expected)==set(SEATS))
    need(cfg['schedules']==[] and cfg['account']==spec['account']
         and cfg['schedule_group']==spec['group'] and sorted(cfg['hosts'])==spec['hosts']
         and all(cfg[k]==transport[k] for k in ('account','operator','endpoint')))
    jobs=[spec['stop'],*spec['cleanup']]
    need(all(j['name'].startswith('h45-'+run[:12]+'-') for j in jobs
             ) and all(j['Name'].startswith('h45-'+run[:12]+'-') for j in backups))
    observed_cfg=dict(cfg,schedules=[j['name'] for j in jobs]+[b['Name'] for b in backups])
    public_status(snapshot,observed_cfg,digest(observed_cfg),challenge,start,now)
    live_hosts=hosts(snapshot['hosts'],keys)
    need(len(live_hosts)==5 and all(x['status']=='running' for x in live_hosts.values()))
    timers=bound_controls(split_jobs(spec,backups,snapshot['schedules'],True),spec,spec_pin,now)
    for t in timers.values():need(t.pop('armed') is True)
    stop=timers['stop']['at']
    need(approved_from<=start<=now<stop<=approved_from+1200
         and timers['cleanup']['at']+120<cfg['expires'])
    g,e=cfg['gateway_group'],cfg['endpoint_group']
    exact_firewall(snapshot['rules'],baseline,baseline_pin,spec,spec_pin,g,e,'mac',[mac])
    temporary=[v for v in snapshot['rules'] if v not in baseline]
    gateway=cfg['gateway']
    ip=snapshot['hosts'][gateway]['public']
    need(ip and snapshot['hosts'][gateway]['groups']==[g])
    seats={}
    for seat in SEATS:
        row=transport['seats'][seat]
        ident=row['instance']
        host=digest(dict(host=ident))
        observed=live_hosts[host]
        source=expected[seat]
        need(ident!=gateway and source['device']==observed['volume']==digest(dict(volume=row['volume']))
             and cfg['hosts'][ident]['devices']=={'/dev/sdf':row['volume'],'/dev/sda1':row['root_volume']}
             and source['tip']==H3 and source['state']==funded['head'].state_commitment()
             and source['stored_floor']==digest(funded['retained']))
        seats[seat]=dict(host=host,volume=source['device'],fingerprint=observed['fingerprint'],
                         binding=source['binding'],approval=source['approval_sha256'])
    gate=digest(dict(host=gateway))
    template=dict(schema='community-00001-private-fresh-h45-provider-plan/1',
        run=run,runtime=RUNTIME,genesis=GENESIS,floor=H3,bundle=SOURCE,bootstrap=BOOT,
        gateway_build='0'*64,owner_source=owner_source,seats=seats,
        gateway=dict(host=gate,fingerprint=live_hosts[gate]['fingerprint']),
        baseline=baseline_pin,approved_from=approved_from,expires=timers['cleanup']['at'],
        action=deepcopy(ACTION),sponsor_scope=digest(sponsor(funded,ttl)),
        owner_channel=binding(run,client,server,stop),
        phone_route=digest(dict(run=run,source=mac+'/32',port=443)),**timers)
    inspect(template)
    common=dict(run=run,addresses=[mac],baseline=baseline,baseline_pin=baseline_pin,
                controls=spec,controls_pin=spec_pin)
    scope=dict(common,cloud=cfg,gateway_ip=ip,keys=keys)
    closeout=dict(common,gateway=g,endpoint=e,temporary=temporary)
    return template,scope,closeout
