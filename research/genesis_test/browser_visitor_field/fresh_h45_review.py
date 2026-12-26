"""Separate Mac operator review of the existing one-wallet mandate.

Run in a separate authenticated operator process. The desk supplies no
approval pins. The issuer uses its own measured inputs, live SDK observations
and separate owner evidence. No AWS writes, wallet access, or signing.
"""
from copy import deepcopy
from secrets import token_hex
from cryptogenesis.codec import canonical
from fresh_h45_provider import ACTION,SEATS,digest,inspect,verify
from fresh_h45_cloud import public_status,collect
from fresh_h45_observer import hosts,bound_controls
from fresh_h45_firewall import exact_firewall
from fresh_h45_link import binding,need,fingerprint
from fresh_h45_transport import validate_plan
from fresh_h45_route import bind
from fresh_h45_rebind import transition
from fresh_h45_reconstruct import rebuild
from fresh_h45_receipts import scope as bank
from fresh_h45_sdk_pipe import Observer
from fresh_h45_publication import pin


def split_jobs(spec,backups,rows,initial):
    names=[spec['stop']['name']]+[r['name'] for r in spec['cleanup']]
    expected={r['Name']:r for r in backups}
    need(len(names)==len(set(names))==4 and len(expected)==len(backups)>0
         and not set(names)&set(expected))
    by_name={r['Name']:r for r in rows}
    need(len(by_name)==len(rows) and set(by_name)==set(names)|(set(expected) if initial else set()))
    if initial:
        for name,j in expected.items():
            actual=by_name[name]
            t=j['Target']
            need(j['GroupName']==spec['group'] and j['State']=='ENABLED'
                 and t['RoleArn']==spec['role'] and t['Arn'] in {
                    'arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupIngress',
                    'arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupEgress'}
                 and not actual.get('StartDate') and not actual.get('EndDate')
                 and all(actual.get(k)==v for k,v in j.items()))
    return [by_name[n] for n in names]


def live(provider,s,plan,backups,initial,clock):
    spec=s['controls']
    cfg=s['cloud']
    names=[spec['stop']['name']]+[r['name'] for r in spec['cleanup']]
    if initial:names.extend(j['Name'] for j in backups)
    cfg=dict(cfg,schedules=names)
    token=token_hex(32)
    start=int(clock())
    need(cfg['account']==spec['account'] and cfg['schedule_group']==spec['group']
         and sorted(cfg['hosts'])==sorted(spec['hosts']) and cfg['expires']>plan['cleanup']['at']
         and digest({'host':cfg['gateway']})==plan['gateway']['host']
         and digest(spec)==s['controls_pin'] and s['run']==plan['run'])
    raw=(provider.read(cfg,digest(cfg),token,clock) if isinstance(provider,Observer)
         else collect(provider,cfg,digest(cfg),token,clock))
    now=int(clock())
    public_status(raw,cfg,digest(cfg),token,start,now)
    jobs=split_jobs(spec,backups,raw['schedules'],initial)
    controls=bound_controls(jobs,spec,s['controls_pin'],now)
    need(raw['hosts'][cfg['gateway']]['public']==s['gateway_ip'] and len(s['addresses'])==1
         and digest(dict(run=plan['run'],source=s['addresses'][0]+'/32',port=443))==plan['phone_route'])
    fw=exact_firewall(raw['rules'],s['baseline'],plan['baseline'],spec,s['controls_pin'],
                      cfg['gateway_group'],cfg['endpoint_group'],'mac',s['addresses'])
    need(fw['temporary']==3 and fw['addresses']==1)
    result=dict(phase='gateway-ready',challenge=raw['challenge'],observed_at=raw['observed_at'],
        plan_sha=inspect(plan)['plan_sha'],hosts=hosts(raw['hosts'],s['keys']),
        temporary_rules=True,gateway_private=True,baseline=digest(s['baseline']),
        free_plan=True,budget_cad_cents=0,**controls)
    return verify(plan,result,token,'gateway-ready',start,int(clock()))


