"""Signer-free cold reader for U3's pinned TEST controls. No sockets, wallet loading or private inputs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

import contract as c
from contract import check
import history
import native
import rotating

PIN='aba8d78bf0513ea13a93e65c711d0cfec3f9c34bc7dcad960ca03f504c56c9d6'


def replay(z,expected):
    from qualification import committee_rotation_campaign as cam
    from qualification import proof_components as pages
    from qualification.shared_proof_reservation import pair_layout
    from qualification.unified_rules import StandardNativeLedger
    from repro import actions, ACCOUNTS
    from cryptogenesis import codec
    n=expected['n']
    managed=expected['adapter']=='rotating'
    size=expected['committee_sizes'][0] if managed else None
    base=f"overlap/{n}-{size or 'full'}/"
    g=c.loads(z.read(base+'genesis.json'))
    check(c.pin(g)==expected['genesis'],'genesis substitution')
    chain=StandardNativeLedger(g)
    balances,jobs=rotating.opening(chain,n,size) if managed else native.model(g,n)
    schedule=[s for kind in c.WORK for s in actions(c.offers(kind,0)[0])]
    idx=duties=pending=0
    digest=sha256()
    credited=set()
    opening=None
    epochs=[]
    counts=Counter()
    evidence=[]
    original_keys=None
    retired=None
    with z.open(base+'certificates.jsonl') as tape:
        for line in tape:
            digest.update(line)
            rec=c.loads(line)
            s=rec['seal']
            tx,=s['native_block']['body']['transactions']
            kind=tx['body']['kind']
            frame=pages.prepare(dict(source='peer-sync',seal=s),'seal',pages.anchor(chain))
            raw=codec.canonical(frame.manifest)
            check(pages.reconstruct(raw,lambda k,_:frame.pages[k],'seal',pages.anchor(chain))['seal']==s,
                  'lost page binding')
            pairs,indexes=pair_layout(frame)
            if managed:
                child,step=history.verify_step(chain,s)
                op=step['operation']
                if op==cam.election.ROTATE:
                    epochs.append(len(step['next_committee']))
                    if len(epochs)==2:
                        check(not set(step['committee']).intersection(step['next_committee']),'not disjoint')
                elif op==cam.registry_governance.EXIT:
                    retired=step['role']
                    check(retired not in step['committee'] and all(item['escrow'] in (0,20) for item in jobs.values())
                          and sum(item['escrow'] for item in jobs.values())==20,'retirement state')
                elif op==cam.registry_governance.ROTATE_TEST_KEYS:
                    original_keys=step['role']
                    check(retired and original_keys in step['committee'],'key rotation order')
                elif op=='sponsor_account':
                    rotating.sponsor(chain,child,tx,native.names(n)[step['eligible']],balances)
            else:
                child=cam.verify_certified(chain,s)
                op=kind
            duty,roles=native.duties(chain,s,rec['outboxes'])
            duties+=duty['application']['performed']
            if not managed or step['epoch']>=2:
                credited.update(roles)
            if kind in ('transfer','compute'):
                if opening is None:
                    opening={r:balances[r] for r in ACCOUNTS}
                    if managed:
                        check(len(set(rotating.roster(chain,n)))==n,'duplicate roster policy')
                action=schedule[idx]
                native.check_step(chain,s,action,balances,jobs,certified=child)
                if action[1]=='job_commission':
                    pending=child._state['compute']['jobs'][action[2]['job']]['escrow']
                    check(pending==20,'pending obligation lost')
                if action[1]=='job_cancel' and managed:
                    check(original_keys in s['native_block']['certificate'],'replacement did not sign')
                idx+=1
            check(sum(balances.values())+sum(v['escrow'] for v in jobs.values())==900000,'supply')
            counts[op]+=1
            evidence.append(dict(height=child.height,operation=op,seats=len(roles),quorum=chain.quorum,
                                 wire=frame.wire_bytes,pairs=len(pairs),index=sum(map(len,indexes.values())),
                                 manifest=len(raw),record=len(line)))
            chain=child
    outcomes=dict(actions=idx,fees=2*idx,supply=sum(balances.values()),
                  jobs={k:v['status'] for k,v in jobs.items()},
                  delta={r:balances[r]-opening[r] for r in ACCOUNTS if r!='collector'})
    check(idx==len(schedule) and outcomes==expected['outcomes'] and pending==expected['pending_replayed']
          and credited==set(native.names(n)) and duties==expected['signed_application_duties']
          and chain.tip==expected['tip'] and chain.height==expected['height']
          and epochs==expected['committee_sizes'] and digest.hexdigest()==expected['tape_sha256'],
          'changed endpoint, terminal duties, fees, work or archive')
    summary={k:sum(row[k] for row in evidence) for k in ('wire','manifest','index','pairs','record')}
    return dict(eligible_peak=n,pool_count=1,adapter=expected['adapter'],height=chain.height,
                scheduled_votes=duties,distinct_signing_roles=len(credited),outcomes=outcomes,
                operations=counts,encoded=summary,wire_per_identity=summary['wire']//len(credited),
                wire_per_block=summary['wire']//chain.height,block_table_sha256=c.pin(evidence),
                max_block_wire=max(row['wire'] for row in evidence))


def main(archive):
    receipt=c.read(c.HERE/'overlap.json')
    check(c.sha(archive)==PIN,'private proof ZIP digest')
    with ZipFile(archive) as z:
        rows=[replay(z,row) for row in receipt['results']]
    check(all(r['outcomes']==rows[0]['outcomes'] for r in rows),'different application result')
    print(c.encode(dict(archive=PIN,scope='offline fixtures only',live=False,profiles=rows)).decode())


if __name__=='__main__':
    main(Path(sys.argv[1]))
