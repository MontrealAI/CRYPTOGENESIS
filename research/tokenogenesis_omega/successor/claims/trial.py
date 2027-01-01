"""Native #439 integrated, direct signatures and rotating witnesses. No private keys written."""
from pathlib import Path
import sys,json
from cryptogenesis import wallet,codec
from research.operational_sovereignty.engine import exercise as e,model as m
from integrated_economic_registry_lab import RegistryTrial, RegistryBound, utc, WITNESSES
from protected_job_lab import spec_for,expected_evidence
from composed_lab import claim,verify_checkpoint,CHECKPOINT,roster_pin
from sovereign_compute import native

def put(file,data):file.write_bytes(codec.canonical(data))
def validate(l):
    s=l.state
    assert sum(a['balance'] for a in s['accounts'].values())+native.locked_supply(s)==10**18
    assert l.quorum==3 and l.validator_count==4

class Direct(RegistryTrial):
    def start(self,name):pass  # No peer or site claim. Direct native approvals only.
    def submit(self,item,**kw):
        l=self.ledger
        h=l.height+1
        body=l.prepare_block([item])
        seats=sorted(l.state['validators'])
        votes={n:wallet.sign_message(self.crypto,self.keys[n],l.finality_message(body))
               for i,n in enumerate(seats) if i!=h%4}
        block=dict(body=body,certificate=votes)
        receipt=l.commit(block)
        validate(l)
        cp=claim(l,self.roster_pin)
        proof={n:wallet.sign_message(self.crypto,self.keys[n],CHECKPOINT+codec.canonical(cp))
               for i,n in enumerate(WITNESSES) if i!=h%3}
        checkpoint=dict(claim=cp,proof=proof)
        verify_checkpoint(l,checkpoint,None,self.roster_pin)
        put(self.root/f'{h:03}.json',dict(block=block,receipt=receipt,checkpoint=checkpoint))
        print(h,item['body'].get('action',item['body'].get('payload',{}).get('action')),flush=True)
        return receipt

def conduct(root,manifest):
    t=Direct(root,e.manifest(manifest))
    t.utc=utc(2027)
    put(root/'bound.json',t.bound)
    t.do('owner',dict(ref='new-work',recipient='provider',amount=100000,fee=9))
    P,W,R,A='job-sponsor','job-worker','job-reviewer','job-arbiter'
    for name,amount in [(P,5000),(W,100),(R,12),(A,12)]:
        pol=t.new(name)
        t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=amount,fee=14,policy=pol)),name))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    assert t.pd['first']==t.pd['retired']==9
    def item(w,a,d):return t.add_native(t.ledger.transaction('compute',w,dict(action='job_'+a,input=d)))
    def send(*args):t.submit(item(*args))
    def refuse(label,*args):t.refuse(label,lambda:t.ledger.prepare_block([item(*args)]))
    for name,amount,route in [('earned-appeal',1000,'appeal'),('earned-deficient',700,'reject'),('earned-stalled',400,'hold')]:
        d=dict(job=name,worker=W,reviewer=R,arbiter=A,amount=amount,expires=t.ledger.height+7)
        d['spec']=spec_for(d)
        send(P,'commission',d)
        evidence=expected_evidence(name) if route!='reject' else codec.digest('off-spec',name)
        data=dict(job=name,spec=d['spec'],evidence=evidence)
        send(W,'submit',data)
        v=dict(**data,verdict=codec.digest('verdict',name),approve=True)
        if route=='appeal':
            send(W,'dispute',dict(job=name,challenge=codec.digest('request-review',name)))
            refuse('no disputed payment',W,'settle',dict(job=name))
            send(A,'review',v)
            refuse('no premature closure',W,'settle',dict(job=name))
        if route=='reject':
            refuse('wrong objective',R,'review',v)
            send(R,'review',dict(v,approve=False))
        while t.ledger.height<d['expires']:t.do('observe')
        if route=='appeal':
            refuse('no sponsor erasure',P,'refund',dict(job=name))
            send(W,'settle',dict(job=name))
            refuse('no duplicate',W,'settle',dict(job=name))
        elif route=='reject':send(P,'refund',dict(job=name))
        else:
            refuse('no payment on silence',W,'settle',dict(job=name))
            refuse('unresolved remains funded',P,'refund',dict(job=name))
    g=e.terms('pilot-a','security',until=t.ledger.height+22,split=True,independent=True)
    t.do('mandate',e.mandate(g,until=t.ledger.height+60,ceiling=327))
    t.do('authorize',g)
    t.do('earn',e.order(g,'milestone'))
    def due():return m.next_effect(t.pd['claims']['milestone'])
    t.do('loss',dict(seats=['gov1','gov2']))
    t.do('settle',due())
    assert t.pd['claims']['milestone']['principalDue']==60
    t.do('return',dict(seats=['gov1','gov2']))
    renewal=dict(g,id='pilot-b',previous=g['id'],until=g['until']+15)
    t.no('no changed terms','reissue',dict(renewal,amount=101))
    t.no('roster return does not renew prior epoch','reissue',renewal,reason='MANDATE_SCOPE')
    t.do('discharge',due())
    assert t.pd['claims']['milestone']['status']=='paid'
    g=e.terms('fresh-a','security',until=t.ledger.height+22,split=True,independent=True)
    t.do('mandate',e.mandate(g,until=t.ledger.height+60,ceiling=327))
    t.do('authorize',g)
    t.do('earn',e.order(g,'fresh'))
    def due():return m.next_effect(t.pd['claims']['fresh'])
    t.do('settle',due())
    renewal=dict(g,id='fresh-b',previous=g['id'],until=g['until']+15)
    t.no('no enlargement','reissue',dict(renewal,cap=219))
    t.do('reissue',renewal)
    assert t.pd['mandates'][g['mandate']]['committed']==327
    t.do('discharge',due())
    assert t.pd['claims']['milestone']['status']=='paid'
    assert t.pd['claims']['fresh']['status']=='paid'
    put(root/'summary.json',dict(height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,refusals=t.failures))
    print('complete',t.ledger.height)
if __name__=='__main__':
    assert __debug__
    conduct(Path(sys.argv[1]),Path(sys.argv[2]))
