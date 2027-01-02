"""Research bulk construction of the exact native counted Patricia root.
No new consensus algorithm, no deployed population, not a proof of operator independence."""
import bisect,hashlib,json,sys,time,gc
from cryptogenesis import validator_registry as vr,codec
import group_counted_committee as g
def from_sorted_leaves(leaves):
    if not leaves:return vr.ValidatorRegistry()
    leaves.sort(key=lambda l:l.key)
    keys=[x.key for x in leaves]
    g.require(all(a!=b for a,b in zip(keys,keys[1:])),'duplicate registry slot')
    def build(a,b):
        if b-a==1:return leaves[a]
        bit=(keys[a]^keys[b-1]).bit_length()-1
        split=(keys[a]>> (bit+1) << (bit+1))+(1<<bit)
        m=bisect.bisect_left(keys,split,a,b)
        g.require(a<m<b,'canonical compact split')
        return vr._branch(bit,build(a,m),build(m,b))
    return vr.ValidatorRegistry(build(0,len(leaves)))
def make(n,groups):
    global_leaves=[];inner_leaves={};members={}
    for i in range(n):
        op=i%groups if i<groups else (0 if i%4==0 else (i*i//97)%groups)
        r=g.record(i,op);leaf=vr._leaf(r)
        global_leaves.append(leaf);inner_leaves.setdefault(r['operator'],[]).append(leaf);members[r['role']]=r
    g.require(len(inner_leaves)==groups,'groups')
    glob=from_sorted_leaves(global_leaves)
    inner={op:from_sorted_leaves(xs)for op,xs in inner_leaves.items()}
    outer=from_sorted_leaves([vr._leaf(g.group_record(op,r.summary))for op,r in inner.items()])
    return (glob,outer,inner,members)
def verify_root_without_tree(leaves):
    # Independent iterative stack of exact leaf commitments, native canonical hash
    # function applied without using _branch or constructing persistent nodes.
    leaves=sorted(leaves,key=lambda a:a.key);keys=[x.key for x in leaves]
    if not leaves:return dict(count=0,root=vr.EMPTY)
    work=[(0,len(leaves),False)];done=[]
    while work:
        a,b,combine=work.pop()
        if b-a==1:done.append((1,leaves[a].commitment));continue
        bit=(keys[a]^keys[b-1]).bit_length()-1
        threshold=(keys[a]>>(bit+1)<<(bit+1))+(1<<bit)
        m=bisect.bisect_left(keys,threshold,a,b)
        g.require(a<m<b,'split')
        if combine:
            nr,r=done.pop();nl,l=done.pop()
            done.append((nl+nr,codec.digest(vr.BRANCH_DOMAIN,[bit,nl,l,nr,r])))
        else:work.extend([(a,b,True),(m,b,False),(a,m,False)])
    g.require(len(done)==1,'root')
    count,root=done[0];return dict(count=count,root=root)
def main():
    n=int(sys.argv[1]);groups=int(sys.argv[2]);start=time.monotonic();state=make(n,groups)
    build_s=time.monotonic()-start
    print('BULK_BUILT',n,round(build_s,2),file=sys.stderr,flush=True)
    glob,outer,inner,members=state;root=g.root_of(state)
    expect=verify_root_without_tree([vr._leaf(r)for r in members.values()])
    g.require(root['global_registry']==expect,'independent root check')
    for op,ir in inner.items():
        # Read actual compact leaves via rank proofs, not built order; independent hash root.
        leaves=[vr._leaf(ir.prove(j)['member'])for j in range(ir.summary['count'])]
        g.require(verify_root_without_tree(leaves)==ir.summary,'independent inner roots')
    g.require(verify_root_without_tree([vr._leaf(g.group_record(op,r.summary))for op,r in inner.items()])==outer.summary,'independent outer root check')
    print('BULK_INDEPENDENT_RECONSTRUCTION',n,round(time.monotonic()-start,2),file=sys.stderr,flush=True)
    matches=None
    if n in (10000,100000):
        existing=json.load(open(f'GROUP-COUNTED-COMMITTEE-{n}.json'));g.require(root==existing['root'],'prior incremental root equivalence');matches=True
    rows=[]
    for size in (20,64,128):
        params=dict(size=size,chain_id=codec.digest('example-chain',n),parent=codec.digest('example-parent',groups),policy=codec.digest('research-group-policy',1),epoch=1,seed=hashlib.sha256(f'{n}-{size}'.encode()).hexdigest())
        rr,proofs=g.select(state,**params)
        p=g.pack(proofs);selected=g.verify(rr,g.unpack(p,size),minimum_domains=size,**params)
        g.require(len({a['operator']for a in selected})==size,'distinct')
        raw,accepted=g.raw_size(proofs);ordinary=[glob.prove(i)for i in vr.committee_ordinals(glob.summary,**params)]
        ordinary_raw,_=g.raw_size(ordinary)
        rows.append(dict(committee=size,packed_bytes=len(p),raw_bytes=raw,raw_native_profile_accepted=accepted,ordinary_bytes=ordinary_raw,unique_operator_labels=size))
    print(json.dumps(dict(scope='synthetic bulk counted registry with exact native hash semantics; no actual enrollment or field independence',population=n,groups=groups,root=root,root_matches_prior_incremental=matches,independent_all_global_inner_outer_roots=True,build_s=round(build_s,3),elapsed_s=round(time.monotonic()-start,3),rows=rows),indent=2))
if __name__=='__main__':main()
