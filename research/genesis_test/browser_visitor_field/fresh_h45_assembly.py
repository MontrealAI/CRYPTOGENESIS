"""One-use wiring between authenticated field reports and commission.
No provider or owner observation is derived from the requested outcome.
"""
from cryptogenesis.codec import canonical
from fresh_h45_provider import SEATS,digest
from fresh_h45_receipts import need
from fresh_h45_link import fingerprint
from fresh_h45_locked_exchange import pack
from fresh_h45_settlement_page import assets
from fresh_h45_external import settlement_edge
from fresh_h45_operator import Operator
from fresh_h45_transport import validate_plan
from fresh_h45_binding import bind_active


def channels(*,plan,gates,preview_pins,rows,funded,ttl,backend,clock,operator,
             transport_decision,active_observation):
    used=False
    def inputs(new,decision,approved):
        nonlocal used
        need(not used and operator.plan==new and operator.authority==approved
             and set(preview_pins)==set(gates)==set(SEATS)
             and new==dict(plan,gateway_build=new['gateway_build'])
             and new['gateway_build']!=plan['gateway_build'])
        used=True
        _,barrier=bind_active(new,decision,approved,rows,int(clock()))
        barrier_pin=fingerprint(canonical(barrier)+b'\n')
        raw,pin=transport_decision(new)
        def observed(challenge):
            who,obs,route,gateway=active_observation(new,challenge)
            return who,obs,route,gateway,decision
        result={}
        for seat in SEATS:
            old=gates[seat]
            need(old['plan']==plan and old['seat']==seat)
            validate_plan(new,raw,pin,old['transport'],old['known_hosts'],int(clock()))
            result[seat]=dict(gate=dict(old,plan=new,decision=raw,decision_sha=pin),
                observed=observed,approved_pin=approved,rows=rows,ttl=ttl,funded=funded,
                backend=backend,clock=clock,expected_preview=preview_pins[seat],
                expected_barrier=barrier_pin,initial_transport=(plan,old['decision'],old['decision_sha']))
        return result
    return inputs


def assembly(*,plan,gates,preview_pins,funded,ttl,backend,clock,page,roster,archive,
             client,server,scope,scope_pin,provider,output,independent,observe,
             transport_decision,active_observation,connect):
    used=False
    def assemble(prior,rows,timers):
        nonlocal used
        need(not used and scope['run']==timers.s['run']==plan['run']
             and scope['controls_pin']==timers.s['controls_pin']
             and scope['baseline']==timers.s['baseline']
             and scope['addresses']==timers.s['addresses']
             and set(preview_pins)==set(SEATS))
        used=True
        authority=digest(prior)
        bind_active(plan,prior,authority,rows,int(clock()))
        _,packet_pin=pack(plan,prior,rows,page.raw,assets(page.output/'initial',page.raw),funded.get('prior_checkpoint'))
        op=Operator(plan=plan,prior=prior,authority=authority,rows=rows,scope=scope,
                    scope_pin=scope_pin,client=client,server=server,packet_pin=packet_pin,
                    provider=provider,closeout=timers,independent=independent,clock=clock)
        from fresh_h45_review_link import Desk
        if isinstance(transport_decision,Desk):
            op.review_renewal=transport_decision.evidence
        inputs=channels(plan=plan,gates=gates,preview_pins=dict(preview_pins),rows=rows,
            funded=funded,ttl=ttl,backend=backend,clock=clock,operator=op,
            transport_decision=transport_decision,active_observation=active_observation)
        control,publication,shutdown=connect(plan,authority,packet_pin)
        try:
            edge=settlement_edge(page,plan,publication,control,output,independent,shutdown)
            return dict(prior_pin=authority,prior_raw=page.raw,backend=backend,roster=roster,
                        stream=control,operator=op,edge=edge,observe=observe,inputs=inputs,
                        archive=archive,output=output)
        except BaseException:
            try:control.close()
            finally:
                try:publication.close()
                finally:shutdown()
            raise
    return assemble


def settle(*,route,timers,backups,backup_pin,claims,observed,expected,expected_pin,templates=None,guest=None,reservation=None,**kw):
    from fresh_h45_field_run import field
    from fresh_h45_route import bind
    from fresh_h45_link import binding
    from payment_boot_delivery import decode
    preview={}
    try:
        plan=kw['plan']
        scope=kw['scope']
        need(scope['run']==plan['run']==timers.s['run'] and digest(scope)==kw['scope_pin'])
        need(route['certificate']==kw['server'] and route['instance']==scope['cloud']['gateway']
             and route['readback']['public_ipv4']==scope['gateway_ip']
             and len(scope['addresses']) in (1,2) and route['phone']==(scope['addresses'][1] if len(scope['addresses'])==2 else None)
             and decode(route['mac_proof']['placement_raw'])['egress']==scope['addresses'][0])
        need(binding(plan['run'],kw['client'],kw['server'],plan['stop']['at'])==plan['owner_channel'])
        admitted=bind(funded=kw['funded'],manifest=kw['page'].raw,now=int(kw['clock']()),**route)
        need(admitted['plan']==plan)
        assemble=assembly(preview_pins=preview,**kw)
    except BaseException:
        timers.stop_and_reconcile(timers.s['run'])
        raise
    return field(reservation=reservation,templates=templates,guest=guest,timers=timers,backups=backups,backup_pin=backup_pin,claims=claims,
        observed=observed,expected=expected,expected_pin=expected_pin,assemble=assemble,
        preview_pins=preview,**{k:kw[k] for k in ('plan','gates','funded','ttl','clock')})
