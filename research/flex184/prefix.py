"""Read an interrupted rotating TEST prefix without giving a full-arm verdict."""
from collections import Counter
from itertools import islice
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from common import (LIB, PHASES, ComponentCrypto, StandardNativeLedger, build, c, check,
                    ledger, leader, native, pin, rotating, schedule, seal_for, selected,
                    sha, validate, workload)
import history
from cryptogenesis import native_committee_handoff as election, validator_registry_governance as reg


def receipt(root):
    files = ('launch.json','blocks.jsonl')
    check(sorted(x.name for x in root.iterdir())==sorted(files)
          and all(not (root/name).is_symlink() for name in files),'expected prefix only')
    return pin({name:sha(root/name) for name in files})


def prefix(root,digest):
    check(receipt(root)==digest,'prefix digest')
    start = c.read(root/'launch.json')
    p = validate(start['placement'])
    n,k = p['n'],p['committee']
    rows,window = workload(start['kind'],start['repeat'])
    check(start['build']==build() and start['sites']==1 and k<n and window==start['window']
          and pin(rows)==start['trace'],'build or profile')
    steps = list(schedule(p,rows))
    chain = StandardNativeLedger(start['genesis'],ComponentCrypto(LIB))
    balances,jobs = rotating.opening(chain,n,k)
    pub = start['policies']
    check(set(pub)==set(p['routes']) and all(set(x['keys'])==native.FAMILIES and
          x['threshold']==2 for x in pub.values()) and
          len({v for x in pub.values() for v in x['keys'].values()})==2*n,'custody')
    nodes = [x[1] for x in start['initial']]
    signers = [x[0] for x in start['signers']]
    check(len(nodes)==len(p['nodes']) and len(signers)==len(p['workers']) and
          len(set(nodes+signers))==len(nodes)+len(signers) and
          start['initial']==[[i,pid,0,chain.tip] for i,pid in enumerate(nodes)],'process layout')
    for i,worker in enumerate(start['signers']):
        check(worker[1]==sorted(r for r,(_,w) in p['routes'].items() if w==i),'placement')
    active,done,all_tx = set(),[],set()
    performed,included = Counter(),Counter()
    service = False
    with (root/'blocks.jsonl').open('rb') as stream:
        for line in stream:
            label,data = steps[chain.height]
            item = c.loads(line)
            body,votes = item['body'],item['votes']
            roles = sorted(chain._state['validators'])
            h,tip = chain.height+1, ledger.block_id(body)
            check(all(chain._state['validators'][r]==pub[r] for r in roles),'member mismatch')
            check(item['states']==[[i,pid,h,tip] for i,pid in enumerate(nodes)] and
                  item['workers']=={r:signers[p['routes'][r][1]] for r in roles},'process evidence')
            subset = selected(roles,h)
            check(item['included']==subset and len(subset)==chain.quorum and set(votes)==set(PHASES),
                  'certificate inclusion')
            extra = {}
            for phase,name in enumerate(PHASES):
                check(sorted(votes[name])==(roles if phase else [leader(roles,0,h)]),'duty coverage')
                for r,sigs in votes[name].items():
                    check(set(sigs)==native.FAMILIES,'wrong signature families')
                    if phase and r not in subset:
                        packet = dict(validator=r,kind=name,proposal=tip,signatures=sigs)
                        if phase!=3:
                            packet['round']=0
                        extra.setdefault(r,[]).append(packet)
            seal = seal_for(item['anchor'],body,votes,roles)
            child,step = history.verify_step(chain,seal)
            counts,credited = native.duties(chain,seal,extra)
            tx, = body['transactions']
            check(pin(tx) not in all_tx,'repeated transaction')
            all_tx.add(pin(tx))
            if label=='work':
                service = True
                i,action = data
                native.check_step(chain,seal,action,balances,jobs,certified=child)
                if action[1] in ('transfer','job_settle','job_cancel'):
                    done.append(rows[i]['id'])
            elif label=='sponsor':
                rotating.sponsor(chain,child,tx,native.names(n)[data],balances)
            elif label=='register':
                r = native.names(n)[data]
                check(step['operation']==reg.REGISTER and step['role']==r and
                      child._state[reg.FIELD][r]['key_fingerprints']==reg._fingerprints(
                          pub[r]['keys'].values()),'admission')
            elif label=='commit':
                check(step['operation']==election.COMMIT and
                      child._state[election.FIELD]['pending_entropy']['committee_size']==data,'draw')
            else:
                check(step['operation']==election.ROTATE and len(step['next_committee'])==data,'rotation')
            if service:
                active.update(credited)
                for name,x in counts.items():
                    performed[name]+=x['performed']
                    included[name]+=x['included']
            chain = child
    check(0<chain.height<len(steps) and receipt(root)==digest,'invalid or altered prefix')
    return dict(status='INCOMPLETE',advance=False,receipt=digest,height=chain.height,target=len(steps),
                tip=chain.tip,registered=chain._state[election.FIELD]['registry']['count'],
                active_service=len(active),unseen_service=len(pub)-len(active),completed=done,
                offered=len(rows),escrow=sum(x['escrow'] for x in jobs.values()),
                jobs=Counter(x['status'] for x in jobs.values()),performed=performed,included=included)


if __name__=='__main__':
    print(c.encode(prefix(Path(sys.argv[1]),sys.argv[2])).decode())

