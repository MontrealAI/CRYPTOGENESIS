"""Detached native verification and independently accumulated economic balances."""
import json,sys,time
from pathlib import Path
from cryptogenesis import codec,crypto
from integrated_economic_registry_lab import RegistryBound
from composed_lab import verify_checkpoint,roster_pin

class Observer(crypto.OpenSSLCrypto):
    def sign(self,*a,**k):raise RuntimeError('keyless')
    def generate(self,*a,**k):raise RuntimeError('keyless')

def read(path,watch):
    if watch:
        for _ in range(120):
            if path.exists() and path.stat().st_size:
                try:return json.loads(path.read_bytes())
                except ValueError:pass
            time.sleep(2)
    return json.loads(path.read_bytes())

def verify(root,watch):
    l=RegistryBound(read(root/'bound.json',False),Observer())
    opening=l.state['accounts']
    cash={n:a['balance'] for n,a in opening.items()}
    assert sum(cash.values())==10**18 and l.quorum==3
    seen={};escrow={};payments=[];gov=[];witnesses=set();validators=set()
    h=0
    while True:
        if (root/'summary.json').exists() and h==read(root/'summary.json',watch)['height']:break
        h+=1
        row=read(root/f'{h:03}.json',watch)
        b=row['block']
        tx,=b['body']['transactions']
        a=tx['body'];k=a['kind']
        if k=='isolated-operating':
            action=a['action'];d=a['data']
            if action in ('owner','settle','discharge'):
                source='personal' if action=='owner' else 'security'
                cash[source]-=d['fee']+d['amount']
                cash[d['recipient']]+=d['amount']
                cash['fees']+=d['fee']
                if source=='security':
                    assert d['effect'] not in seen
                    seen[d['effect']]=(d['amount'],d['fee'])
                    gov.append(dict(height=h,effect=d['effect'],route=action,roles=sorted(tx['signatures'])))
                    if action=='settle' and h==37:
                        assert set(l.state['operating']['absent'])=={'gov1','gov2'}
                        assert not set(tx['signatures'])&{'gov1','gov2'}
        else:
            d=a['payload'];person=a['actor']
            cash[person]-=d['fee'];cash['fees']+=d['fee']
            if k=='sponsor_account':
                assert d['account'] not in cash
                cash[person]-=d['amount'];cash[d['account']]=d['amount']
            else:
                assert k=='compute' and d['fee']==3
                f=d['input'];job=f['job'];op=d['action']
                if op=='job_commission':
                    assert job not in escrow
                    escrow[job]=f['amount'];cash[person]-=f['amount']
                if op in ('job_settle','job_refund'):
                    dest='job-worker' if op=='job_settle' else 'job-sponsor'
                    assert escrow[job]>0
                    payments.append((h,op,job,escrow[job]))
                    cash[dest]+=escrow[job];escrow[job]=0
        assert len(b['certificate'])==3 and l.commit(b)==row['receipt']
        cp=row['checkpoint']
        verify_checkpoint(l,cp,None,roster_pin(l))
        witnesses.add(tuple(sorted(cp['proof'])))
        validators.add(tuple(sorted(b['certificate'])))
        assert cash=={n:v['balance'] for n,v in l.state['accounts'].items()}
        assert min(cash.values())>=0 and sum(cash.values())+sum(escrow.values())==10**18
        assert all(l.state['compute']['jobs'][n]['escrow']==x for n,x in escrow.items())
        print('replayed',h,file=sys.stderr,flush=True)
    end=read(root/'summary.json',False)
    assert end['tip']==l.tip and end['origin']==l.chain_id
    assert [p[3] for p in payments]==[1000,700] and payments[0][1]=='job_settle' and payments[1][1]=='job_refund'
    pd=l.state['operating']
    assert len(witnesses)==3 and len(validators)==4 and pd['first']==pd['retired']==9
    assert seen=={'milestone:1':(40,4),'milestone:2':(60,5),'fresh:1':(40,4),'fresh:2':(60,5)} and pd['releasedUnused'][0]['released']==109
    assert escrow=={'earned-stalled':400,'earned-appeal':0,'earned-deficient':0}
    return dict(height=h,origin=l.chain_id,tip=l.tip,checkpoint_pairs=len(witnesses),quorums=len(validators),
        reconciled=h,fees=cash['fees'],worker_net=cash['job-worker']-100,actions=payments,held=400,authority=gov,
        unused=pd['releasedUnused'],original_supply_atoms=str(10**18),operational='HOLD',keyless=True)
if __name__=='__main__':
    assert __debug__
    print(json.dumps(verify(Path(sys.argv[1]),'--watch' in sys.argv),sort_keys=True,indent=1))
