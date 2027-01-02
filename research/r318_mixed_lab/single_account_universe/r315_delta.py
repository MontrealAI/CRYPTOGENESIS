"""R315-02 incremental signed local fixture; no network, no real funds, no real keys."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
from research.operational_sovereignty.engine.exercise import (
    Trial,add,check,check_effect,manifest,mandate,m,order,read,replay,split_claim,terms)
base=Path(__file__).resolve().parent
edition=manifest(base/'source/R3.18-source-commitments.json')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def pin(t): return dict(origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,edition=edition,profile=t.profile)
def audit(root, checkpoint, instruction):
    l=replay(root,edition,checkpoint['profile'],checkpoint['origin'],checkpoint['height'],checkpoint['tip'])
    r=check_effect(l,root,instruction)
    p=l.state['operating']; c=p['claims'][instruction['claim']]
    return dict(pin=checkpoint,receipt=r,position=dict(principal=c['principalDue'],fee=c['feeRoom'],reservation=c['reservation'],settled=c['settled']),balances={k:v['balance'] for k,v in l.state['accounts'].items()},conservation=sum(v['balance'] for v in l.state['accounts'].values()))
def detached(root,p,i):
    c=subprocess.run([sys.executable,'-B',__file__,'audit',str(root),json.dumps(p),json.dumps(i)],check=True,capture_output=True,text=True)
    return json.loads(c.stdout)
def transfer(t,new):
    checkpoint=pin(t)
    original=t.root
    shutil.copytree(original,new)
    expected={p.name:digest(p) for p in original.iterdir() if p.is_file()}
    actual={p.name:digest(p) for p in new.iterdir() if p.is_file()}
    check(expected==actual,'archive byte drift')
    t.root=new
    t.restart()
    check(pin(t)==checkpoint,'moved store pin drift')
    return dict(files=expected,source=original.name,destination=new.name,pin=checkpoint)
def main():
    root=base/'trial'
    root.mkdir(mode=0o700)
    t=Trial(root/'original',edition,m.PROFILES[0])
    first,second=split_claim(t)
    checkpoint=pin(t)
    # Client discards response; independently replay only immutable archive from new process.
    before=detached(t.root,checkpoint,first)
    check((before['position']['principal'],before['position']['fee'])==(60,5),'remaining coverage')
    original=t.root
    migration=transfer(t,root/'replacement')
    aftermove=detached(t.root,checkpoint,first)
    check(before==aftermove,'receipt/position changed across detached store')
    # Queue a second valid distinct claim; it may not leapfrog this exact reservation.
    g=t.pd['grants']['first']['terms']
    t.do('earn',order(g,'later'))
    later=m.next_effect(t.pd['claims']['later'])
    t.no('priority bypass while bridge outstanding','settle',later,reason='NOT_DUE_OR_OUT_OF_ORDER')
    for n in range(1,4): add(t,n)
    old=t.item('settle',second)
    add(t,4,True)
    t.refuse('pre-handoff approval stale',lambda:t.ledger.prepare_block([old]),'STALE_DECISION')
    add(t,5)
    t.recover('replacement-custody')
    check(t.pd['claims']['bridge']['reservation']==before['position']['reservation'],'reservation changed by custody handoff')
    t.no('same gross but 59 principal + 6 fee','discharge',dict(second,amount=59,fee=6),reason='EFFECT_MISMATCH')
    t.no('excess principal with same gross','discharge',dict(second,amount=61,fee=4),reason='EFFECT_MISMATCH')
    t.no('changed recipient','discharge',dict(second,recipient='personal'),reason='EFFECT_MISMATCH')
    t.no('missing current custody','discharge',second,omit=['treasury'],reason='MISSING_OR_UNEXPECTED')
    t.no('missing current quorum','discharge',second,omit=['gov5'],reason='QUORUM_MISSING')
    t.no('priority bypass after custody handoff','discharge',later,reason='NOT_DUE_OR_OUT_OF_ORDER')
    t.do('discharge',second)
    middle=pin(t)
    final1=detached(t.root,middle,first);final2=detached(t.root,middle,second)
    check(final1['receipt']==before['receipt'] and final1['position']['settled']==['bridge:1','bridge:2'],'original receipt changed or duplicate')
    check(final2['position']['principal']==final2['position']['fee']==0,'balance not zero')
    check(final1['balances']['treasury']==m.OPENING['treasury']-109,'unexpected debit for bridge')
    check(final1['conservation']==before['conservation']==sum(m.OPENING.values()),'supply drift')
    t.no('first effect duplicate after full settlement','discharge',first,reason='NOT_DUE')
    t.no('second effect duplicate after full settlement','discharge',second,reason='NOT_DUE')
    # Clear separate later claim in its own two scheduled effects after first completed.
    t.do('discharge',later)
    t.do('discharge',m.next_effect(t.pd['claims']['later']))
    t.finish({})
    check({p.name:digest(p) for p in original.iterdir() if p.is_file()}==migration['files'],'old prefix mutated')
    result=dict(scope='isolated one-controller native OperatingLedger, real dual PQ, detached reader process and separate on-host storage paths; actual physical host replacement and field custody not proven',edition=edition,build=m.build(),migration=migration,before=before,after=final2,original_final=final1,final=pin(t),refusals=t.failures)
    # No installment comparison uses an identical gross claim and separate origin.
    c=Trial(root/'no-installment',edition,m.PROFILES[0])
    q=terms('no-split',split=False)
    c.do('mandate',mandate(q));c.do('authorize',q);c.do('earn',order(q,'control'))
    whole=m.next_effect(c.pd['claims']['control'])
    c.no('control refuses 40+4','settle',dict(whole,amount=40,fee=4),reason='EFFECT_MISMATCH')
    c.do('settle',whole)
    control=detached(c.root,pin(c),whole)
    check(control['balances']['treasury']==m.OPENING['treasury']-109,'control debit mismatch')
    check(c.origin!=t.origin and control['conservation']==before['conservation'],'isolation/supply')
    result.update(control=control,control_refusals=c.failures)
    (root/'R315-02-delta-keyless-result.json').write_text(json.dumps(result,indent=2)+'\n')
    print('R315-02 scoped delta verified',json.dumps(dict(main=pin(t),control=pin(c),refusals=len(t.failures)+len(c.failures))))
if __name__=='__main__':
    if len(sys.argv)>1:
        assert sys.argv[1]=='audit'
        print(json.dumps(audit(Path(sys.argv[2]),json.loads(sys.argv[3]),json.loads(sys.argv[4]))))
    else: main()
