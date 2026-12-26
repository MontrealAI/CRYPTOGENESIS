"""Compose one exact *read-only* H3 guest preflight configuration.

This never writes a root path, executes a guest, signs or calls a provider.
Only an independently authorized current Mac field controller may install
the returned private inputs. Operational renewal and active bootstrap are
intentionally absent.
"""
from cryptogenesis.codec import canonical
import payment_boot_delivery as wire
import fresh_h45_provider as provider
from fresh_h45_delivery import SOURCE
from fresh_h45_transport import need, pin, shape, validate_plan, ready_route
from payment_provider_stdio import digest as native_digest
from seat_preflight_h3 import WAL_SOURCE
REVIEW="cde71e22f5c438ca0a0b5985f6061f9feab7d8b6dd98690f9245b51200464a38"

ROOT='/run/sovereign-h4'
BOOT_SOURCE='/opt/sovereign/h45-inactive/sources'
KIT='/opt/sovereign/pending-kit'


def preflight_files(plan, decision, decision_sha, transport, known_hosts,
                    observation_raw, route_evidence, gateway_instance, challenge, earliest, now,
                    seat, proof_bytes, proof_manifest_sha, seat_index_bytes, seat_index_sha):
    """Return bytes and pins for exactly one group's key-free preview.

    The manifest and seat-index pins must come from the separately verified
    historical proof and reviewed original roster, not from restored hosts.
    Actual current mounts and native approval receipts remain runtime checks.
    """
    plan_sha=validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    provider.verify(plan,wire.decode(observation_raw),challenge,'gateway-ready',earliest,now)
    ready_route(plan,route_evidence,gateway_instance,challenge,earliest,now)
    need(seat in provider.SEATS,'not one of the original validator seats')
    source_manifest=proof_bytes['SHA256SUMS']
    need(wire.h(source_manifest)==proof_manifest_sha and wire.h(seat_index_bytes)==seat_index_sha,
         'unverified historical proof or independently reviewed seat index')
    expected={}
    for line in source_manifest.decode('ascii').splitlines():
        value,name=line.split('  ',1)
        need(pin(value) and name not in expected,'bad duplicate proof entry')
        expected[name]=value
    need(set(expected)=={'public-profile.json','seal-1.json','seal-2.json','seal-3.json',
                         'witnessed-3.json','review.zip','proof-pins.json'}
         and set(proof_bytes)==set(expected)|{'SHA256SUMS','wal.py'}
         and all(wire.h(proof_bytes[n])==v for n,v in expected.items())
         and expected['review.zip']==REVIEW and wire.h(proof_bytes['wal.py'])==WAL_SOURCE,
         'not the exact closed key-free proof payload')
    p=shape(wire.decode(proof_bytes['proof-pins.json']),'genesis h2_tip h3_tip grant profile seals owner_proof')
    need(p['genesis']==provider.GENESIS and p['h3_tip']==provider.H3
         and p['profile']==expected['public-profile.json']
         and p['owner_proof']==expected['witnessed-3.json']
         and p['seals']==[expected[f'seal-{i}.json'] for i in (1,2,3)],'historical scope differs')
    index=shape(wire.decode(seat_index_bytes),'height activation seats')
    need(index['height']==3 and index['activation'] is False and set(index['seats'])==set(provider.SEATS),
         'wrong historical seat review')
    for n,row in index['seats'].items():
        shape(row,'readback_plan_sha256 expected_existing_approval_sha256 binding')
        need(row['binding']==plan['seats'][n]['binding']
             and row['expected_existing_approval_sha256']==plan['seats'][n]['approval'],
             'original review binding or expected native approval differs')
    val=index['seats'][seat]
    readback=canonical(dict(schema='community-00001-h3-readback/1',seat=seat,
                            binding=val['binding'],pins=p))+b'\n'
    need(wire.h(readback)==val['readback_plan_sha256'],'reviewed readback case differs')
    retained=wire.decode(proof_bytes['witnessed-3.json'])['checkpoint']
    scope=dict(run=plan['run'],stop=plan['stop']['at'],h3_tip=provider.H3,decision=decision_sha,
               devices={n:r['volume'] for n,r in plan['seats'].items()})
    scope_pin=native_digest(scope)
    raw_seat=transport['seats'][seat]
    guest=dict(seat=seat,scope=scope,scope_pin=scope_pin,**{k:raw_seat[k] for k in ('node','volume','root_volume')},
               mount=ROOT+'/original-state',kit=KIT,control=ROOT+'/data',
               lock_root=ROOT+'/device-locks',claim_root=ROOT+'/unused-claims',
               readback_plan_pin=wire.h(readback),approval_pin=val['expected_existing_approval_sha256'],
               binding=val['binding'],retained_pin=native_digest(retained),
               frame_bytes=0xffffffff,not_before=plan['approved_from'])  # Preview opens no frame channel.
    receipt=canonical(dict(decision=decision_sha,scope=scope_pin,seat=seat,
                          device=scope['devices'][seat],stop=scope['stop'],independent_stop_verified=True))+b'\n'
    boot=canonical(dict(source_dir=BOOT_SOURCE,source_pin=SOURCE,guest_config=guest,
                        guest_config_pin=native_digest(guest),proofs=p,provider=wire.h(receipt),
                        renewed_sha256=None))+b'\n'
    data={'data/'+n:proof_bytes[n] for n in expected if n!='proof-pins.json'}
    data.update({'data/wal.py':proof_bytes['wal.py'],'data/h3-readback.json':readback,
                 'provider/stop-readback.json':receipt,'bootstrap.json':boot})
    need(all(not n.endswith('approval.json') for n in data),'do not replace existing approval')
    return dict(plan=plan_sha,scope=scope_pin,mode='approved-read-only-preflight',
                bootstrap_sha=wire.h(boot),files=data)
