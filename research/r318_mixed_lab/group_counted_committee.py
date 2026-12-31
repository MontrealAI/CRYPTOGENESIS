"""Research-only two-level counted selection: one sampled authenticated operator label per seat.
Not a native consensus change or proof that labels represent independent actors.
"""
from collections import Counter
from hashlib import sha256,sha3_256
import json,time,random,sys,base64
from cryptogenesis import validator_registry as vr,codec
SCHEMA='research-operator-groups/1'
def require(v,msg):
    if not v:raise ValueError(msg)
def group_role(operator):
    require(vr.PIN.fullmatch(operator) is not None,'operator')
    return 'g'+sha256(operator.encode('ascii')).hexdigest()[:63]
def group_record(operator,inner):
    # Outer records are domain-separated *index leaves*, never validators or
    # signing policies admitted to a native roster.
    require(inner['count']>0,'empty group')
    return dict(role=group_role(operator),operator=operator,
        signing_policy=codec.digest('research/operator-group-inner/1',inner),
        fault_domain=codec.digest('research/operator-group-index-domain/1',operator),
        transport=codec.digest('research/operator-group-not-transport/1',operator),
        enrollment=codec.digest('research/operator-group-not-enrollment/1',operator))
def bundle(global_summary,outer_summary):
    return dict(schema=SCHEMA,global_registry=global_summary,group_registry=outer_summary)
def build(records):
    glob=vr.ValidatorRegistry();inner={};outer=vr.ValidatorRegistry();members={}
    for record in records:
        require(record['role'] not in members,'duplicate role')
        members[record['role']]=record
        op=record['operator'];glob=glob.add(record);inner[op]=inner.get(op,vr.ValidatorRegistry()).add(record)
    for op,v in sorted(inner.items()):
        outer=outer.add(group_record(op,v.summary))
    require(sum(v.summary['count'] for v in inner.values())==glob.summary['count'],'member count')
    return glob,outer,inner,members
def root_of(state):return bundle(state[0].summary,state[1].summary)
def inner_rank(group,inner,*,root,chain_id,parent,policy,epoch,seed,size):
    # Independent rejection sampling scoped to a selected group and both roots.
    prior=b'CRYPTOGENESIS/research/operator-group-member-draw/1\0'+codec.canonical(dict(group=group,inner=inner,root=root,chain_id=chain_id,parent=parent,policy=policy,epoch=epoch,seed=seed,size=size))+b'\0'
    n=inner['count'];require(type(n) is int and n>0,'inner count')
    top=(1<<256)-(1<<256)%n
    for i in range(8):
        x=int.from_bytes(sha3_256(prior+bytes([i])).digest(),'big')
        if x<top:return x%n
    raise ValueError('bounded unbiased draw failed; no reroll')
def select(state,*,size,chain_id,parent,policy,epoch,seed):
    glob,outer,inner,_=state;root=root_of(state)
    params=dict(chain_id=chain_id,parent=parent,policy=policy,epoch=epoch,seed=seed,size=size)
    ords=vr.committee_ordinals(root['group_registry'],**params)
    proofs=[]
    for i in ords:
        gp=outer.prove(i);op=gp['member']['operator'];group=inner[op]
        j=inner_rank(op,group.summary,root=root,**params);ip=group.prove(j)
        rp=glob.prove_role(ip['member']['role'])
        proofs.append(dict(group_proof=gp,inner=group.summary,inner_proof=ip,global_proof=rp))
    return root,proofs
