"""Offline identity, operator, archive and deadline binding. Never runs SSH."""
import base64
import unittest
import payment_boot_delivery as wire
import fresh_h45_transport as controller
import fresh_h45_provider as provider
from cryptogenesis.codec import canonical

def fixture(preview_fixture=None):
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
    plan=dict(schema='community-00001-private-fresh-h45-provider-plan/1',run='1'*64,
              runtime=provider.RUNTIME,genesis=provider.GENESIS,floor=provider.H3,
              bundle=controller.SOURCE,bootstrap=controller.BOOT,gateway_build='4'*64,owner_source='5'*64,
              seats=seats,gateway=dict(host=gw_hash,fingerprint='6'*64),
              stop=dict(control='7'*64,targets=hostset,at=180),cleanup=dict(control='8'*64,at=181),
              baseline='9'*64,approved_from=80,expires=182,action=provider.ACTION,owner_channel='d'*64,sponsor_scope='c'*64,phone_route='b'*64)
    plan_sha=provider.inspect(plan)['plan_sha']
    who={'Account':'123456789012','Arn':'arn:aws:sts::123456789012:assumed-role/fixture/session'}
    transport=dict(account=who['Account'],operator=provider.digest({'operator':who['Arn']}),
                   endpoint='eice-'+'b'*17,aws='/usr/local/bin/aws',
                   known_hosts='/tmp/exact-hosts',identity='/tmp/existing-identity',
                   known_hosts_sha=wire.h(kh),seats=ids)
    decision=canonical(dict(schema='community-00001-private-h45-inactive-controller-decision/1',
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
    return dict(plan=plan,decision=decision,decision_sha=decision_sha,transport=transport,
                known_hosts=kh,who=who,observation=wire.decode(op),route=rr,gateway=gw,
                challenge=cp,earliest=98,now=100)

def check_archive(templates,guest):
    kw=fixture()
    for seat in provider.SEATS:
        argv,data=controller.prepare(**kw,seat=seat,templates=templates,guest=guest)
        if not (len(data)>0 and "StrictHostKeyChecking=yes" in argv and
                "HostKeyAlias=community-00001-"+seat in argv):
            raise ValueError("wrong channel")

class TestTransport(unittest.TestCase):
    def test_transport(self):
        f=fixture()
        args={n:f[n] for n in ("plan","decision","decision_sha","transport","known_hosts","now")}
        args["decision_raw"]=args.pop("decision")
        self.assertEqual(controller.validate_plan(**args),provider.digest(f["plan"]))
        for bad in (dict(known_hosts=b""),dict(now=180),dict(decision_sha="0"*64),
                    dict(transport=dict(f["transport"],endpoint="eice-12345678"))):
            self.assertRaises(ValueError,controller.validate_plan,**(args|bad))

    def test_wrong_channel(self):
        kw=fixture()
        for bad in (dict(challenge="0"*64),dict(who=dict(kw["who"],Account="000000000000")),
                    dict(route=dict(kw["route"],grant_path_closed=False))):
            self.assertRaises(ValueError,controller.prepare,**(kw|bad),seat="seat-a",templates={},guest={})
