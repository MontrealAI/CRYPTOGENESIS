"""Independent draw and proof shape checks using native counted registry primitive."""
import sys,json,hashlib,itertools
from pathlib import Path
from cryptogenesis import validator_registry as vr,codec
import group_counted_committee as g
def digest(domain,obj):return codec.digest(domain,obj)
def wire(x):return json.dumps(x,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
def alternate_outer(summary,p):
    # Independent Floyd draw, not calling committee_ordinals.
    scope=b'CRYPTOGENESIS/validator-registry-draw/v1\0'+wire(dict(chain_id=p['chain_id'],parent=p['parent'],policy=p['policy'],epoch=p['epoch'],seed=p['seed'],registry=summary,size=p['size']))+b'\0'
    chosen=set()
    for i,m in enumerate(range(summary['count']-p['size'],summary['count'])):
        bound=m+1;top=(1<<256)-(1<<256)%bound
        for a in range(8):
            u=int.from_bytes(hashlib.sha3_256(scope+i.to_bytes(2,'big')+bytes([a])).digest(),'big')
            if u<top:
                q=u%bound;chosen.add(m if q in chosen else q);break
        else:raise ValueError('draw rejection')
    return sorted(chosen)
def alternate_inner(group,inner,root,p):
    scope=b'CRYPTOGENESIS/research/operator-group-member-draw/1\0'+wire(dict(group=group,inner=inner,root=root,chain_id=p['chain_id'],parent=p['parent'],policy=p['policy'],epoch=p['epoch'],seed=p['seed'],size=p['size']))+b'\0'
    for i in range(8):
        u=int.from_bytes(hashlib.sha3_256(scope+bytes([i])).digest(),'big')
        n=inner['count'];top=(1<<256)-(1<<256)%n
        if u<top:return u%n
    raise ValueError('draw rejection')
def main():
    n=10000;groups=1000
    records=[g.record(i,i%groups if i<groups else (0 if i%4==0 else (i*i//97)%groups)) for i in range(n)]
    state=g.build(records);root=g.root_of(state)
    ref=json.load(open('GROUP-COUNTED-COMMITTEE-10000.json'));assert root==ref['root']
    mismatches=0;checked=0
    for size in (20,64,128):
        p=dict(size=size,chain_id=digest('example-chain',n),parent=digest('example-parent',groups),policy=digest('research-group-policy',1),epoch=1,seed=hashlib.sha256(f'{n}-{size}'.encode()).hexdigest())
        r,proofs=g.select(state,**p)
        assert [a['group_proof']['ordinal']for a in proofs]==alternate_outer(root['group_registry'],p)
        for a in proofs:
            op=a['group_proof']['member']['operator']
            assert a['inner_proof']['ordinal']==alternate_inner(op,a['inner'],root,p)
            # Independent direct native membership proof and compact path encoding round trip.
            assert vr.verify_member(root['global_registry'],a['global_proof'],a['global_proof']['ordinal'])==a['inner_proof']['member']
            for k in ['group_proof','inner_proof','global_proof']:
                assert g.decode_path(g.encode_path(a[k]['path']))==a[k]['path']
            checked+=1
    # Same fault domain across distinct operator groups remains a real refusal.
    correlated=g.build([g.record(i,i,domain=0) for i in range(8)])
    p=dict(size=4,chain_id=digest('x',1),parent=digest('y',1),policy=digest('z',1),epoch=1,seed=hashlib.sha256(b'correlation').hexdigest())
    r,proofs=g.select(correlated,**p)
    try:g.verify(r,proofs,**p)
    except ValueError as e:assert 'fault domain bound'in str(e)
    else:raise AssertionError('common fault domain accepted')
    # Independent exact exhaustion small root, separate zero initial state.
    initial=g.build([]);cur=initial
    for i in range(8):
        rec=g.record(i,i%4);cur=g.apply_edit(cur,g.edit_proof(cur,rec,True))
    expected=g.build([g.record(i,i%4)for i in range(8)])
    assert g.root_of(cur)==g.root_of(expected)
    for i in range(8):
        rec=g.record(i,i%4);cur=g.apply_edit(cur,g.edit_proof(cur,rec,False))
    assert g.root_of(cur)==g.root_of(initial)
    print(json.dumps(dict(scope='independent fixture draw, native proof checks and exact zero-root incremental replay',selected_members_checked=checked,root_matched=True,common_fault_domain_refused=True,zero_root_atomic_edits=16,zero_root_restored=True),indent=2))
if __name__=='__main__':main()
