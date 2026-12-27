"""One attended controller. All network observations come from the authenticated
provider, pinned gateway and independently operated Ubuntu/browser consoles.
No server startup, signing, private access code, or automatic retry here.
"""
import time,select,sys
from fresh_h45_assembly import settle
from fresh_h45_attestation import Controller,STEPS
from fresh_h45_gateway_connection import Gateway,Install
from fresh_h45_guest_entry import MODULES,digest as module_digest
from fresh_h45_link import need,fingerprint
from fresh_h45_observer import observe
from fresh_h45_provider import digest,SEATS,H3
from fresh_h45_transport import validate_plan,ready_route


def prompt(kind,run,stop,challenge):
    need(sys.stdin.isatty() and sys.stdout.isatty() and time.time()<stop)
    print('Independent',kind,'digest for',run[:12],flush=True)
    need(select.select([sys.stdin],[],[],max(0,stop-time.time()))[0])
    value=sys.stdin.readline(66)
    need(len(value)==65 and value.endswith('\n') and time.time()<stop)
    return value[:-1]


def phase(desk):
    # A new browser request or payment must already be independently observed
    # before the corresponding seat markers. The last HTTPS digest belongs to
    # the actual published parent, never a projected tip.
    index=desk.cursor
    need(index in (-1,2,4,7))
    mode={-1:'preview',2:'locked',4:'registration',7:'payment'}[index]
    if index<4:return (mode,None,None)
    parent='https-3' if index==4 else 'https-4'
    return (mode,desk.observed[parent],desk.observed['grant' if index==4 else 'payment'])


def execute(*,timers,scope,scope_pin,plan,provider,route,transport,known_hosts,
            source,pins,gateway_cfg,gateway_pin,unit_args,access,gate_inputs,
            transport_decision,notice,read_browser=prompt,read_owner=prompt,
            **inputs):
    """Use within the outer protected window. read_route must obtain fresh
    challenge-bound evidence, including exclusion of any further grant, for
    the exact phase. Never use a cached readiness result as the response.
    """
    run=timers.s['run']
    try:
        clock=time.time
        cloud=scope['cloud']
        need(digest(scope)==scope_pin and plan['run']==run==scope['run']
             and len(scope['addresses'])==1 and route['phone'] is None
             and gateway_cfg['instance']==cloud['gateway']
             and digest(gateway_cfg)==gateway_pin and unit_args['cellular'] is None
             and unit_args['mac']==scope['addresses'][0] and unit_args['run']==run
             and unit_args['server']==inputs['server']==route['certificate']
             and unit_args['client']==inputs['client']
             and all(transport[k]==gateway_cfg[k]==cloud[k] for k in ('account','operator'))
             and transport['identity']==gateway_cfg['identity']
             and transport['endpoint']==gateway_cfg['endpoint'])
        def guarded_notice(raw,tag):
            from fresh_h45_session import require_room
            need(unit_args['expires']==plan['stop']['at']-10)
            require_room(plan['stop']['at'],clock,'renew')
            notice(raw,tag)
        desk=Controller(plan,scope['gateway_ip'],inputs['client'],inputs['server'],
                        inputs['ttl'],clock,guarded_notice,read_owner,read_browser)
        reader=Route(gateway_cfg,gateway_pin,plan,inputs['page'],inputs['output'],source,
                     pins,unit_args['edge_sha'],route,timers)
        def live():
            return timers.live()=={k:dict(plan[k],armed=True) for k in ('stop','cleanup')}
        def observation(actual,token):
            start=int(clock())
            mode,parent,ident=phase(desk)
            need((actual==plan)==(mode=='preview') and live())
            evidence=reader.read(mode,token,parent,ident)
            need(evidence['run']==run and evidence['mode']==mode and evidence['parent']==parent
                 and evidence['id']==ident and evidence['leaf']==inputs['server']
                 and evidence['route']['public_ipv4']==scope['gateway_ip']
                 and evidence['route']['certified_floor']==H3)
            who=evidence['identity']
            need(who['Account']==cloud['account'] and digest({'operator':who['Arn']})==cloud['operator'])
            obs=observe(provider,actual,scope,scope_pin,'gateway-ready',token,clock)
            ready_route(actual,evidence['route'],cloud['gateway'],token,start,int(clock()))
            return who,obs,evidence['route'],cloud['gateway']
        decision,authority=transport_decision(plan)
        validate_plan(plan,decision,authority,transport,known_hosts,int(clock()))
        need(set(gate_inputs)=={'proof_bytes','proof_manifest_sha','seat_index_bytes','seat_index_sha'})
        gates={s:dict(plan=plan,transport=transport,known_hosts=known_hosts,seat=s,
                      decision=decision,decision_sha=authority,**gate_inputs) for s in SEATS}
        install=Install(gateway_cfg,gateway_pin,source,pins,inputs['page'],unit_args['edge'],access,live)
        modules=module_digest({'fresh_h45_'+m+'.py':pins['fresh_h45_'+m+'.py'] for m in MODULES})
        connect=Gateway(gateway_cfg,gateway_pin,unit_args,pins['fresh_h45_guest_entry.py'],
                        modules,install,live,desk.announce)
        kwargs=dict(route=route,timers=timers,scope=scope,scope_pin=scope_pin,plan=plan,
            provider=provider,gates=gates,observed=lambda token:observation(plan,token),
            active_observation=observation,clock=clock,transport_decision=transport_decision,
            independent=desk.independent,observe=desk.observe,connect=connect,**inputs)
        import inspect
        inspect.signature(settle).bind(**kwargs)
    except BaseException:
        timers.stop_and_reconcile(run)
        raise
    result=settle(**kwargs)
    need(desk.cursor==len(STEPS) and desk.observed['receipt-verified']==result['payment']['id']
         and all(result[k]['supply']==10000 and result[k]['height']==n
                 for k,n in [('registration',4),('payment',5)]))
    return result