class Review:
    def __init__(self,*,provider,clock,scope,transport,known,backups,pins,client,server):
        # pins are supplied by the trusted operator independently of the desk.
        need(pins['scope']==digest(scope) and pins['transport']==digest(transport)
             and pins['backups']==digest(backups) and pins['client']==client
             and pins['server']==server and pins['known']==fingerprint(known)
             and all(pin(v) for v in pins.values()))
        self.provider,self.clock=provider,clock
        self.scope,self.transport,self.backups,self.pins=deepcopy((scope,transport,backups,pins))
        self.known=known
        self.state='initial'

    def initial(self,funded,route,manifest,assets,expected):
        need(self.state=='initial')
        self.state='hold'
        now=int(self.clock())
        p=self.pins
        need(route['phone'] is None and route['certificate']==p['server']
             and route['template_pin']==p['template'] and route['recipe_pin']==p['recipe']
             and route['mac_proof']['verdict_pin']==p['mac']
             and route['reproduced_pin']==p['build']==fingerprint(manifest)
             and digest(expected)==p['expected'] and set(expected)==set(SEATS))
        plan=bind(funded=funded,manifest=manifest,now=now,**route)['plan']
        stop=plan['stop']['at']
        need(plan['approved_from']<=now<stop<=plan['approved_from']+1200
             and plan['owner_source']==p['owner'] and plan['run']==self.scope['run']
             and plan['owner_channel']==binding(plan['run'],p['client'],p['server'],stop)
             and plan['sponsor_scope']==digest(bank(funded,route['recipe']['sponsorTTLBlocks']))
             and self.scope['gateway_ip']==route['readback']['public_ipv4'])
        from fresh_h45_relay import parse
        doc=parse(manifest)
        need({k:fingerprint(v) for k,v in assets.items()}==doc['files']
             and doc['profile']['walletFloor']['head']==digest(funded['retained']))
        cloud=self.scope['cloud']
        need(all(cloud[k]==self.transport[k] for k in ('account','operator','endpoint')))
        for seat in SEATS:
            row=self.transport['seats'][seat]
            need(cloud['hosts'][row['instance']]['devices']=={'/dev/sda1':row['root_volume'],'/dev/sdf':row['volume']}
                 and expected[seat]['binding']==plan['seats'][seat]['binding']
                 and expected[seat]['approval_sha256']==plan['seats'][seat]['approval']
                 and expected[seat]['device']==plan['seats'][seat]['volume'])
        self.plan,self.assets,self.manifest,self.funded=deepcopy(plan),dict(assets),manifest,funded
        value=self._record(plan,True)
        self.state='renewed'
        return value

    def renewed(self,prior,prior_pin,rows,renewed,backend,hosted,owner_pin):
        need(self.state=='renewed')
        self.state='hold'
        reconstructed=rebuild(self.manifest,self.plan,self.assets,digest(self.funded['retained']),digest(renewed))
        plan,decision=transition(self.funded,self.plan,prior,prior_pin,rows,self.manifest,
                                 renewed,backend,hosted,reconstructed,int(self.clock()))
        need(digest(decision)==owner_pin and plan==dict(self.plan,gateway_build=fingerprint(reconstructed)))
        value=self._record(plan,False)
        self.state='done'
        return value

    def _record(self,plan,initial):
        live(self.provider,self.scope,plan,self.backups,initial,self.clock)
        raw=canonical(dict(schema='community-00001-private-h45-inactive-controller-decision/1',
             plan=inspect(plan)['plan_sha'],run=plan['run'],transport=self.pins['transport'],
             action=ACTION,approved_from=plan['approved_from'],expires=plan['expires']))
        validate_plan(plan,raw,fingerprint(raw),self.transport,self.known,int(self.clock()))
        return raw,fingerprint(raw)
