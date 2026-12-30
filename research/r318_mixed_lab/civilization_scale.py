"""CIVILIZATION SCALE Ω: auditable gradual-ramp model, NOT actual users or USD revenue.

No external expenditure, network activation or real monetary allocation.
Source atlas includes prior independently inspectable aggregate results. Native
certificate sample is separately provided by the signed dynamic R3.18 lab.
"""
import argparse,json,hashlib
from pathlib import Path
from fractions import Fraction
from itertools import product
from collections import Counter
from decimal import Decimal
from cryptogenesis import codec,ledger

def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):
    return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frac_int(n,p,q=100):return n*p//q

def interval_population(n,atoms):
    # Explicitly hypothetical prefunding, not an authorized SOV reserve transfer.
    share,remainder=divmod(atoms,n)
    def allocation(lo,hi):
        return (hi-lo)*share+max(0,min(hi,remainder)-lo)
    # Nonoverlapping identity ranges and four independent terminal states.
    ends=[0,frac_int(n,45),frac_int(n,65),frac_int(n,90),n]
    names=['paid','returned','held','unspent']
    rows=[dict(state=k,start=a,end=b,count=b-a,atoms=allocation(a,b)) for k,a,b in zip(names,ends,ends[1:])]
    need(sum(x['count'] for x in rows)==n and sum(x['atoms'] for x in rows)==atoms,'RANGE_CONSERVATION')
    need(ends==sorted(ends),'RANGE_ORDER')
    return rows

def model(atlas,sample):
    old=read(atlas);cols=old['columns'];records=[dict(zip(cols,r,strict=True)) for r in old['rows']]
    atlas_population=[r for r in records if r['population']=='1000000000000']
    need(len(atlas_population)==36,'1T_PRIOR_ROSTER')
    # Preserve exact result labels without inventing throughput measurements.
    status=Counter(r[cols[-1]] for r in atlas_population)
    case=read(sample);s=case['native_block']
    certificate_bytes=len(codec.canonical(s['certificate']))
    full_bytes=len(codec.canonical(case));native_q=len(s['certificate'])
    need(native_q==3,'UNEXPECTED_SAMPLE')
    pq_raw=3309+17088
    max_native=codec.MAX_INT
    supply=10**18
    nodes=[4,7,25,49,100,1000,10000,100000,1000000,10000000]
    consensus=[]
    for n in nodes:
        q=2*n//3+1
        raw=q*pq_raw
        # Mathematical lower bound only. No claim that this is preferred protocol design.
        consensus.append(dict(validator_capable_full_nodes=n,all_seat_quorum=q,
            raw_dual_signature_bytes_per_flat_certificate=raw,estimated_sample_scaled_certificate_bytes=(certificate_bytes*q+native_q-1)//native_q,
            full_round_seal_replication_bytes_across_all_nodes_per_sample=full_bytes*n,
            actual_this_count_tested_here=False,
            note='flat all-seat quorum comparison, not a required architecture or claimed supported capacity'))
    # Separate illustrative active group capacities. The full nodes can still
    # independently verify admitted evidence; selection and independence need actual proof.
    committee=[]
    N=10000000
    for active in (4,7,25,49,100,1000):
        q=2*active//3+1
        # Conservative ceil partition arithmetic, not real disjoint committee admission.
        groups=(N+active-1)//active
        committee.append(dict(full_nodes=N,hypothetical_active_group_size=active,quorum=q,
            hypothetical_group_count=groups,raw_dual_signature_bytes_per_group_certificate=q*pq_raw,
            note='arithmetic only; admission, disjoint custody, committee selection, cross-domain settlement and finality not demonstrated'))
    populations=[100,1000,10000,100000,1000000,10000000,100000000,1000000000,10000000000,100000000000,1000000000000]
    ecosystem_atoms=150000000*10**9
    accounts=[]
    for n in populations:
        rows=interval_population(n,ecosystem_atoms)
        accounts.append(dict(logical_participants=n,allocation_atoms=ecosystem_atoms,rows=rows,
                   ideal_uniform_atoms_per_identity=ecosystem_atoms//n,
                   real_authorization=False))
    checks=0
    for n in (100,1000,10000):
        for total in (n-1,n+113,1000000001,ecosystem_atoms):
            rows=interval_population(n,total);q,rem=divmod(total,n)
            explicit=Counter();counts=Counter()
            for row in rows:
                for i in range(row['start'],row['end']):
                    explicit[row['state']]+=q+int(i<rem);counts[row['state']]+=1
            for row in rows:
                need(explicit[row['state']]==row['atoms'] and counts[row['state']]==row['count'],'EXPLICIT_DIFFERENTIAL');checks+=2
    # USD cents are explicitly a scenario input, not SOV nor forecast.
    opportunity=15*10**15*100
    values=[]
    for capture,collection,cost in product((1,10,25,50),(50,80,100),(20,70,110)):
        offered=frac_int(opportunity,capture);received=frac_int(offered,collection)
        modeled_cost=frac_int(offered,cost)
        unpaid_or_refused=offered-received
        net=received-modeled_cost
        need(offered==received+unpaid_or_refused and received==modeled_cost+net,'MONEY_IDENTITY')
        values.append(dict(capture_percent=capture,collected_percent=collection,full_cost_percent_of_hypothetical_gross=cost,
                       modeled_gross_usd_cents=str(offered),modeled_collected_usd_cents=str(received),
                       uncollected_or_refused_usd_cents=str(unpaid_or_refused),assumed_modeled_complete_cost_usd_cents=str(modeled_cost),
                       conditional_net_usd_cents=str(net),actual_revenue=None))
    return dict(schema='sovereign-civilization-scale-ramp/1',scope='deterministic modeled arithmetic and prospective resource bounds; no actual large population, validators or productive value capture',
        source_atlas_sha256=sha(atlas),source_atlas_1T_cases=len(atlas_population),source_atlas_1T_labels=dict(status),
        sample_seal_sha256=sha(sample),sample_native_certificate_bytes=certificate_bytes,sample_seal_bytes=full_bytes,
        sample_native_quorum=native_q,raw_dual_signature_bytes=pq_raw,current_native_signed_integer_max=max_native,current_native_wire_max=codec.MAX_BYTES,
        starting_native_supply_atoms=supply,full_node_ramp=consensus,hypothetical_committee_comparisons=committee,
        participant_ramp=accounts,explicit_small_population_comparisons=checks,value_cases=values,
        qualification_disposition='MODEL_ONLY; actual incremental load, resource costs, custody, settlement, economics, lawful authority and parity remain individually unqualified')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('atlas',type=Path);p.add_argument('sample',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();r=model(a.atlas,a.sample);a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
    print('MODEL',len(r['participant_ramp']),'populations',len(r['full_node_ramp']),'node sizes',len(r['value_cases']),'economic stresses',r['explicit_small_population_comparisons'],'independent small-scale comparisons')