def guest_probe(argv, mode, stop, clock=time.time):
    """Never forward argv, subprocess exceptions, raw output or traceback text."""
    import re,subprocess
    need(mode in ("locked","registration","payment"))
    start=clock()
    left=stop-10-start
    if not left>0:
        raise TimeoutError("H45 guest service deadline")
    try:
        result=subprocess.run(argv,timeout=min(30,left),stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    except (OSError,subprocess.TimeoutExpired):
        result=None
    if result is None:
        raise RuntimeError("H45 "+mode+" guest transport unavailable or timed out")
    elapsed=clock()-start
    if not 0<=elapsed<left:
        raise TimeoutError("H45 guest result outside service window")
    if result.returncode:
        lines=re.findall(rb'(?m)^  File "<string>", line ([1-9][0-9]{0,3})[ ,]',result.stderr[-8192:])
        line=int(lines[-1]) if lines else 0
        raise RuntimeError(f"H45 {mode} guest rc={result.returncode} line={line} elapsed_ms={int(elapsed*1000)}")
    return result.stdout


class Route:
    """Read-only. Bind the live gateway tree and sole mailbox to the independent
    same-window certificate, browser observations and locally published proof.
    """
    def __init__(self,cfg,cfg_pin,plan,page,output,source,pins,edge_sha,route,timers):
        self.cfg,self.cfg_pin,self.plan=cfg,cfg_pin,plan
        self.page,self.output,self.source,self.pins=page,output,source,pins
        self.edge_sha,self.route,self.timers=edge_sha,route,timers
        self.first=None

    def read(self,mode,token,parent,ident):
        import json,shlex,subprocess
        from fresh_h45_measure import measure
        from fresh_h45_gateway_connection import transport
        from fresh_h45_instance_connect import refresh
        from fresh_h45_relay import parse
        from fresh_h45_publication import pin
        def armed():
            return self.timers.live()=={k:dict(self.plan[k],armed=True) for k in ('stop','cleanup')}
        cfg,plan=self.cfg,self.plan
        run,stop=plan['run'],plan['stop']['at']
        need(digest(cfg)==self.cfg_pin and pin(token) and armed())
        aws=[cfg['aws'],'--region','us-east-2','--no-cli-pager','--output','json']
        who=json.loads(subprocess.check_output(aws+['sts','get-caller-identity'],timeout=10))
        need(who['Account']==cfg['account'] and digest({'operator':who['Arn']})==cfg['operator'])
        leaf=self.route['certificate']
        if mode=='preview':
            name='fresh_h45_measure.py'
            build=measure(cfg,self.cfg_pin,plan,self.page,self.source/name,self.pins[name],armed,token,leaf=leaf)
            need(ident is None and parent is None)
        else:
            name='fresh_h45_phase_read.py'
            script=(self.source/name).read_bytes()
            need(fingerprint(script)==self.pins[name])
            cmd=shlex.join(['sudo','-n','--','/usr/bin/python3','-ISB','-c',script.decode(),
                            run,token,mode,str(stop)])
            argv=transport(cfg,plan,cmd,stop-int(time.time()))
            refresh(cfg,plan)
            raw=guest_probe(argv,mode,stop)
            need(len(raw)<4096 and raw.endswith(b'\n'))
            proof=parse(raw[:-1])
            build=fingerprint((self.page.output/'renewed/build.json').read_bytes())
            height=4 if mode=='payment' else 3
            snapshot=fingerprint((self.output/f'proof-{height}'/'SHA256SUMS').read_bytes())
            if mode=='locked':
                need(parent is None and ident is None and self.first is None)
                ids={}
            elif mode=='registration':
                need(pin(ident) and pin(parent) and self.first in (None,ident))
                ids={'grant':ident}
            else:
                need(mode=='payment' and pin(self.first) and pin(ident) and pin(parent))
                ids={'grant':self.first,'payment':ident}
            need(proof==dict(run=run,challenge=token,mode=mode,build=build,snapshot=snapshot,
                             ids=ids,edge=self.edge_sha,leaf=leaf,floor=H3))
            if mode=='registration':self.first=ident
        # The original independent CA/IPv4 readback is immutable. Its
        # observation time is never used as the time of a new guest response.
        original=self.route['readback']
        need(armed() and original['instance']==cfg['instance'] and original['owner_only'] is True
             and original['challenge_route_removed'] is True and time.time()<stop)
        # Grant exclusion follows from the inactive listener, locked supervisor
        # or occupied exclusive grant slot. No prior grant flag is reused.
        closed=mode=='preview' or (mode=='locked' and not ids) or 'grant' in ids
        evidence=dict(challenge=token,build=build,observed_at=int(time.time()),
            grant_path_closed=closed,certified_floor=H3,instance=cfg['instance'],
            certificate=original['certificate'],public_ipv4=original['public_ipv4'],
            origin=original['origin'],owner_only=original['owner_only'],
            challenge_route_removed=original['challenge_route_removed'])
        return dict(run=run,mode=mode,parent=parent,id=ident,leaf=leaf,route=evidence,identity=who)
