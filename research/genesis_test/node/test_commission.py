"""No real reservations. Regression checks on signed historical checkpoints."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from commission import ROLES, preflight, SOURCE, WHEEL, WALLET, ASSETS
from engine import codec, digest, read, require, sha
from gatewayd import APP, WORKER, EDGE
from test_node import fail


def exercise(root,sample):
    def put(name,obj):
        raw=codec.canonical(obj)
        (root/(name+'.json')).write_bytes(raw)
        return sha(raw)
    pins=read(sample/'pins.json')
    for name in ('1','2','profile'):
        put(name,read(sample/(name+'.json')))
    now=read(sample/'head.json')['statement']['issued_at']
    rows={k:dict(operator=digest(k),acceptance=digest([k]),until=now+300+i,**{'from':now+i})
          for i,k in enumerate(ROLES)}
    n=dict(schema='omega-observer-test-v1',chain=pins['chain'],profile=pins['profile'],first=pins['first'],
           floor_height=2,floor_sha256=digest(read(sample/'2.json')),decision=digest('exercise'),expires=now+600,
           paths=[dict(origin=f'https://{k}.invalid',operator=digest(k),kind=k) for k in ('peer','relay')])
    assets={name:digest(name) for name in ASSETS}
    assets['app.js']=APP
    assets['trust.json']=digest(dict(profile=read(sample/'profile.json'),first=read(sample/'1.json')))
    a=dict(schema='community-test-2',chain=n['chain'],profile=n['profile'],first=n['first'],edge=EDGE,worker=WORKER,
           assets=assets,source=SOURCE,wheel=WHEEL,wallet_source=WALLET,issuer=digest('issuer'),grants_per_day=100,
           origin='https://wallet.invalid',gateway='https://a.invalid',alternate='https://b.invalid')
    b=dict(a,gateway=a['alternate'],alternate=None,issuer=None,payments_only=True,grants_per_day=0)
    def run(network=n,payment=b,roster=rows,overage=False):
        pin=put('window',dict(schema='omega-test-window-v1',roster=roster,incremental_cents=0,overage=overage,
            witness_path=digest('publication'),infrastructure=digest('quota'),decision=n['decision'],
            binding=put('binding',a),payments=put('payments',payment),network=put('network',network)))
        return preflight(root,pin)
    with patch('time.time',return_value=now):
        result=run()
        require(result==dict(scope='offline-inputs-only',start=now+len(rows)-1,end=now+300,floor=2,field_pass=False),'window')
        fail('unconfirmed record',lambda:preflight(root,'0'*64))
        fail('shared witness',lambda:run(roster=dict(rows,witness=rows['gateway2'])))
        fail('shared administrator',lambda:run(roster=dict(rows,newcomer2=rows['newcomer1'])))
        fail('missing phone',lambda:run(roster={k:v for k,v in rows.items() if k!='cellular'}))
        fail('no overlap',lambda:run(roster=dict(rows,seat1=dict(rows['seat1'],until=now+1))))
        fail('paid overflow',lambda:run(overage=True))
        fail('backup grants',lambda:run(payment=dict(b,grants_per_day=1)))
        fail('wrong disruption pin',lambda:run(network=dict(n,floor_sha256=n['first'])))
        fail('expiry during window',lambda:run(network=dict(n,expires=now+100)))
        assets['trust.json']=digest('wrong trust')
        fail('unrelated wallet trust',run)
        print('PASS · TEST input consistency only')


if __name__=='__main__':
    with TemporaryDirectory() as d:
        exercise(Path(d),Path(sys.argv[1]))
