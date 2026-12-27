from unittest import TestCase
from unittest.mock import patch,Mock
from base64 import b64encode
import test_fresh_h45_transport as t
import test_fresh_h45_firewall as f
from fresh_h45_live_plan import compose,digest,H3,SEATS
from fresh_h45_schedule import request

class Plan(TestCase):
    def setUp(self):
        a=t.fixture()
        r=f.Rules()
        r.setUp()
        tr=a['transport']
        gate=a['gateway']
        run=a['plan']['run']
        keys={}
        expected={}
        states={}
        for i,s in enumerate([*SEATS,None]):
            item=tr['seats'][s] if s else None
            ident=item['instance'] if s else gate
            keys[ident]=b64encode(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'+bytes([i])*32).decode()
            devices={'/dev/sda1':'vol-'+'f'*17}
            if s:
                devices={'/dev/sda1':item['root_volume'],'/dev/sdf':item['volume']}
                seat=a['plan']['seats'][s]
                expected[s]=dict(device=seat['volume'],binding=seat['binding'],approval_sha256=seat['approval'],
                    tip=H3,state='state',stored_floor=digest({}))
            states[ident]=dict(state='running',groups=[r.g],devices=devices,public='1.1.1.1' if not s else None)
        spec=r.spec
        tr['account']=spec['account']
        prefix='h45-'+run[:12]+'-'
        spec.update(hosts=sorted(states),group='trial',role='arn:aws:iam::'+spec['account']+':role/test',
                    stop=dict(name=prefix+'stop',at=1000))
        spec['cleanup'].pop()
        for i,c in enumerate(spec['cleanup']):c.update(at=1000,name=prefix+str(i))
        rows=[dict(request(spec,c),Arn='arn:aws:scheduler:us-east-2:'+spec['account']+':schedule/trial/'+c['name'])
              for c in [spec['stop'],*spec['cleanup']]]
        backups=[dict(request(spec,spec['cleanup'][0]),Name=prefix+'backup')]
        cfg=dict(schedules=[],expires=1500,hosts={k:dict(devices=v['devices'],groups=v['groups']) for k,v in states.items()},
                 schedule_group='trial',gateway=gate,gateway_group=r.g,endpoint_group=r.e,
                 account=tr['account'],operator=tr['operator'],endpoint=tr['endpoint'])
        snapshot=dict(hosts=states,rules=r.rows[:-1],schedules=rows+backups,challenge='3'*64,
                configuration=digest(dict(cfg,schedules=[x['Name'] for x in rows+backups])),
                operator=tr['operator'],free_until=2000,observed_at=901)
        head=Mock()
        head.state_commitment.return_value='state'
        self.kw=dict(cfg=cfg,cfg_pin=digest(cfg),baseline=[],baseline_pin=digest([]),
            spec=spec,spec_pin=digest(spec),backups=backups,backup_pin=digest(backups),
            snapshot=snapshot,challenge='3'*64,start=900,now=902,run=run,approved_from=800,
            mac=r.addresses[0],keys=keys,keys_pin=digest(keys),transport=tr,transport_pin=digest(tr),
            expected=expected,expected_pin=digest(expected),owner_source='8'*64,client='a'*64,
            server='b'*64,funded=dict(head=head,retained={}),ttl=1)

    @patch('fresh_h45_live_plan.sponsor',return_value={})
    def test_plan(self,_):
        template,scope,close=compose(**self.kw)
        self.assertEqual(template['floor'],H3)
        self.assertEqual(len(close['temporary']),3)
        self.assertEqual(len(scope['keys']),5)
        self.assertFalse(template['action']['public_opening'])

    def test_no_wrong_boot(self):
        self.kw['snapshot']['hosts'][self.kw['cfg']['gateway']]['state']='stopped'
        self.assertRaises(ValueError,compose,**self.kw)

    def test_no_untimed_rule(self):
        self.kw['snapshot']['rules'][2]['FromPort']=80
        self.assertRaises(ValueError,compose,**self.kw)
