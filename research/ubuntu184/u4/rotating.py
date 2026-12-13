"""Governed single-pool adapter. TEST keys, policies and protocol rules come from the pinned wheel."""
from collections import Counter
from contextlib import ExitStack
from secrets import token_hex
from threading import Timer
from time import monotonic_ns, sleep

import contract as c
from contract import check
import history
import native


def material(n, size, library, transport):
    from cryptogenesis import ledger, wallet
    from qualification import committee_rotation_campaign as cam
    from qualification.component_consensus import ComponentCrypto
    from qualification.unified_rules import StandardNativeLedger
    from sovereign_compute import native as compute
    from repro import ACCOUNTS
    crypto = ComponentCrypto(library)
    check(list(transport.endpoints) == native.names(n), 'different operator order')
    founding = tuple(native.names(ledger.VALIDATORS))
    g, keys, policies, evidence, records, registry = cam.fixture(
        crypto, transport, founding, incremental_payees=True, committee_size=size,
        eligibility_rules=cam.election.SINGLE_POOL_COVERAGE)
    del g['accounts']['fees']
    for name in ACCOUNTS:
        if name not in keys:
            keys[name] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
        g['accounts'][name] = dict(policy=ledger.make_policy(keys[name].values()), balance=100000)
    g['native_fees'] = dict(collector='collector', transfer=2, registration=5)
    g['native_compute'] = dict(profile=compute.PROFILE, base_fee=2, fuel_price=1)
    return StandardNativeLedger(g,crypto), keys, policies, evidence, records, registry


def enroll(ctx, tls, execute):
    from cryptogenesis import ledger, wallet
    from qualification import committee_rotation_campaign as cam
    chain, keys, policies, evidence, records, registry = ctx
    founding = tuple(sorted(chain._state['validators']))
    for role in sorted(records.keys()-set(founding)):
        recipient = cam.payee(role)
        # Setup costs are separate. Leave all workload actors' balances and nonces intact.
        body = chain.transaction('sponsor_account', 'collector',
                                 dict(account=recipient, amount=0, policy=policies[recipient]))
        tx = ledger.envelope(body, wallet.sign_message(chain.crypto,keys['collector'],ledger.tx_message(body)),
                             proof=wallet.sign_message(chain.crypto,keys[recipient],ledger.proof_message(body)))
        chain = execute(chain,tx)
        change = dict(kind=cam.registry_governance.REGISTER, role=role, prior_registry=registry.summary,
                      proof=registry.prove_role(role), signing_policy=policies[role],
                      operator=records[role]['operator'], operator_evidence=evidence[role], payee=recipient)
        chain = execute(chain,cam.envelope(chain,change,founding,evidence,keys,tls))
        registry = registry.add(records[role])
        check(registry.summary == chain._state[cam.election.FIELD]['registry'], 'registration divergence')
    return chain, keys, policies, evidence, records, registry


def rotate(chain, ctx, tls, size, execute):
    from qualification import committee_rotation_campaign as cam
    _, keys, policies, evidence, _, registry = ctx
    election = cam.election
    epoch = chain._state[election.FIELD]['selection_epoch']+1
    old = tuple(sorted(chain._state['validators']))
    change = dict(kind=election.COMMIT, selection_epoch=epoch, seed=token_hex(32),
                  committee_size=size, sizing_evidence=cam.codec.digest('committee-rehearsal-size',size))
    chain = execute(chain,cam.envelope(chain,change,old,evidence,keys,tls))
    chosen = chain._state[election.FIELD]['pending_entropy']
    ranks = cam.committee_ordinals(registry.summary,size,chain_id=chain.chain_id,parent=chosen['parent'],
                policy=chosen['policy'],epoch=epoch,seed=chosen['seed'],
                excluded=election.exclusions(chain,chain._state,epoch),
                priority=election.outstanding(chain,chain._state,epoch))
    proofs = [registry.prove(rank) for rank in ranks]
    selected = tuple(p['member']['role'] for p in proofs)
    change = dict(kind=election.ROTATE,selection_epoch=epoch,proofs=proofs,
                  members={r:dict(policy=policies[r],payee=cam.payee(r)) for r in selected})
    return execute(chain,cam.envelope(chain,change,selected,evidence,keys,tls))