def verify(root,proofs,*,size,chain_id,parent,policy,epoch,seed,minimum_domains=1):
    require(root.keys()=={'schema','global_registry','group_registry'} and root['schema']==SCHEMA,'root schema')
    require(type(proofs) is list and len(proofs)==size and 1<=minimum_domains<=size,'size')
    require(root['group_registry']['count']<=root['global_registry']['count'],'group count')
    params=dict(chain_id=chain_id,parent=parent,policy=policy,epoch=epoch,seed=seed,size=size)
    ords=vr.committee_ordinals(root['group_registry'],**params);roles=set();operators=set();members=[]
    for i,p in zip(ords,proofs,strict=True):
        require(p.keys()=={'group_proof','inner','inner_proof','global_proof'},'proof shape')
        outer=vr.verify_member(root['group_registry'],p['group_proof'],i)
        op=outer['operator'];require(op not in operators and outer==group_record(op,p['inner']),'outer group binding')
        j=inner_rank(op,p['inner'],root=root,**params);record=vr.verify_member(p['inner'],p['inner_proof'],j)
        gp=p['global_proof'];global_record=vr.verify_member(root['global_registry'],gp,gp['ordinal'])
        require(record==global_record and record['operator']==op and record['role'] not in roles,'eligible record binding')
        operators.add(op);roles.add(record['role']);members.append(record)
    domains=Counter(m['fault_domain'] for m in members)
    require(len(domains)>=minimum_domains and max(domains.values())<=(size-1)//3,'fault domain bound')
    return tuple(members)
def encode_path(path):
    raw=bytearray();require(type(path) is list and len(path)<=256,'path')
    for bit,count,pin in path:
        require(type(bit) is int and 0<=bit<=255 and type(count) is int and 1<=count<=codec.MAX_INT and vr.PIN.fullmatch(pin),'step')
        raw+=bytes([bit])+count.to_bytes(8,'big')+bytes.fromhex(pin.replace(':',''))
    return base64.b64encode(raw).decode('ascii')
def decode_path(value):
    require(type(value) is str and len(value)<=35840,'path encoding')
    raw=base64.b64decode(value,validate=True);require(len(raw)%105==0 and len(raw)//105<=256,'path length')
    require(base64.b64encode(raw).decode('ascii')==value,'canonical path')
    out=[]
    for x in range(0,len(raw),105):
        count=int.from_bytes(raw[x+1:x+9],'big');require(1<=count<=codec.MAX_INT,'sibling count')
        q=raw[x+9:x+105].hex();out.append([raw[x],count,q[:96]+':'+q[96:]])
    return out
def pack(proofs):
    rows=[]
    for p in proofs:
        outer=p['group_proof'];inner=p['inner_proof'];glob=p['global_proof']
        require(inner['member']==glob['member'] and outer['member']==group_record(inner['member']['operator'],p['inner']),'redundant proof equivalence')
        rows.append(dict(group_rank=outer['ordinal'],group_path=encode_path(outer['path']),inner=p['inner'],member=inner['member'],inner_rank=inner['ordinal'],inner_path=encode_path(inner['path']),global_rank=glob['ordinal'],global_path=encode_path(glob['path'])))
    return codec.canonical(dict(schema='research-operator-group-packed/1',rows=rows))
def unpack(wire,size):
    d=codec.loads(wire)
    require(type(d) is dict and d.keys()=={'schema','rows'} and d['schema']=='research-operator-group-packed/1' and type(d['rows']) is list and len(d['rows'])==size and 4<=size<=vr.MAX_COMMITTEE_SIZE,'packed envelope')
    proofs=[]
    for a in d['rows']:
        require(type(a)is dict and a.keys()=={'group_rank','group_path','inner','member','inner_rank','inner_path','global_rank','global_path'},'packed entry')
        r=a['member'];g=group_record(r['operator'],a['inner'])
        proofs.append(dict(group_proof=dict(ordinal=a['group_rank'],member=g,path=decode_path(a['group_path'])),inner=a['inner'],inner_proof=dict(ordinal=a['inner_rank'],member=r,path=decode_path(a['inner_path'])),global_proof=dict(ordinal=a['global_rank'],member=r,path=decode_path(a['global_path']))))
    require(pack(proofs)==wire,'noncanonical packed encoding')
    return proofs
def raw_size(proofs):
    raw=json.dumps(proofs,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
    try: native=codec.canonical(proofs)==raw
    except codec.CodecError:native=False
    return len(raw),native
def edit_proof(state,record,add):
    glob,outer,inner,members=state;op=record['operator'];group=inner.get(op,vr.ValidatorRegistry())
    return dict(record=record,add=add,old_inner=group.summary,global_path=glob.prove_role(record['role']),group_path=group.prove_role(record['role']),outer_path=outer.prove_role(group_role(op)))
def verify_edit(root,p):
    require(root['schema']==SCHEMA and p.keys()=={'record','add','old_inner','global_path','group_path','outer_path'} and type(p['add']) is bool,'edit')
    r=p['record'];op=r['operator'];role=r['role'];old=p['old_inner'];oldgroup=group_record(op,old) if old['count'] else None
    oldmember=None if p['add'] else vr.member_commitment(r)
    next_record=r if p['add'] else None
    newglobal=vr.update_commitment(root['global_registry'],p['global_path'],role=role,previous=oldmember,record=next_record)
    newinner=vr.update_commitment(old,p['group_path'],role=role,previous=oldmember,record=next_record)
    # group existence and its exact inner root bound through native mutation proof
    newgroup=group_record(op,newinner) if newinner['count'] else None
    nextouter=vr.update_commitment(root['group_registry'],p['outer_path'],role=group_role(op),previous=None if oldgroup is None else vr.member_commitment(oldgroup),record=newgroup)
    require(nextouter['count']<=newglobal['count'] and (nextouter['count']==0)==(newglobal['count']==0),'edit count')
    return bundle(newglobal,nextouter)
def apply_edit(state,p):
    glob,outer,inner,members=state;inner=dict(inner);members=dict(members);r=p['record'];op=r['operator'];role=r['role'];old=inner.get(op,vr.ValidatorRegistry())
    group=old.add(r) if p['add'] else old.retire(role,vr.member_commitment(r))
    if p['add']:glob=glob.add(r);members[role]=r
    else:glob=glob.retire(role,vr.member_commitment(r));del members[role]
    if old.summary['count']==0:outer=outer.add(group_record(op,group.summary))
    elif group.summary['count']==0:outer=outer.retire(group_role(op),vr.member_commitment(group_record(op,old.summary)))
    else:outer=outer.replace(group_record(op,group.summary),vr.member_commitment(group_record(op,old.summary)))
    if group.summary['count']:inner[op]=group
    else:del inner[op]
    nextstate=(glob,outer,inner,members)
    require(root_of(nextstate)==verify_edit(root_of(state),p),'independent path update')
    return nextstate
def record(i,owner,domain=None):
    return dict(role=f'validator-{i}',signing_policy=codec.digest('fixture-policy',i),operator=codec.digest('fixture-owner',owner),fault_domain=codec.digest('fixture-domain',owner if domain is None else domain),transport=codec.digest('fixture-transport',i),enrollment=codec.digest('fixture-enrollment',i))
def test(population,groups):
    # Deterministic unequal membership: first groups have more synthetic identities.
    records=[record(i,i%groups if i<groups else (0 if i%4==0 else (i*i//97)%groups)) for i in range(population)]
    start=time.monotonic();state=build(records);built=time.monotonic()-start
    root=root_of(state);require(root['global_registry']['count']==population and root['group_registry']['count']==groups,'counts')
    # Rebuild reverse order and exact root identity (same canonical native compact trees).
    reverse=build(reversed(records));require(root_of(reverse)==root,'order-independent reconstruction')
    del reverse
    from copy import deepcopy
    refusals=[];rows=[]
    def reject(name,fn):
        try:fn()
        except ValueError:refusals.append(name)
        else:raise AssertionError(name)
    for size in [n for n in (20,64,128) if n<=groups]:
        p=dict(size=size,chain_id=codec.digest('example-chain',population),parent=codec.digest('example-parent',groups),policy=codec.digest('research-group-policy',1),epoch=1,seed=sha256(f'{population}-{size}'.encode()).hexdigest())
        rr,proofs=select(state,**p);members=verify(rr,proofs,minimum_domains=size,**p)
        require(len({m['operator'] for m in members})==size,'duplicate actor label')
        # scope mutation, alternate rank, incorrect roots, cross-group member, omitted proof, forged count.
        p2=deepcopy(proofs);p2[0]['inner']['count']+=1
        reject('mutated inner count',lambda:verify(rr,p2,**p))
        p2=deepcopy(proofs);p2[0]['inner_proof']=deepcopy(p2[1]['inner_proof'])
        reject('cross-group inner substitution',lambda:verify(rr,p2,**p))
        p2=deepcopy(proofs);p2[0]['global_proof']=deepcopy(p2[1]['global_proof'])
        reject('cross-group global substitution',lambda:verify(rr,p2,**p))
        reject('omitted group',lambda:verify(rr,proofs[:-1],**p))
        reject('replayed epoch',lambda:verify(rr,proofs,**dict(p,epoch=2)))
        p2=deepcopy(proofs);p2[0],p2[1]=p2[1],p2[0]
        reject('alternate selected rank',lambda:verify(rr,p2,**p))
        ords=vr.committee_ordinals(root['global_registry'],**p)
        ordinary=[state[0].prove(i) for i in ords]
        raw,raw_native=raw_size(proofs);ordinary_raw,ordinary_native=raw_size(ordinary)
        packed=pack(proofs);unpacked=unpack(packed,size)
        require(unpacked==proofs and verify(rr,unpacked,minimum_domains=size,**p)==members,'lossless bounded pack')
        broken=codec.loads(packed);broken['rows'][0]['inner_path']+='A'
        reject('malformed packed path',lambda:unpack(codec.canonical(broken),size))
        broken=codec.loads(packed);broken['rows'][0]['global_rank']+=1
        reject('packed wrong global rank',lambda:verify(rr,unpack(codec.canonical(broken),size),**p))
        ordinary_owners=Counter(x['member']['operator']for x in ordinary)
        rows.append(dict(size=size,proof_bytes_raw=raw,raw_native_codec_accepted=raw_native,packed_proof_bytes=len(packed),packed_native_codec_accepted=True,ordinary_proof_bytes=ordinary_raw,ordinary_native_codec_accepted=ordinary_native,ordinary_distinct_label_count=len(ordinary_owners),ordinary_max_common_owner=max(ordinary_owners.values()),distinct_group_labels=len({m['operator']for m in members}),qualified_field_independence=False))
    # Atomic existing and new groups, retire both, restore exact root.
    additions=(record(population+1,0),record(population+2,groups+1))
    current=state
    for r in additions:
        ep=edit_proof(current,r,True)
        nextstate=apply_edit(current,ep)
        altered=deepcopy(ep);altered['old_inner']['count']+=1
        reject('forged predecessor group count',lambda:verify_edit(root_of(current),altered))
        current=nextstate
    for r in reversed(additions):
        ep=edit_proof(current,r,False);current=apply_edit(current,ep)
    require(root_of(current)==root,'exact restoration')
    # No election if intentionally insufficient number of groups, even if node identities abound.
    p=dict(size=groups+1,chain_id=codec.digest('example-chain',population),parent=codec.digest('example-parent',groups),policy=codec.digest('research-group-policy',1),epoch=1,seed=sha256(b'insufficient').hexdigest())
    reject('insufficient groups no redraw',lambda:select(state,**p))
    return dict(population=population,groups=groups,distinct_role_commitments=population,root=root,reconstructed_reverse_order=True,actual_native_counted_proofs=True,atomic_edits=4,rows=rows,refusals=refusals,build_seconds=round(built,3),scope='synthetic registry labels only')
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 10000
    groups=int(sys.argv[2]) if len(sys.argv)>2 else 1000
    print(json.dumps(test(n,groups),indent=2))
