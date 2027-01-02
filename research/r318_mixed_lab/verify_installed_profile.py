"""Verify a new installed research history from an independently pinned installed reader."""
import argparse,json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from cryptogenesis import codec, ledger as L
from research.operational_sovereignty.engine import exercise as e
import membership_lab as lab
import composed_lab as c
import verify_membership

def require(b,s):
    if not b:raise ValueError(s)
def refuse(label, fn):
    try:fn()
    except ValueError:print('REFUSED',label,flush=True)
    else:raise ValueError('unexpected acceptance '+label)
def main(a):
    site=Path(lab.__file__).resolve().parent
    manifest=json.loads((site/'r318_installed_manifest.json').read_text())
    require(all(sha256((site/n).read_bytes()).hexdigest()==h for n,h in manifest['files'].items()),'INSTALLED_BYTES')
    require(manifest['source_commit']=='3ffdb0f1143f022672b7def413111f3bf6a7cfa3','SOURCE_COMMIT')
    require(manifest['review_source_commitment']==e.manifest(a.source),'EDITION')
    verify_membership.check(a)
    env=e.read(a.root/'origin')
    l=lab.MembershipLab(env,a.origin,e.manifest(a.source))
    fresh=[e.read(f) for f in sorted(a.root.glob('fresh-accepted-*.json'))]
    require(len(fresh)==2 and fresh[0]['claim']==fresh[1]['claim'] and fresh[0]['nonce']!=fresh[1]['nonce'],'FRESHNESS_SET')
    old_payment=None; recovered=False; count_old=0; compute_count=0; rotated=False
    for h in range(1,a.height+1):
        row=e.read(a.root/str(h))
        tx=row['block']['body']['transactions'][0]
        body=tx['body']; prior=l.state
        l.commit(row['block'])
        require(row['state']==l.state,'REPLAY_STATE')
        if body.get('kind')=='transfer' and body.get('actor')=='visitor1' and body['payload'].get('amount')==888:
            if old_payment is None:old_payment=codec.canonical(tx)
            if codec.canonical(tx)==old_payment:count_old+=1
        if body.get('kind')=='recover' and body.get('actor')=='visitor1':
            before=prior['accounts']['visitor1']; after=l.state['accounts']['visitor1']
            require(before['balance']==after['balance'] and before['policy']!=after['policy'],'RECOVERY_BALANCE_POLICY')
            require('recovery' not in after,'RECOVERY_NOT_CONSUMED');recovered=True
        if body.get('kind')=='rotate' and body.get('actor')=='visitor1':rotated=True
        if body.get('kind')=='compute':compute_count+=1
        if h==fresh[0]['claim']['height']:
            for f in fresh:c.verify_fresh(l,f,f['nonce'])
            refuse('wrong challenge nonce',lambda:c.verify_fresh(l,fresh[0],fresh[1]['nonce']))
            bad=deepcopy(fresh[0]);bad['proof']=dict(list(bad['proof'].items())[:1])
            refuse('single witness',lambda:c.verify_fresh(l,bad,bad['nonce']))
            bad=deepcopy(fresh[0]);bad['proof']=e.read(a.root/f'witness-{h}')['proof']
            refuse('historical checkpoint used as fresh proof',lambda:c.verify_fresh(l,bad,bad['nonce']))
    require(l.tip==a.tip and old_payment is not None and count_old==1 and recovered and rotated and compute_count==7,'INTEGRATED_JOURNEY')
    print('INSTALLED COMPOSED DETACHED PASS',a.height,'blocks; exactly one original recovered 888-atom payment; seven compute actions; two fresh challenges; independent installed reader',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    p.add_argument('--origin',required=True);p.add_argument('--tip',required=True);p.add_argument('--height',type=int,required=True);p.add_argument('--checkpoint-pin',required=True)
    main(p.parse_args())