def application(chain, keys, step):
    from cryptogenesis import ledger, wallet
    actor, op, data = step
    kind, payload = ('transfer',data) if op=='transfer' else ('compute',dict(action=op,input=data))
    body = chain.transaction(kind,actor,payload)
    return ledger.envelope(body,wallet.sign_message(chain.crypto,keys[actor],ledger.tx_message(body)))


def roster(chain, n):
    from qualification import committee_rotation_campaign as cam
    members = {r:a for r,a in chain._state[cam.registry_governance.FIELD].items() if not a['exited']}
    roles = sorted(members)
    check(roles==native.names(n) and len(roles)==chain._state[cam.election.FIELD]['registry']['count'],
          'wrong enrolled role set')
    return [c.pin(members[r]['key_fingerprints']) for r in roles]


def inventory(chain,cfg,cell,pids):
    return c.binding(cfg,cell,roster(chain,cfg['n']),
                     dict(id=chain.chain_id,genesis=c.pin(chain.genesis),roles=native.names(cfg['n']),
                          enrolled_tip=chain.tip,enrolled_height=chain.height),pids)


def opening(chain,n,size):
    from qualification import committee_rotation_campaign as cam
    from repro import ACCOUNTS
    from sovereign_compute import native as compute
    g = chain.genesis
    check(cam.election.coverage_enabled(chain,chain._state) and
          g[cam.election.FIELD]['maximum_committee_size']==size and
          g['validator_roster_policy']['policy']['maximum_active']==size and
          g['validator_roster_policy']['policy']['minimum_active']==cam.ledger.VALIDATORS and
          g['native_asset']==dict(symbol='TEST',decimals=0) and
          g['native_compute']==dict(profile=compute.PROFILE,base_fee=2,fuel_price=1) and
          g['validator_economics']['share_bps']==10000 and
          g['native_fees']==dict(collector='collector',transfer=2,registration=5) and
          not {'native_batch','financial_authority','evolution_registry'} & g.keys(),
          'unexpected rotating genesis')
    founders = native.names(cam.ledger.VALIDATORS)
    expected = dict.fromkeys(ACCOUNTS,100000)
    expected.update({cam.payee(r):0 for r in founders})
    check(sorted(g['validators'])==founders and
          {r:a['balance'] for r,a in g['accounts'].items()}==expected, 'opening roster or balances')
    return expected, {}


def sponsor(parent,child,tx,role,balances):
    from qualification import committee_rotation_campaign as cam
    body = tx['body']
    recipient = cam.payee(role)
    check(body['kind']=='sponsor_account' and body['actor']=='collector' and
          body['payload']['account']==recipient and body['payload']['amount']==0 and
          recipient not in balances,'unexpected funding')
    balances[recipient] = 0
    balances['collector'] -= 5
    payees = parent._state['validator_payees']
    seats = sorted(payees)
    for i in range(5):
        balances[payees[seats[(parent._state['reward_cursor']+i)%len(seats)]]] += 1
    check({r:a['balance'] for r,a in child._state['accounts'].items()}==balances,'setup fee split')


def schedule(cfg,cell):
    """Pairs are (offer index, action). None is a governed setup or election intent."""
    from repro import actions
    from plan import native_actions
    size = cfg['topology']['committee']
    n = cfg['n']
    for i in range(4,n):
        yield 'sponsor',i
        yield 'register',i
    for seats in (size,4):
        yield 'commit',seats
        yield 'handoff',seats
    # Epoch two is the disjoint standby and the first four assigned in the coverage policy.
    remaining = (n-4+size-1)//size
    for i,row in enumerate(c.offers(cell['kind'],cell['repeat'])):
        steps = native_actions(row)
        check(steps==list(actions(row)),'schedule drift')
        for j,step in enumerate(steps):
            yield 'work',(i,step)
            if j==0 and remaining:
                yield 'commit',size
                yield 'handoff',size
                remaining -= 1
    for _ in range(remaining):
        yield 'commit',size
        yield 'handoff',size
    # The final selected committee must itself perform duties on certified work.
    yield 'commit',size
    yield 'handoff',size


