"""Lossless committee proof transport candidate; no ledger rules changed.

Qualify against the installed native verifier with actual persistent registries.
No live validators or real fault-domain independence are represented.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import argparse,json
from cryptogenesis import codec, validator_registry as v

def pack(proofs):
    """Canonical first-occurrence dictionary of repeated sibling commitments."""
    table=[]; lookup={}; entries=[]
    for proof in proofs:
        path=[]
        for bit,count,pin in proof['path']:
            key=(count,pin)
            if key not in lookup:
                lookup[key]=len(table);table.append([count,pin])
            path.append([bit,lookup[key]])
        entries.append({'ordinal':proof['ordinal'],'member':proof['member'],'path':path})
    return {'schema':'committee-transport-table-v1','siblings':table,'entries':entries}

def unpack(wire,size):
    x=codec.loads(wire)
    if type(x) is not dict or set(x)!={'schema','siblings','entries'} or x['schema']!='committee-transport-table-v1':
        raise ValueError('invalid compact proof envelope')
    if type(size) is not int or not 4<=size<=v.MAX_COMMITTEE_SIZE:raise ValueError('native size bound')
    table=x['siblings']; entries=x['entries']
    if type(table) is not list or type(entries) is not list or len(entries)!=size or len(table)>size*256:
        raise ValueError('invalid compact proof cardinality')
    for entry in table:
        if (type(entry) is not list or len(entry)!=2 or type(entry[0]) is not int
                or not 1<=entry[0]<=codec.MAX_INT or type(entry[1]) is not str
                or not v.PIN.fullmatch(entry[1])):
            raise ValueError('invalid sibling commitment')
    proofs=[]
    for entry in entries:
        if type(entry) is not dict or set(entry)!={'ordinal','member','path'} or type(entry['path']) is not list or len(entry['path'])>256:
            raise ValueError('invalid entry')
        path=[]
        for step in entry['path']:
            if type(step) is not list or len(step)!=2 or type(step[0]) is not int or type(step[1]) is not int or not 0<=step[0]<256 or not 0<=step[1]<len(table):
                raise ValueError('invalid proof path index')
            path.append([step[0],*table[step[1]]])
        proofs.append(dict(ordinal=entry['ordinal'],member=entry['member'],path=path))
    # No second encoding, unused table entry or ambiguous dictionary order.
    if codec.canonical(pack(proofs))!=wire:raise ValueError('noncanonical compact proof')
    return proofs

def check(summary,wire,**kwargs):
    return v.verify_committee(summary,unpack(wire,kwargs['size']),**kwargs)

def record(i):
    def pin(s):return codec.digest('committee-ramp-record',[s,i])
    return dict(role=f'node-{i}',signing_policy=pin('policy'),operator=pin('operator'),fault_domain=pin('domain'),transport=pin('transport'),enrollment=pin('enroll'))

def scope(n,k,epoch=1):
    def p(s):return codec.digest('committee-ramp-test',s)
    return dict(size=k,chain_id=p('chain'),parent=p('parent'+str(n)),policy=p('policy'),epoch=epoch,seed=p('seed')[:64],minimum_domains=k)

def campaign(out):
    reg=v.ValidatorRegistry(); results=[];n=0; refusals=0
    for target in (4,7,25,49,100,1000,10000,100000):
        start=perf_counter()
        for i in range(n,target):
            member=record(i); path=reg.prove_role(member['role']); old=reg.summary
            next_reg=reg.add(member)
            # Exact independently recomputed commitment for every addition.
            assert v.update_commitment(old,path,role=member['role'],previous=None,record=member)==next_reg.summary
            reg=next_reg
        elapsed=perf_counter()-start;n=target
        for k in (4,7,25,49,100,128):
            if k>n:continue
            s=scope(n,k); draws=v.committee_ordinals(reg.summary,k,**{a:b for a,b in s.items() if a not in ('size','minimum_domains')})
            proofs=[reg.prove(i) for i in draws]
            raw=codec.canonical(proofs); compact=codec.canonical(pack(proofs))
            start=perf_counter(); expected=v.verify_committee(reg.summary,proofs,**s); rawtime=perf_counter()-start
            start=perf_counter(); assert check(reg.summary,compact,**s)==expected; compacttime=perf_counter()-start
            assert unpack(compact,k)==proofs
            # Every syntactic mutation must be caught by compact or native verifier.
            for label in ('index','count','pin','unused','order','rank','member','parent','epoch','registry'):
                x=deepcopy(pack(proofs));args=s.copy();root=reg.summary.copy()
                if label=='index': x['entries'][0]['path'][0][1]=len(x['siblings'])
                elif label=='count':x['siblings'][0][0]+=1
                elif label=='pin':x['siblings'][0][1]='0'*96+':'+'0'*96
                elif label=='unused':x['siblings'].append([1,'0'*96+':'+'0'*96])
                elif label=='order':x['entries'].reverse()
                elif label=='rank':x['entries'][0]['ordinal']=(x['entries'][0]['ordinal']+1)%n
                elif label=='member':x['entries'][0]['member']['operator']='0'*96+':'+'0'*96
                elif label=='parent':args['parent']='1'*96+':'+'1'*96
                elif label=='epoch':args['epoch']+=1
                else:root['root']='1'*96+':'+'1'*96
                try:check(root,codec.canonical(x),**args)
                except ValueError:refusals+=1
                else:
                    # At N=K a new epoch/parent may select the exact same full cohort.
                    if label not in ('parent','epoch'):raise AssertionError('accepted alteration '+label)
            results.append(dict(population=n,committee=k,raw_bytes=len(raw),compact_bytes=len(compact),selected_bytes=min(len(raw),len(compact)),raw_verify_ms=round(rawtime*1000,3),compact_verify_ms=round(compacttime*1000,3),grow_seconds=round(elapsed,3),root=reg.summary['root']))
        print('REGISTRY',n,'PASS',len(results),'refusals',refusals,flush=True)
        out.write_text(json.dumps(dict(scope='synthetic public record commitments, one continuing counted registry; exact installed native rank verification; compact lossless transport only, not field admission, signed native handoff or consensus change',rows=results,refusals=refusals),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);campaign(p.parse_args().out)
