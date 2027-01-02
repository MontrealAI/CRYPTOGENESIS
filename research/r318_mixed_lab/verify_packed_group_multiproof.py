"""Separate parser for dictionary proof envelopes. Reconstructs exact original
member proofs, recomputes selected ranks independently and uses native verifier.
"""
import base64,hashlib,json,struct,sys
from cryptogenesis import codec,validator_registry as vr
import group_counted_committee as g
import bulk_group_registry as bulk
import packed_group_multiproof as d
from verify_group_counted_committee import alternate_outer,alternate_inner

def check(wire,size,root,params):
    x=json.loads(wire)
    assert x['schema']=='research-operator-group-dictionary/1'
    parts=tuple(base64.b64decode(c,validate=True) for c in x['dict'])
    assert all(len(c)==196560 for c in parts[:-1])
    assert len(parts[-1])<=196560 and all(len(c)%104==0 for c in parts)
    raw=b''.join(parts)
    tokens=list(struct.iter_unpack('>Q48s48s',raw))
    assert len(tokens)==len(set(tokens)) and tokens==sorted(tokens)
    width=max(1,((len(tokens)-1).bit_length()+7)//8)
    used=set();proofs=[]
    def path(encoded):
        b=base64.b64decode(encoded,validate=True)
        assert len(b)%(width+1)==0 and len(b)//(width+1)<=256
        result=[]
        for i in range(0,len(b),width+1):
            j=int.from_bytes(b[i+1:i+width+1],'big')
            assert j<len(tokens);used.add(j);count,p,q=tokens[j]
            result.append([b[i],count,p.hex()+':'+q.hex()])
        return result
    assert len(x['rows'])==size
    assert [row['group_rank'] for row in x['rows']]==alternate_outer(root['group_registry'],params)
    for row in x['rows']:
        member=row['member'];op=member['operator']
        assert row['inner_rank']==alternate_inner(op,row['inner'],root,params)
        gproof=dict(ordinal=row['group_rank'],member=g.group_record(op,row['inner']),path=path(row['group_path']))
        iproof=dict(ordinal=row['inner_rank'],member=member,path=path(row['inner_path']))
        rproof=dict(ordinal=row['global_rank'],member=member,path=path(row['global_path']))
        assert vr.verify_member(root['group_registry'],gproof,row['group_rank'])==gproof['member']
        assert vr.verify_member(row['inner'],iproof,row['inner_rank'])==member
        assert vr.verify_member(root['global_registry'],rproof,row['global_rank'])==member
        proofs.append(dict(group_proof=gproof,inner=row['inner'],inner_proof=iproof,global_proof=rproof))
    assert len(used)==len(tokens)
    assert len({p['inner_proof']['member']['operator'] for p in proofs})==size
    return proofs
def main():
    n=int(sys.argv[1]);groups=int(sys.argv[2]);state=bulk.make(n,groups);root=g.root_of(state);count=0;paths=0
    ref=json.load(open(f'DICTIONARY-GROUP-{n}.json'));assert ref['root']==root
    for size in (20,64,128):
        params=dict(size=size,chain_id=codec.digest('example-chain',n),parent=codec.digest('example-parent',groups),policy=codec.digest('research-group-policy',1),epoch=1,seed=hashlib.sha256(f'{n}-{size}'.encode()).hexdigest())
        r,proofs=g.select(state,**params);assert r==root
        wire=d.encode(proofs);actual=check(wire,size,root,params);assert actual==proofs
        assert len(wire)==next(r['dictionary_bytes'] for r in ref['rows'] if r['size']==size)
        count+=size;paths+=3*size
    print(json.dumps(dict(scope='independent parser, draw reconstruction and native membership checks',population=n,root=root,selected_records=count,verified_paths=paths,exact_original_encoding=True),indent=2))
if __name__=='__main__':main()
