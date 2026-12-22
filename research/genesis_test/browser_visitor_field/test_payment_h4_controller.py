"""Disposable H4 transport and HTTPS controller cases. No sockets/AWS."""
import base64
from copy import deepcopy
from pathlib import Path
import tarfile
import tempfile

import payment_boot_delivery as wire
import payment_h4_controller as controller
import payment_provider_gate as provider
from cryptogenesis.codec import canonical


def run(archive, installer, guard, preview_fixture=None):
    files={}
    with tarfile.open(archive,mode='r:gz') as tc:
        for member in tc:
            if member.isfile():
                files['bundle/'+member.name]=tc.extractfile(member).read()
    files['payment_boot_source_stage.py']=installer if type(installer) is bytes else Path(installer).read_bytes()
    files['pending_boot_installer.py']=guard if type(guard) is bytes else Path(guard).read_bytes()
    ids={}; seats={}; lines=[]
    reviewed = wire.decode(preview_fixture[3])['seats'] if preview_fixture else None
    for j,n in enumerate(provider.SEATS):
        ids[n]=dict(instance='i-'+f'{j+1:017x}',volume='vol-'+f'{j+11:017x}',
                    root_volume='vol-'+f'{j+21:017x}',node='/dev/nvme1n1')
        key=b'\0\0\0\x0bssh-ed25519\0\0\0\x20'+bytes([j])*32
        lines.append('community-00001-'+n+' ssh-ed25519 '+base64.b64encode(key).decode())
        seats[n]=dict(host=provider.digest({'host':ids[n]['instance']}),
                      volume=provider.digest({'volume':ids[n]['volume']}),fingerprint=wire.h(key),
                      binding=reviewed[n]['binding'] if reviewed else wire.h(('binding'+n).encode()),
                      approval=reviewed[n]['expected_existing_approval_sha256'] if reviewed else wire.h(('approval'+n).encode()))
    kh=('\n'.join(lines)+'\n').encode()
    gw='i-'+'f'*17
    gw_hash=provider.digest({'host':gw})
    hostset=[r['host'] for r in seats.values()]+[gw_hash]
    plan=dict(schema='community-00001-private-h4-provider-plan/1',run='1'*64,
              runtime=provider.RUNTIME,genesis=provider.GENESIS,floor=provider.H3,
              bundle=controller.SOURCE_ARCHIVE_SHA,bootstrap=wire.BOOTSTRAP,gateway_build='4'*64,owner_source='5'*64,
              seats=seats,gateway=dict(host=gw_hash,fingerprint='6'*64),
              stop=dict(control='7'*64,targets=hostset,at=180),cleanup=dict(control='8'*64,at=181),
              baseline='9'*64,approved_from=80,expires=182,action=provider.ACTION)
    plan_sha=provider.inspect(plan)['plan_sha']
    who={'Account':'123456789012','Arn':'arn:aws:sts::123456789012:assumed-role/fixture/session'}
    transport=dict(account=who['Account'],operator=provider.digest({'operator':who['Arn']}),
                   endpoint='eice-'+'b'*17,aws='/usr/local/bin/aws',
                   known_hosts='/tmp/exact-hosts',identity='/tmp/existing-identity',
                   known_hosts_sha=wire.h(kh),seats=ids)
    decision=canonical(dict(schema='community-00001-private-h4-controller-decision/1',
        plan=plan_sha,run=plan['run'],transport=provider.digest(transport),
        action=provider.ACTION,approved_from=80,expires=182))
    decision_sha=wire.h(decision)
    cp='f'*64
    op=canonical(dict(challenge=cp,plan_sha=plan_sha,observed_at=99,
        hosts={r['host']:dict(volume=r['volume'],fingerprint=r['fingerprint'],status='running')
               for r in seats.values()}|{gw_hash:dict(volume=None,fingerprint='6'*64,status='running')},
        stop=dict(plan['stop'],armed=True),cleanup=dict(plan['cleanup'],armed=True),
        baseline=plan['baseline'],temporary_rules=True,budget_cad_cents=0,free_plan=True,
        phase='gateway-ready',gateway_private=True))
    rr=dict(challenge=cp,observed_at=99,instance=gw,public_ipv4='1.1.1.1',
            origin='https://1.1.1.1',certificate=dict(verified_system_trust=True,
            ip_san='1.1.1.1',not_before=82,not_after=200),build=plan['gateway_build'],
            challenge_route_removed=True,owner_only=True,grant_path_closed=True,
            certified_floor=provider.H3)
    def package(seat='seat-a',**replace):
        case=dict(schema='community-00001-h4-inactive-seat-stage/1',seat=seat,run=plan['run'],
            **{k:ids[seat][k] for k in ['volume','root_volume','node']},
            decision=decision_sha,provider_plan=plan_sha,stop_readback=wire.h(op),expires=180)
        case.update(replace)
        raw=canonical(case)+b'\n'
        ww=wire.make_archive(files|{'seat-case.json':raw,'stop-receipt.json':op},
                             wire.h(raw),plan['run'],seat)
        return dict(wire_bytes=ww,wire_sha=wire.h(ww),case_sha=wire.h(raw))
    kw=dict(plan=plan,decision=decision,decision_sha=decision_sha,transport=transport,known_hosts=kh,
            who=who,observation_raw=op,route_evidence=rr,gateway_instance=gw,challenge=cp,
            earliest=98,now=100,seat='seat-a',**package())
    invoke=lambda **change:controller.boot_source_argv(**(kw|change))
    argv=invoke()
    assert argv[0]=='/usr/bin/ssh' and 'StrictHostKeyChecking=yes' in argv
    assert 'HostKeyAlias=community-00001-seat-a' in argv
    assert 'open-tunnel' in next(x for x in argv if x.startswith('ProxyCommand='))
    assert 'sudo -n --' in argv[-1]
    for change in [
        {'decision_sha':'0'*64},{'known_hosts':kh+b'changed'},{'who':who|{'Arn':who['Arn']+'x'}},
        {'now':180},{'earliest':100},{'observation_raw':canonical(wire.decode(op)|{'stop':dict(plan['stop'],armed=False)})},
        {'route_evidence':rr|{'challenge_route_removed':False}},
        {'route_evidence':rr|{'grant_path_closed':False}},
        {'route_evidence':rr|{'owner_only':False}},
        {'route_evidence':rr|{'build':'0'*64}},
        {'route_evidence':rr|{'origin':'https://1.1.1.2'}},
        {'route_evidence':rr|{'certificate':rr['certificate']|{'ip_san':'1.1.1.2'}}},
        {'route_evidence':rr|{'certificate':rr['certificate']|{'not_after':179}}},
        {'seat':'seat-b'}, package(node='/dev/nvme2n2'), package(expires=179),
    ]:
        try:invoke(**change)
        except (ValueError,RuntimeError):pass
        else:raise AssertionError('unexpected eligible delivery')
    with tempfile.TemporaryDirectory() as d:
        assert controller.claim_boot_source_argv(d,**kw)==argv
        try: controller.claim_boot_source_argv(d,**kw)
        except FileExistsError: pass
        else: raise AssertionError('ambiguous repeat was offered')
        assert len(list(Path(d).iterdir()))==1
    print('PASS: exact H4 decision, fixed seat command, TLS gate, 16 refusals and durable one-use; no SSH executed')

    if preview_fixture:
        import payment_h4_preflight_inputs as preview
        import payment_h4_preview_delivery as transport_preview
        import payment_guest_assembly as stock_assembly
        proofs, proof_pin, index_pin, index = preview_fixture
        outputs=[]
        for seat in provider.SEATS:
            ctx=preview.preflight_files(plan,decision,decision_sha,transport,kh,op,rr,gw,cp,98,100,
                                         seat,proofs,proof_pin,index,index_pin)
            boot=wire.decode(ctx['files']['bootstrap.json'])
            receipt=wire.decode(ctx['files']['provider/stop-readback.json'])
            assert ctx['bootstrap_sha']==wire.h(ctx['files']['bootstrap.json'])
            assert boot['renewed_sha256'] is None
            assert not any(n.endswith('approval.json') for n in ctx['files'])
            assert stock_assembly.startup_context(boot['guest_config'],boot['guest_config_pin'],receipt,100)['h3_tip']==provider.H3
            assert ctx['files']['data/h3-readback.json']==canonical(dict(schema='community-00001-h3-readback/1',
                seat=seat,binding=seats[seat]['binding'],pins=boot['proofs']))+b'\n'
            payload,sha=transport_preview.preview_wire(ctx['files'],ctx['bootstrap_sha'],plan['run'],seat,decision_sha)
            pa={k:v for k,v in kw.items() if k not in ('wire_bytes','wire_sha','case_sha')}
            pa.update(seat=seat,preview_bytes=payload,preview_sha=sha,bootstrap_sha=ctx['bootstrap_sha'])
            argv=controller.preview_source_argv(**pa)
            assert argv[0]=='/usr/bin/ssh' and 'StrictHostKeyChecking=yes' in argv
            assert '--approved-read-only-preflight' in argv[-1]
            assert '--approved-provider-bootstrap' not in argv[-1]
            compile(transport_preview.REMOTE,'<root-readonly-preview>','exec')
            with tempfile.TemporaryDirectory() as d:
                assert controller.claim_preview_source_argv(d,**pa)==argv
                try: controller.claim_preview_source_argv(d,**pa)
                except FileExistsError: pass
                else: raise AssertionError('repeat preview unexpectedly offered')
            amended=ctx['files']|{'bootstrap.json':canonical(boot|{'renewed_sha256':'1'*64})+b'\n'}
            try:transport_preview.preview_wire(amended,wire.h(amended['bootstrap.json']),plan['run'],seat,decision_sha)
            except ValueError:pass
            else:raise AssertionError('operational renewal accepted into read-only delivery')
            outputs.append(ctx['bootstrap_sha'])
        assert len(set(outputs))==4
        try:
            preview.preflight_files(plan,decision,decision_sha,transport,kh,op,rr,gw,cp,98,100,'seat-a',
                                     proofs|{'wal.py':b'mutated'},proof_pin,index,index_pin)
        except ValueError:pass
        else:raise AssertionError('changed WAL source accepted')
        print('PASS: four exact H3 diagnostics, scoped previews, one-use claims; renewal and changed WAL refused')
