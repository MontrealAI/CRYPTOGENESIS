"""Join the operator's prebound window to the independent readback and role files.
No authority to start instances, grant ingress, alter targets or issue approvals.
"""
import time,json,sys,secrets,subprocess
from pathlib import Path
from fresh_h45_cloud import digest,collect
from fresh_h45_launch import checked
from fresh_h45_link import need,fingerprint as h
from fresh_h45_relay import encode,parse
from fresh_h45_schedule import request


def snapshot(aws,w,op_pin,expected):
    data=checked(w/'operator.json',op_pin)
    session=checked(w/'window.json',expected)
    cfg=dict(data['cfg'],expires=session['stop']+240)
    prefix='h45-'+session['run'][:12]+'-'
    sched=aws.client('scheduler',region_name='us-east-2')
    jobs=[prefix+n for n in ('stop','id-in','id-out','id-owner','in','out','owner')]
    active=dict(cfg,schedules=jobs)
    token=secrets.token_hex(32)
    start=int(time.time())
    raw=collect(aws,active,digest(active),token)
    need(digest(raw['rules'])==session['rules'] and raw['hosts'][cfg['gateway']]['public']==session['ip'])
    extra=session['extra']
    base=[r for r in raw['rules'] if r['SecurityGroupRuleId'] not in extra.values()]
    need(digest(base)==session['baseline'] and set(extra)=={'in','out','owner'})
    stop=session['stop']
    spec=dict(account=cfg['account'],group=cfg['schedule_group'],role=session['role'],
        hosts=sorted(cfg['hosts']),stop=dict(name=jobs[0],at=stop),cleanup=[])
    for label in ('in','out','owner'):
        out=label=='out'
        spec['cleanup'].append(dict(name=prefix+'id-'+label,at=stop,rule=extra[label],
            group=cfg['endpoint_group' if out else 'gateway_group'],
            action='revokeSecurityGroupEgress' if out else 'revokeSecurityGroupIngress'))
    backups=[{k:j[k] for k in ('Name','GroupName','ScheduleExpression','ScheduleExpressionTimezone',
        'State','ActionAfterCompletion','FlexibleTimeWindow','Target')} for j in raw['schedules'] if j['Name'] in jobs[4:]]
    backups.sort(key=lambda b:b['Name'])
    need(digest(backups)==session['fallbacks'])
    for r in [spec['stop'],*spec['cleanup']]:
        wanted=request(spec,r)
        actual,=[a for a in raw['schedules'] if a['Name']==r['name']]
        need(all(actual.get(k)==v for k,v in wanted.items()))
    live=dict(cfg=cfg,cfg_pin=digest(cfg),baseline=base,baseline_pin=session['baseline'],
          spec=spec,spec_pin=digest(spec),backups=backups,backup_pin=session['fallbacks'],
          snapshot=raw,challenge=token,start=start,now=int(time.time()),run=session['run'],
          approved_from=session['start'],mac=session['mac'],keys=data['keys'],keys_pin=digest(data['keys']),
          transport=data['transport'],transport_pin=digest(data['transport']),owner_source=session['owner'],
          client=session['client'],ttl=1)
    return live


def render(w,data,session):
    from fresh_h45_window import original,GENESIS,Page
    paths=data['paths']
    inputs,floor=original(paths,data['transport'])
    if 'checkpoint' in data:
        from fresh_h45_checkpoint import advance
        inputs,floor=advance(inputs,floor,data['checkpoint'])
    recipe=dict(walletFloor=floor,readerPins=inputs['archive']['prior']['readerPins'],
        genesisSha256=GENESIS,sponsorTTLBlocks=1,room=data['room'],recipient='alice')
    d=w/'independent'
    d.mkdir(mode=0o700)
    page=Page(Path(paths['source']),Path(paths['inputs']),d,
            dict(recipe,origin='https://'+session['ip']),inputs['funded']['grant_account'],session['stop'])
    return recipe,page


def join(w,op_pin,window_pin,live_pin,build_pin,recipe_pin,mac_pin):
    from fresh_h45_window import original,H3
    from fresh_h45_records import prepare
    from fresh_h45_measure import measure
    data=checked(w/'operator.json',op_pin)
    session=checked(w/'window.json',window_pin)
    live=checked(w/'snapshot.json',live_pin)
    need(0<=time.time()-live['now']<60)
    obj=parse((w/'observed.json').read_bytes())
    observed=obj['readback']
    verdict=checked(w/'verdict.json',mac_pin)
    pairs=dict(placement=obj['placement'],observer=observed,verdict=verdict)
    proof={k+s:(encode(v) if s=='_raw' else h(encode(v))) for k,v in pairs.items() for s in ('_raw','_pin')}
    paths=data['paths']
    inputs,floor=original(paths,data['transport'])
    if 'checkpoint' in data:
        from fresh_h45_checkpoint import advance
        inputs,floor=advance(inputs,floor,data['checkpoint'])
    leaf=observed['loopback']['peer_sha256']
    live.update(expected_pin=inputs['expected_pin'],server=leaf)
    token=secrets.token_hex(32)
    preliminary=dict(gateway=dict(host=observed['gateway'],fingerprint=h(__import__('base64').b64decode(
        data['keys'][data['gateway']['instance']]))),run=live['run'],approved_from=live['approved_from'],
        gateway_build=build_pin,stop=dict(at=session['stop']))
    from types import SimpleNamespace
    d=w/'independent'
    p=SimpleNamespace(raw=(d/'initial/build.json').read_bytes(),output=d)
    need(h(p.raw)==build_pin and verdict['result']['qualified'] is True)
    from payment_h4_mac_route import require_same_window_mac_verdict
    require_same_window_mac_verdict(**proof,expected_run=live['run'],expected_ipv4=session['ip'],
        expected_certificate=leaf,earliest=session['start'],now=int(time.time()))
    src=Path(paths['source'])/'fresh_h45_measure.py'
    def armed():
        # Re-read the provider controls before and after each inert preview operation.
        cfg=data['gateway']
        for j in [live['spec']['stop'],*live['spec']['cleanup']]:
            wanted=request(live['spec'],j)
            actual=json.loads(subprocess.check_output([cfg['aws'],'--region','us-east-2','--output','json',
                '--no-cli-pager','scheduler','get-schedule','--name',j['name'],'--group-name',
                live['spec']['group']],timeout=10))
            need(all(actual.get(k)==v for k,v in wanted.items()))
        return time.time()<session['stop']-90
    measured=measure(data['gateway'],digest(data['gateway']),preliminary,p,src,data['pins'][src.name],
                     armed,token,leaf=leaf,stage=not (w/'preview').exists())
    rb=dict(challenge=token,observed_at=int(time.time()),instance=data['gateway']['instance'],
        public_ipv4=session['ip'],origin='https://'+session['ip'],certificate=obj['cert'],build=measured,
        challenge_route_removed=observed['acme_removed'],owner_only=observed['rule']['only_route'],
        grant_path_closed=True,certified_floor=H3)
    records,_,_=prepare(checkpoint=data.get('checkpoint'),resume=data.get('resume'),folder=w,inputs=inputs,floor=floor,live=live,mac_proof=proof,readback=rb,
        challenge=token,earliest=session['start'],room=data['room'],paths=paths,gateway_cfg=data['gateway'],
        gateway_pin=digest(data['gateway']),access=data['access'],source_pins=data['pins'],guest_pin=data['guest_pin'],
        independent_build=build_pin,independent_recipe=recipe_pin,independent_mac=mac_pin)
    return [p for _,p in records]