def stage(peers,ctx,cfg,cell):
    """Project once, as in the installed campaign. The projection cannot produce evidence."""
    from qualification import committee_rotation_campaign as cam
    from qualification.live_admission import _wire_intent
    check(peers.chain.height==0, 'fresh history required')
    chain = peers.chain.fork(reuse_proposal=False)
    plan = cam.RotationPlan(peers.private/'intents',chain)
    floor=0
    def project(parent,item):
        nonlocal floor
        peers.tls.check_intent(parent,item)
        _wire_intent(item,governed=True,standard=True,committee_test=True)
        # A necessary bound only. Manifests, indexes, extra subsets and alternate rounds
        # are charged by the actual reservation. Do not turn this floor into a fit proof.
        pages=cam.proof_components
        projected=pages.prepare({'item':item},'progress',pages.anchor(parent))
        pairs=sum(len(raw)//pages.PAIR_BYTES for raw in projected.pages.values())+1+3*parent.quorum
        check(pairs<=pages.MAX_PAIRS,'minimum signature count exceeds installed page codec')
        floor+=pages.PAIR_BYTES*pairs
        check(floor<=cfg['topology']['proof_bytes'],
              f'round-zero signature floor {floor} exceeds proof reservation at height {parent.height+1}')
        proposal = parent.prepare_block([item])
        state, receipt = parent._preview(proposal)
        parent._state,parent._height,parent._tip = state,receipt['height'],receipt['block_hash']
        parent._proposal_execution = None
        plan.tips.append(parent.tip)
        cam.wallet.write_json(plan.directory/str(parent.height),item)
        return parent
    ctx = enroll((chain,*ctx[1:]),peers.tls,project)
    schedule_rows = list(schedule(cfg,cell))
    for label,data in schedule_rows:
        if label=='commit':
            chain=rotate(chain,ctx,peers.tls,data,project)
        if label=='work':
            chain=project(chain,application(chain,ctx[1],data[1]))
    check(chain.height==len(schedule_rows),'projection length')
    return plan,schedule_rows


def run(work,root,cfg,cell,library,phase):
    from qualification import committee_rotation_campaign as cam
    from plan import deliver
    n,t = cfg['n'],cfg['topology']
    names = native.names(n)
    transport = cam.lab_transport(work/'transport',cam.reserve(names))
    ctx = material(n,t['committee'],library,transport)
    opening(ctx[0],n,t['committee'])
    c.write(root/'genesis.json',ctx[0].genesis)
    archive=work/'staging'
    archive.mkdir(mode=0o700)
    cam.wallet.write_json(archive/'genesis.json',ctx[0].genesis)
    rows=c.offers(cell['kind'],cell['repeat'])
    for row in rows:
        row.update(heights=[],txs=[],steps_ns=[],offchain_ns=0)
    with ExitStack() as stack:
        pool=cam.OperatorPool()
        stack.callback(pool.close)
        peers=cam.Peers(archive,work,*ctx[:2],transport,library,stack,paged_contacts=n,batch_pages=False,
                        operator_context=pool, bounded_follower_sync=True,shared_public_proofs=True,
                        public_proof_reservation=t['proof_bytes'])
        plan,events=stage(peers,ctx,cfg,cell)
        # All handoff approvals were prepared before operator startup. Votes can only come
        # from the assigned operators through their persistent per-parent journals.
        peers.keys.clear()
        del ctx
        tape=stack.enter_context((root/'certificates.jsonl').open('xb'))
        for role in names:
            peers.start(role)
        peers.wait(lambda:all(peers.status(r) for r in names),'operator startup')
        pids=[peers.peers[r].pid for r in names]

        import polling
        trace=stack.enter_context((root/'collector.jsonl').open('xb')) if 'width' in cell else None
        observer=polling.Observer(peers.status,names,pids,cell.get('width',1),trace)
        stack.callback(observer.close)
        observe=observer.snapshot
        zero=None

        def collect(item,label):
            parent=peers.chain
            scope=cam.proof_components.anchor(parent)
            active=sorted(parent._state['validators'])
            with observer.event(parent.height+1,label,zero) as clocks:
                with observer.measure('intake'):
                    if label=='work':
                        clocks['submitted_ns']=monotonic_ns()-zero
                    reply=peers.submit(item)
                    check(reply['accepted'] and not reply['duplicate'],'intake refusal')
                with observer.measure('pending'):
                    observer.wait(peers,parent.height+1,label)
                with observer.measure('seal'):
                    proof=peers.wait(lambda:peers.observer.packet(transport.endpoints[active[0]],scope,'seal'),label)
                    seal=proof['seal']
                    check(seal['native_block']['body']['transactions']==[item],'substituted intent')
                    if label=='work':
                        clocks['included_ns']=monotonic_ns()-zero
                with observer.measure('verify'):
                    child=cam.verify_certified(parent,seal)
                    plan.check(child)
                    if label=='work':
                        clocks['verified_ns']=monotonic_ns()-zero
                        clocks['tx']=c.pin(item)
                with observer.measure('outbox'):
                    packets=native.take_packets(peers.state,parent,seal)
                    extra=native.supplement(seal,packets)
                with observer.measure('snapshot'):
                    states=observe(child)
                with observer.measure('append'):
                    tape.write(c.encode(dict(seal=seal,states=states,outboxes=extra))+b'\n')
                    tape.flush()
                peers.chain=child

        boundary=next(i for i,(k,_) in enumerate(events) if k=='work')
        for label,_ in events[:boundary]:
            collect(plan.intent(peers.chain),label)
        c.write(root/'binding.json',inventory(peers.chain,cfg,cell,pids))
        phase('idle')
        until=monotonic_ns()+64*c.NS
        while monotonic_ns()<until:
            observe(peers.chain)
            sleep(.25)
        phase('service')
        zero=monotonic_ns()
        timer=Timer(cell['interval_s'],phase,args=('drain',))
        timer.start()
        try:
            for label,data in events[boundary:]:
                if monotonic_ns()-zero>=(cell['interval_s']+cfg['policy']['drain_s'])*c.NS:
                    check('width' in cell,'drain exhausted')
                    break  # Preserve the exact incomplete diagnostic, never start another intent.
                if label=='work':
                    i,step=data
                    row=rows[i]
                    sleep(max(0,(zero+row['due_ns']-monotonic_ns())/c.NS))
                    row.setdefault('sent_ns',monotonic_ns()-zero)
                item=plan.intent(peers.chain)
                collect(item,label)
                if label=='work':
                    stamp=monotonic_ns()-zero
                    row['heights'].append(peers.chain.height)
                    row['txs'].append(c.pin(item))
                    row['steps_ns'].append(stamp)
                    if step[1]=='job_commission' and row['kind']=='paid':
                        row['offchain_ns']=deliver(row)
                    if step[1] in ('transfer','job_settle','job_cancel'):
                        row['final_ns']=stamp
                    (work/'partial.json').write_bytes(c.encode(rows))
            timer.join()
        finally:
            timer.cancel()
            timer.join()
        phase('readback')
        c.write(root/'rows.json',rows)


def replay(root,cfg,cell):
    if 'width' in cell:
        from polling import summarize
        rows=c.read(root/'rows.json')
        events=list(schedule(cfg,cell))
        with (root/'certificates.jsonl').open('rb') as f:
            amount=sum(1 for _ in f)
        if amount<len(events):
            prefix=_read(root,cfg,cell,rows)
            check(prefix['height']==amount and prefix['service_signers']==cfg['n'] and
                  prefix['escrow_at_stop']==0,'insufficient evidence for paired diagnostic')
            return dict(tip=prefix['tip'],height=amount,active=prefix['service_signers'],
                        rows=[r for r in rows if 'final_ns' in r],duties=prefix['duties'],
                        collector=summarize(root/'collector.jsonl',cell,rows,events,cfg['n'],True),
                        simultaneous_seats=prefix['simultaneous_seats'],terminal_escrow=0,prefix=prefix)
    return _read(root,cfg,cell,None)


def audit_interruption(root,cfg,cell,partial):
    # An interrupted history cannot yield a completed arm or dispatch token.
    check(not (root/'rows.json').exists(),'use complete replay for terminal records')
    return _read(root,cfg,cell,c.read(partial))


def _read(root,cfg,cell,partial):
    from qualification import committee_rotation_campaign as cam
    from qualification.unified_rules import StandardNativeLedger
    n,t=cfg['n'],cfg['topology']
    bound=c.read(root/'binding.json')
    rows=c.read(root/'rows.json') if partial is None else partial
    offers=c.offers(cell['kind'],cell['repeat'])
    check(len(rows)==len(offers) and all(c.encode({k:r[k] for k in o})==c.encode(o)
          for r,o in zip(rows,offers,strict=True)),'substituted offer')
    chain=StandardNativeLedger(c.read(root/'genesis.json'))
    balances,jobs=opening(chain,n,t['committee'])
    names=native.names(n)
    pids=bound['pids']
    credited,totals,indices=set(),{},Counter()
    periods=[]
    service=False
    with (root/'certificates.jsonl').open('rb') as tape:
        events=iter(schedule(cfg,cell))
        for line in tape:
            event=next(events,None)
            check(event is not None and line.endswith(b'\n'),'surplus or torn tape')
            label,data=event
            rec=c.loads(line)
            seal=rec['seal']
            tx,=seal['native_block']['body']['transactions']
            child,step=history.verify_step(chain,seal)
            counts,performed=native.duties(chain,seal,rec['outboxes'])
            op=step['operation']
            if label=='work':
                if not service:
                    check(inventory(chain,cfg,cell,pids)==bound,'enrolled chain binding')
                    service=True
                i,action=data
                row=rows[i]
                j=indices[i]
                check(row['txs'][j]==c.pin(tx) and row['heights'][j]==child.height,'action binding')
                native.check_step(chain,seal,action,balances,jobs,certified=child)
                indices[i]+=1
            elif label=='sponsor':
                sponsor(chain,child,tx,names[data],balances)
            elif label=='register':
                check(op==cam.registry_governance.REGISTER and step['role']==names[data],'wrong admission')
            elif label=='commit':
                check(op==cam.election.COMMIT and
                      child._state[cam.election.FIELD]['pending_entropy']['committee_size']==data,'wrong draw')
            else:
                check(op==cam.election.ROTATE and len(step['next_committee'])==data,'wrong handoff')
            if service:
                credited.update(performed)
                for phase,x in counts.items():
                    totals.setdefault(phase,Counter()).update(x)
                periods.append(dict(height=child.height,epoch=step['epoch'],quorum=step['quorum'],
                                    seats=len(step['committee']),committee=step['committee_sha256']))
            check(rec['states']=={r:[p,child.height,child.tip,r in child._state['validators']]
                                  for r,p in zip(names,pids,strict=True)},'peer evidence mismatch')
            chain=child
    if partial is not None:
        from plan import native_actions
        check(service and next(events,None) is not None and roster(chain,n)==bound['members'],
              'prefix must contain enrolled service work and be incomplete')
        done=0
        for i,row in enumerate(rows):
            check(len(row['txs'])==len(row['heights'])==indices[i],'unproven submitted action')
            complete=indices[i]==len(native_actions(offers[i]))
            check(complete==('final_ns' in row),'inconsistent completion')
            done+=int(complete)
        return dict(status='HOLD',qualification='incomplete',dispatch=False,score=False,
                    replay='verified prefix only',height=chain.height,tip=chain.tip,
                    setup_height=bound['chain']['enrolled_height'],eligible=len(bound['members']),
                    observed_process_ids=len(set(pids)),service_signers=len(credited),
                    simultaneous_seats=max(r['seats'] for r in periods),duties=totals,
                    offered_schedule=len(rows),completed=done,outstanding=len(rows)-done,
                    escrow_at_stop=sum(j['escrow'] for j in jobs.values()))
    check(next(events,None) is None,'missing terminal event')
    check(service and len(rows)==len(indices) and all(len(row['txs'])==indices[i] for i,row in enumerate(rows))
          and not any(j['escrow'] for j in jobs.values()),'missing work or terminal escrow')
    check(credited==set(names) and roster(chain,n)==bound['members'],'missing assignment or policy drift')
    diagnostics={}
    if 'width' in cell:
        from polling import summarize
        diagnostics['collector']=summarize(root/'collector.jsonl',cell,rows,list(schedule(cfg,cell)),n)
    return dict(tip=chain.tip,height=chain.height,balances=balances,terminal_escrow=0,rows=rows,**diagnostics,
                active=len(credited),eligible=len(bound['members']),duties=totals,committees=periods,
                simultaneous_seats=max(r['seats'] for r in periods))
