"""Research-only deduplication of authenticated group/member paths.

The native counted verifier is unchanged. This encodes every original proof
losslessly; it is NOT a new consensus rule, certificate, or field deployment.
"""
import base64,hashlib,json,time,sys
from copy import deepcopy
from cryptogenesis import codec,validator_registry as vr
import group_counted_committee as g
import bulk_group_registry as bulk

SCHEMA='research-operator-group-dictionary/1'
def require(v,msg):
    if not v:raise ValueError(msg)
def b64(b):return base64.b64encode(b).decode('ascii')
def unb64(s):
    require(type(s) is str,'base64 type')
    b=base64.b64decode(s,validate=True)
    require(b64(b)==s,'canonical base64')
    return b
def token(count,pin):
    require(type(count) is int and 1<=count<=codec.MAX_INT and vr.PIN.fullmatch(pin),'sibling')
    return count.to_bytes(8,'big')+bytes.fromhex(pin.replace(':',''))
def untoken(t):
    require(len(t)==104,'dictionary record')
    count=int.from_bytes(t[:8],'big');p=t[8:].hex()
    require(1<=count<=codec.MAX_INT,'count')
    return count,p[:96]+':'+p[96:]
CHUNK=(codec.MAX_STRING//4*3)//104*104
def chunks(raw):return [b64(raw[i:i+CHUNK]) for i in range(0,len(raw),CHUNK)]
def unchunks(xs):
    require(type(xs)is list and len(xs)<=((3*vr.MAX_COMMITTEE_SIZE*256*104+CHUNK-1)//CHUNK),'chunks')
    raw=b''.join(unb64(x) for x in xs)
    require(chunks(raw)==xs,'canonical chunking')
    return raw
def encode(proofs):
    # Canonical dictionary sorted by the exact binary (count, pair of digests).
    # No trust is placed in dictionary indexing. Full proof paths are rebuilt.
    original=codec.loads(g.pack(proofs))
    rows=original['rows']
    paths=('group_path','inner_path','global_path')
    decoded=[{k:g.decode_path(r[k]) for k in paths} for r in rows]
    table=sorted({token(count,pin) for r in decoded for k in paths for _,count,pin in r[k]})
    require(len(table)<=3*vr.MAX_COMMITTEE_SIZE*256,'table bound derived from path bounds')
    index={v:i for i,v in enumerate(table)}
    width=max(1,((len(table)-1).bit_length()+7)//8)
    for r,p in zip(rows,decoded,strict=True):
        for k in paths:
            r[k]=b64(b''.join(bytes([bit])+index[token(count,pin)].to_bytes(width,'big') for bit,count,pin in p[k]))
    return codec.canonical(dict(schema=SCHEMA,dict=chunks(b''.join(table)),rows=rows))

def decode(wire,size):
    obj=codec.loads(wire)
    require(type(obj) is dict and set(obj)=={'schema','dict','rows'} and obj['schema']==SCHEMA,'envelope')
    rows=obj['rows'];require(type(rows)is list and len(rows)==size and 4<=size<=vr.MAX_COMMITTEE_SIZE,'row count')
    raw=unchunks(obj['dict']);require(len(raw)%104==0 and len(raw)//104<=3*size*256,'dictionary size')
    table=[raw[i:i+104] for i in range(0,len(raw),104)]
    require(all(a<b for a,b in zip(table,table[1:])),'dictionary unique sorted')
    records=[untoken(t) for t in table];width=max(1,((len(table)-1).bit_length()+7)//8)
    paths=('group_path','inner_path','global_path');used=set()
    for r in rows:
        require(type(r)is dict and set(r)=={'group_rank','group_path','inner','member','inner_rank','inner_path','global_rank','global_path'},'row shape')
        for k in paths:
            path=unb64(r[k]);require(len(path)%(width+1)==0 and len(path)//(width+1)<=256,'path length')
            out=[]
            for i in range(0,len(path),width+1):
                bit=path[i];j=int.from_bytes(path[i+1:i+width+1],'big');require(j<len(records),'dictionary index')
                used.add(j);count,pin=records[j];out.append([bit,count,pin])
            r[k]=g.encode_path(out)
    require(len(used)==len(table),'unused dictionary record')
    reconstructed=g.unpack(codec.canonical(dict(schema='research-operator-group-packed/1',rows=rows)),size)
    require(encode(reconstructed)==wire,'canonical dictionary roundtrip')
    return reconstructed

def validate(state,population,groups):
    root=g.root_of(state);rows=[];refusals=[]
    def reject(name,fn):
        try:fn()
        except (ValueError,codec.CodecError,OverflowError):refusals.append(name)
        else:raise AssertionError(name)
    for size in (20,64,128):
        params=dict(size=size,chain_id=codec.digest('example-chain',population),parent=codec.digest('example-parent',groups),policy=codec.digest('research-group-policy',1),epoch=1,seed=hashlib.sha256(f'{population}-{size}'.encode()).hexdigest())
        r,proofs=g.select(state,**params)
        require(r==root,'root')
        ordinary=g.pack(proofs);wire=encode(proofs)
        restored=decode(wire,size)
        require(restored==proofs,'exact original proofs')
        require(g.verify(root,restored,minimum_domains=size,**params)==g.verify(root,proofs,minimum_domains=size,**params),'unchanged native rank verification')
        d=codec.loads(wire);table=unchunks(d['dict']);n=len(table)//104
        ref_count=sum(len(p[k]['path']) for p in proofs for k in ('group_proof','inner_proof','global_proof'))
        require(n<=ref_count,'dictionary cardinality')
        for bad,label in [
            (dict(d,dict=chunks(table+table[:104])),'duplicate dictionary'),
            (dict(d,dict=chunks(table[104:]+table[:104])),'reordered dictionary'),
            (dict(d,dict=chunks(table[:-1])),'truncated dictionary'),
            (dict(d,dict=[d['dict'][0]+'=',*d['dict'][1:]]),'noncanonical base64'),
            (dict(d,dict=[b64(table[:104]),*chunks(table[104:])]),'noncanonical chunk boundary'),
            (dict(d,rows=d['rows'][:-1]),'omitted group'),
            (dict(d,rows=[d['rows'][1],d['rows'][0],*d['rows'][2:]]),'reordered group'),
        ]:
            if label=='reordered group':
                reject(label,lambda:g.verify(root,decode(codec.canonical(bad),size),**params))
            else:reject(label,lambda:decode(codec.canonical(bad),size))
        a=deepcopy(d);a['rows'][0]['global_path']=b64(bytes([0])+b'\xff'*max(1,((n-1).bit_length()+7)//8))
        reject('invalid dictionary index',lambda:decode(codec.canonical(a),size))
        a=deepcopy(d);a['rows'][0]['global_rank']+=1
        reject('mutated global rank',lambda:g.verify(root,decode(codec.canonical(a),size),**params))
        reject('stale epoch',lambda:g.verify(root,restored,**dict(params,epoch=2)))
        rows.append(dict(size=size,old_packed_bytes=len(ordinary),dictionary_bytes=len(wire),total_path_steps=ref_count,unique_siblings=n,byte_saving=len(ordinary)-len(wire),exact_native_proofs=True))
    return dict(population=population,groups=groups,root=root,rows=rows,refusal_count=len(refusals),refusal_classes=sorted(set(refusals)),scope='synthetic registry proof encoding only; native verifier unchanged; not full certificate or field qualification')
def main():
    pop=int(sys.argv[1]);groups=int(sys.argv[2]);start=time.monotonic()
    state=bulk.make(pop,groups)
    expected=json.load(open(f'BULK-GROUP-{pop}.json'))['root']
    require(g.root_of(state)==expected,'exact previous independently verified roots')
    print('BUILT',pop,round(time.monotonic()-start,2),file=sys.stderr,flush=True)
    result=validate(state,pop,groups);result['elapsed_s']=round(time.monotonic()-start,3)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
