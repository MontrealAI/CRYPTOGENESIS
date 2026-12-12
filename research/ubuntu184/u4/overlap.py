"""Offline equivalence controls. No validator services, sockets, time scores or host claims."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import contract as c
from contract import check
from cryptogenesis import ledger, wallet
from cryptogenesis.peer_tls import Endpoint
from qualification import committee_rotation_campaign as cam
from qualification.committee_test_transport import CommitteeTestTransport
from qualification.component_consensus import ComponentCrypto
from qualification.distributed_peer import signed_message
from qualification.unified_network import verify_certified
from qualification.unified_rules import Routes, StandardNativeLedger
from repro import actions, ACCOUNTS
from plan import native_actions, deliver
import history
import native
import rotating
from qualification.distributed_peer import leader
from qualification.unified_network import SUSTAINED_SEAL_FORMAT


def seal(chain, keys, item):
    """Sign one real dual-family round using only the certified parent committee."""
    body = chain.prepare_block([item])
    routes = Routes(chain, [body], prepared_timeouts=True)
    proposal = ledger.block_id(body)
    active = sorted(chain._state["validators"])
    quorum = active[:chain.quorum]

    def packet(role, kind):
        value = dict(validator=role, round=0, proposal=proposal, kind=kind)
        if kind == "proposal":
            value["prior"] = -1
        value["signatures"] = routes.sign_packet(keys[role], value, signed_message(routes, value))
        return value

    def phase(kind):
        return dict(round=0, proposal=proposal, phase=kind,
                    signatures={r: packet(r, kind)["signatures"] for r in quorum})

    votes = {r: wallet.sign_message(chain.crypto, keys[r], chain.finality_message(body)) for r in quorum}
    return dict(format=SUSTAINED_SEAL_FORMAT, anchor=routes.anchor, candidates=[body], lock_observations=[],
                proposal=packet(leader(active, 0, body["height"]), "proposal"), prevotes=phase("prevote"),
                precommits=phase("precommit"), prior_prevotes=None, timeouts=[],
                native_block=dict(body=body, certificate=votes))


def outboxes(chain,keys,certificate):
    # Generate only the omitted signatures. All certified duties come from the seal itself.
    block = certificate['native_block']
    rules = Routes(chain,certificate['candidates'],prepared_timeouts=True)
    tip = ledger.block_id(block['body'])
    result = {}
    for r in sorted(chain._state['validators'].keys()-block['certificate'].keys()):
        result[r] = []
        for kind in ('prevote','precommit','application'):
            p = dict(kind=kind,validator=r,proposal=tip)
            if kind=='application':
                p['signatures']=wallet.sign_message(chain.crypto,keys[r],chain.finality_message(block['body']))
            else:
                p['round']=0
                p['signatures']=rules.sign_packet(keys[r],p,signed_message(rules,p))
            result[r].append(p)
    return result


def reject(action):
    try:
        action()
    except (ValueError,ledger.LedgerError):
        return
    raise AssertionError('accepted invalid control')


def exercise(root,library,n,size=None):
    roles = native.names(n)
    if size:
        endpoints={r:Endpoint('127.0.0.1',8800+i,r,sha256(r.encode()).hexdigest()) for i,r in enumerate(roles)}
        tls=CommitteeTestTransport(endpoints,[e.pin for e in endpoints.values()])
        ctx=rotating.material(n,size,library,tls)
        chain,keys=ctx[:2]
        balances,jobs=rotating.opening(chain,n,size)
    else:
        chain,keys=native.material(n,library)
        balances,jobs=native.model(chain.genesis,n)
    original=chain.genesis
    c.write(root/'genesis.json',original)
    tape=root/'certificates.jsonl'
    covered=set()
    duties=0
    actions_done=0
    epochs=[]
    pending=None
    def execute(parent,tx,step=None):
        nonlocal duties, actions_done
        if size:
            tls.check_intent(parent,tx)
        s=seal(parent,keys,tx)
        packets=outboxes(parent,keys,s)
        counts,performed=native.duties(parent,s,packets)
        if size:
            child,summary=history.verify_step(parent,s)
            if summary['next_epoch']!=summary['epoch']:
                epochs.append(len(summary['next_committee']))
            if summary['epoch']>=2:
                covered.update(performed)
            if tx['body']['kind']=='sponsor_account':
                rotating.sponsor(parent,child,tx,roles[summary['eligible']],balances)
        else:
            child=verify_certified(parent,s)
            covered.update(performed)
        if step:
            actions_done+=1
            native.check_step(parent,s,step,balances,jobs,certified=child)
            if step[1]=='job_commission':
                weak=deepcopy(s)
                weak['native_block']['certificate'].popitem()
                reject(lambda:verify_certified(parent,weak))
                check(parent.height+1==child.height and parent.tip!=child.tip,'quorum loss changed parent')
        duties+=counts['application']['performed']
        with tape.open('ab') as stream:
            stream.write(c.encode(dict(seal=s,outboxes=packets))+b'\n')
        return child

    def recover():
        cursor=StandardNativeLedger(original,ComponentCrypto(library))
        with tape.open('rb') as stream:
            for line in stream:
                record=c.loads(line)
                s=record['seal']
                native.duties(cursor,s,record['outboxes'])
                cursor=history.verify_step(cursor,s)[0] if size else verify_certified(cursor,s)
        check(cursor.tip==chain.tip and cursor.state==chain.state,'recovered state mismatch')
        return cursor

    if size:
        ctx=rotating.enroll(ctx,tls,execute)
        chain=ctx[0]
        check(len(set(rotating.roster(chain,n)))==n,'duplicate policy')
        for target in (size,ledger.VALIDATORS,size):
            chain=rotating.rotate(chain,ctx,tls,target,execute)
    opening={k:balances[k] for k in ACCOUNTS}
    for kind in c.WORK:
        row=c.offers(kind,0)[0]
        check(list(actions(row))==native_actions(row),'workload mismatch')
        for step in actions(row):
            if size and step[1]=='job_cancel':
                while covered!=set(roles):
                    check(len(epochs)<=4+(n+size-1)//size,'duty coverage failed')
                    chain=rotating.rotate(chain,ctx,tls,size,execute)
                _,_,policies,evidence,records,registry=ctx
                active=sorted(chain._state['validators'])
                retired=min(set(roles)-set(active))
                change=dict(kind=cam.registry_governance.EXIT,role=retired,prior_registry=registry.summary,
                            proof=registry.prove_role(retired),signing_policy=policies[retired])
                chain=execute(chain,cam.envelope(chain,change,active,evidence,keys,tls))
                registry=registry.retire(retired,cam.member_commitment(records[retired]))
                role=active[0]
                fresh=wallet.new_keys(chain.crypto,ledger.PQ_ONLY_ALGORITHMS)
                change=dict(kind=cam.registry_governance.ROTATE_TEST_KEYS,role=role,prior_registry=registry.summary,
                            proof=registry.prove_role(role),signing_policy=ledger.make_policy(fresh.values(),version=2))
                advance=cam.envelope(chain,change,active,evidence,{**keys,role:fresh},tls,prior_keys=keys[role])
                chain=execute(chain,advance)
                keys[role]=fresh
                check(chain._state['compute']['jobs'][row['id']]['escrow']==20,'governance lost refund')

            chain=execute(chain,rotating.application(chain,keys,step),step)
            if kind=='job' and step[1]=='job_commission':
                deliver(row)
                if size:
                    chain=rotating.rotate(chain,ctx,tls,size,execute)
                chain=recover()
                pending=chain._state['compute']['jobs'][row['id']]['escrow']
                check(pending==20,'lost pending obligation')
    check(covered==set(roles),'missing assignment')
    check(all(j['escrow']==0 for j in jobs.values()),'residual escrow')
    del keys
    if size:
        del ctx,fresh
    chain=recover()
    actor_delta={r:balances[r]-opening[r] for r in sorted(ACCOUNTS) if r!='collector'}
    check(sum(actor_delta.values())==-2*actions_done,'unreconciled fees')
    return dict(n=n,adapter='rotating' if size else 'full',committee_sizes=epochs,
                genesis=c.pin(original),tip=chain.tip,height=chain.height,
                tape_sha256=c.sha(tape),signed_application_duties=duties,
                offline_roles=len(covered),pending_replayed=pending,weak_certificates_rejected=2,
                outcomes=dict(actions=actions_done,fees=2*actions_done,delta=actor_delta,
                              supply=sum(balances.values()),jobs={k:j['status'] for k,j in jobs.items()}))


def main():
    lib=Path(sys.argv[1])
    check(c.sha(lib)==c.pilot.PROVIDER,'provider')
    results=[]
    for n,size in ((25,None),(25,5),(64,5)):
        with TemporaryDirectory() as tmp:
            dest=Path(sys.argv[2])/f'{n}-{size or "full"}' if len(sys.argv)>2 else Path(tmp)
            dest.mkdir(exist_ok=False) if dest!=Path(tmp) else None
            row=exercise(dest,lib,n,size)
            check(not results or row['outcomes']==results[0]['outcomes'],'outcome drift')
            results.append(row)
    print(c.encode(dict(scope='OFFLINE signed fixtures only',live=False,results=results)).decode())


if __name__=='__main__':
    main()
