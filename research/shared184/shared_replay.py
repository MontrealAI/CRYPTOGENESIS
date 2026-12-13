"""Cold public replay. No import from the producer, no wallets or private journals."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import (LIB, NS, PHASES, ComponentCrypto, StandardNativeLedger, build, c, check,
                    encode, leader, ledger, loads, native, pin, plan, rotating, schedule,
                    seal_for, selected, sha, validate, workload)
from qualification.unified_network import verify_certified
from cryptogenesis import validator_registry_governance as reg
import history


def inventory(root,embedded=False):
    files = {'launch.json','blocks.jsonl','finish.json'}
    check((embedded or {p.name for p in root.iterdir()}==files) and all((root/n).is_file()
          and not (root/n).is_symlink() for n in files),'unexpected public inventory')
    return pin({name:sha(root/name) for name in files})


def checked_fault(p,f,nodes,roles,h,anchor,votes):
    down = []
    live = list(range(len(nodes)))
    active = roles
    q = 2*len(roles)//3+1
    while len(active)>=q:
        down.append(live.pop())
        active = [r for r in roles if p['routes'][r][0] in live]
    head = leader(roles,0,h)
    expected = active if head in active else []
    def status(i,pid):
        return [i,pid,h-1,anchor['parent']]
    check(f['height']==h and f['down']==down and f['available']==active and
          f['prevoted']==expected and len(expected)<q and
          f['withheld']==dict.fromkeys(roles,'no verifying node') and
          f['halted']==[status(i,nodes[i]) for i in live] and
          f['refusals']==(['no verifying node']*(len(roles)-len(active))+
                          (['exact quorum required'] if expected else [])), 'quorum loss')
    check(f['stale']=='stale or foreign duty' and f['conflict']=='unapproved commitment'
          and f['retry']==[head,pin(votes['precommit'][head])],'signer recovery')
    check(f['recovery_ns']>=f['restart_ns']+f['halt_ns'] and min(f['restart_ns'],f['halt_ns'])>0,
          'recovery clock')
    old = set(nodes)
    for i,state in zip(down,f['rejoined'],strict=True):
        pid = state[1]
        check(state==status(i,pid) and pid not in old,'restart evidence')
        nodes[i] = pid


def replay(root,expected=None,*,embedded=False):
    digest = inventory(root,embedded)
    check(expected is None or digest==expected,'inventory drift')
    launch,end = c.read(root/'launch.json'),c.read(root/'finish.json')
    p = validate(launch['placement'])
    n,k = p['n'],p['committee']
    rotating_mode = n!=k
    rows,window = workload(launch['kind'],launch['repeat'])
    check(launch['build']==build() and launch['sites']==1 and window==launch['window']
          and launch['trace']==pin(rows),'build, site or workload')
    genesis,policies = launch['genesis'], launch['policies']
    chain = StandardNativeLedger(genesis,ComponentCrypto(LIB))
    if rotating_mode:
        balances,jobs = rotating.opening(chain,n,k)
    else:
        balances,jobs = native.model(genesis,n)
        check(policies==genesis['validators'],'genesis custody')
    check(set(policies)==set(p['routes']) and all(x['threshold']==2 and set(x['keys'])==native.FAMILIES
          for x in policies.values()) and len({pub for x in policies.values() for pub in x['keys'].values()})==2*n,
          'nonexclusive signing policies')
    nodes = [x[1] for x in launch['initial']]
    signers = [x[0] for x in launch['signers']]
    def processes():
        all_pids = nodes+signers
        check(len(nodes)==len(p['nodes']) and len(signers)==len(p['workers']) and
              all(type(pid) is int and pid>0 for pid in all_pids) and
              len(set(all_pids))==len(all_pids),'process overlap')
    processes()
    check(launch['initial']==[[i,pid,0,chain.tip] for i,pid in enumerate(nodes)],'node genesis')
    duties = [[] for _ in signers]
    journals = [{r:[] for r,(_,w) in p['routes'].items() if w==i} for i in range(len(signers))]
    records = [list() for _ in rows]
    active, included,performed, txids = set(),Counter(),Counter(),set()
    in_service = False
    service_blocks = 0
    loss = launch['kind']=='loss'
    if loss or launch['kind']=='fault':
        from common import placement
        check(p==placement(25,5,25),'wrong loss layout')
    fault = launch['kind']=='fault'
    check(bool(end['fault'])==(fault or loss),'missing fault evidence')
    with (root/'blocks.jsonl').open('rb') as tape:
        for line,(label,data) in zip(tape,schedule(p,rows),strict=True):
            record = loads(line)
            check(set(record)=={'body','anchor','states','votes','included','workers'}, 'unexpected record')
            body,anchor,votes = record['body'],record['anchor'],record['votes']
            h,tip = chain.height+1,ledger.block_id(body)
            roles = sorted(chain._state['validators'])
            check(chain.quorum==2*len(roles)//3+1 and all(policies[r]==chain._state['validators'][r]
                  for r in roles),'parent authority')
            absent=[]
            if loss and h==6:
                f=end['fault']
                absent=roles[4::5]
                check(f['height']==6 and f['down']==4 and f['absent']==absent and
                      f['old_pid']==nodes[4] and f['denied']==dict.fromkeys(absent,'no verifying node')
                      and f['online']==[[i,pid,h,tip] for i,pid in enumerate(nodes[:4])]
                      and f['stale']==dict.fromkeys(absent,'stale or foreign duty')
                      and 0<f['commit_ns']<f['recovery_ns'] and f['restart'][1] not in nodes
                      and f['restart']==[4,f['restart'][1],5,chain.tip],'missing live commit')
                nodes[4]=f['restart'][1]
                processes()
            voters=[r for r in roles if r not in absent]
            subset=([r for r in roles[5:]+roles[:5] if r not in absent][:17] if absent else selected(roles,h))
            check(record['included']==subset and len(subset)==chain.quorum and set(votes)==set(PHASES),
                  'certificate selection')
            check(record['workers']=={r:signers[p['routes'][r][1]] for r in voters},'signer placement')
            for i in {p['routes'][r][1] for r in roles}:
                duties[i].append([h,anchor,tip,roles])
            if fault and h==3:
                checked_fault(p,end['fault'],nodes,roles,h,anchor,votes)
                processes()
            check(record['states']==[[i,pid,h,tip] for i,pid in enumerate(nodes)],'replica convergence')
            extra = {}
            for phase,kind in enumerate(PHASES):
                expected_roles = [leader(roles,0,h)] if not phase else voters
                check(sorted(votes[kind])==expected_roles,'missing or extra duty')
                for r,pair in votes[kind].items():
                    check(set(pair)==native.FAMILIES,'signature families')
                    journals[p['routes'][r][1]][r].append([h,phase,tip,pin(pair)])
                    if phase and r not in subset:
                        packet = dict(validator=r,proposal=tip,kind=kind,signatures=pair)
                        if phase!=3:
                            packet['round'] = 0
                        extra.setdefault(r,[]).append(packet)
            seal = seal_for(anchor,body,votes,roles,absent)
            if absent:
                check(f['closed']=={r:[h,tip,pin(seal)] for r in absent}
                      and label=='work' and data[1][1]=='job_settle','wrong interrupted obligation')
            if rotating_mode:
                child,step = history.verify_step(chain,seal)
            else:
                child = verify_certified(chain,seal)
            if absent:
                # Native verifier authenticates the exact 17. Authenticate all
                # extra votes from the other three available validators too.
                from qualification.distributed_peer import check_packet
                from qualification.unified_rules import Routes
                rules=Routes(chain,[body],prepared_timeouts=True)
                for packets in extra.values():
                    for packet in packets:
                        check_packet(rules,packet,{tip:body})
                credited=set(voters)
                counts={phase:dict(performed=len(votes[phase]),included=1 if phase=='proposal' else len(subset))
                        for phase in PHASES}
            else:
                counts,credited = native.duties(chain,seal,extra)
            tx, = body['transactions']
            check(pin(tx) not in txids,'duplicate transaction')
            txids.add(pin(tx))
            if label=='work':
                in_service = True
                i,action = data
                # Independent W1 fee, escrow, role and balance model at every action.
                native.check_step(chain,seal,action,balances,jobs,certified=child)
                records[i].append(h)
            elif label=='sponsor':
                rotating.sponsor(chain,child,tx,native.names(n)[data],balances)
            elif label=='register':
                role = native.names(n)[data]
                check(step['operation']==reg.REGISTER and step['role']==role and
                      child._state[reg.FIELD][role]['key_fingerprints']==reg._fingerprints(
                          policies[role]['keys'].values()),'wrong registration')
            elif label=='commit':
                from cryptogenesis import native_committee_handoff as election
                check(step['operation']==election.COMMIT and
                      child._state[election.FIELD]['pending_entropy']['committee_size']==data,'draw')
            else:
                check(step['operation']==election.ROTATE and len(step['next_committee'])==data,'handoff')
            if in_service:
                active.update(credited)
                service_blocks+=1
                for kind,count in counts.items():
                    performed[kind]+=count['performed']
                    included[kind]+=count['included']
            chain = child
    check(launch['signers']==[[pid,sorted(journals[i]),pin(duties[i])]
                              for i,pid in enumerate(signers)],'independent assignment binding')
    check(end['journals']==journals,'journal mismatch')
    check(active==set(policies) and all(records),'incomplete coverage')
    check(not any(j['escrow'] for j in jobs.values()) and sum(balances.values())==900000,'stranded escrow')
    if rotating_mode:
        rotating.roster(chain,n)
    metrics = measure(end,rows,window,records,service_blocks)
    check(inventory(root,embedded)==digest,'input mutated')
    return dict(receipt=digest,host=launch['host'],cpus=launch['cpus'],kind=launch['kind'],
                repeat=launch['repeat'],identities=n,active=len(active),committee=k,sites=1,
                nodes=len(nodes),workers=len(signers),placement=pin(p),
                lost=[sum(v[0]==i for v in p['routes'].values()) for i in range(len(nodes))],
                chain=chain.chain_id,tip=chain.tip,height=chain.height,performed=performed,included=included,
                terminal_escrow=0,settlements=Counter(j['status'] for j in jobs.values()),
                outage=end['fault'] if loss or fault else None,trace=launch['trace'],recovery=end['fault'].get('recovery_ns'),metrics=metrics)


def measure(end,rows,window,records,service_blocks):
    samples = end['samples']
    check(len(samples)==service_blocks+2 and end['service_ns']>=window*NS
          and end['service_ns']<=(window+300)*NS,'sample coverage or drain')
    for x,y in zip(samples,samples[1:]):
        check(y['ns']>x['ns'] and min(y['pss'],x['pss'])>0 and all(
              y[k]>=x[k]>=0 for k in ('cpu','device_read','device_write','ipc')),'meter regression')
    by_kind = {}
    previous = 0
    for row,heights,times in zip(rows,records,end['timings'],strict=True):
        check([t[0] for t in times]==heights,'completion binding')
        for (_,op,_),(h,sent,final,delivery,included,verified) in zip(plan.native_actions(row),times,strict=True):
            check(all(type(t) is int for t in (h,sent,final,delivery,included,verified)) and
                  max(row['due_ns'],previous)<=sent<included<=verified<=final<=end['service_ns'] and delivery>=0 and
                  (delivery>0)==(op=='job_commission' and row['kind']=='paid'),'completion clock')
            previous = final+delivery
        kind = {'paid':'job','refund':'refund'}.get(row['kind'],'payment')
        by_kind.setdefault(kind,[]).append((final,final-row['due_ns']))
    def report(values):
        done = sum(t<=window*NS for t,_ in values)
        lat = sorted(l/NS for _,l in values)
        return dict(finalized=len(lat),in_window=done,backlog_cutoff=len(lat)-done,backlog_after=0,
                    window_per_s=done/window,through_drain_per_s=len(lat)*NS/end['service_ns'],
                    p95_s=lat[ceil(.95*len(lat))-1],p99_s=lat[ceil(.99*len(lat))-1])
    delta = {k:samples[-1][k]-samples[0][k] for k in ('cpu','ipc','allocated','device_read','device_write')}
    return dict(outcomes={k:report(v) for k,v in by_kind.items()},setup_s=end['setup_ns']/NS,
                setup_cpu_s=end['setup_cpu_ns']/NS,setup_allocated=samples[0]['allocated'],
                service_drain_s=end['service_ns']/NS,service_cpu_s=delta['cpu']/NS,
                cpu_s_per_terminal=delta['cpu']/NS/len(rows),sampled_peak_pss=max(s['pss'] for s in samples),
                ipc_payload=delta['ipc'],network_payload=0,disk_growth=delta['allocated'],
                device_write=delta['device_write'],device_read=delta['device_read'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('public',type=Path)
    parser.add_argument('--receipt',required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.public,args.receipt),sort_keys=True))
