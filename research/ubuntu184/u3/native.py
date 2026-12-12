"""Full-roster component TEST adapter. Reuse W1's actor and escrow model."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
import sqlite3
from threading import Timer
from time import monotonic_ns, sleep

from contract import NS, binding, check as require, encode, loads, offers, pin, read, write
from native_pilot import FAMILIES, select


def names(n):
    return [f"validator-{i:04}" for i in range(n)]


def material(n, lib):
    from cryptogenesis import ledger, wallet
    from qualification.component_consensus import ComponentCrypto
    from qualification.unified_rules import StandardNativeLedger
    from sovereign_compute import native
    from plan import ROLES
    crypto = ComponentCrypto(lib)
    seats = names(n)
    people = (*ROLES, "collector")
    governors = tuple(f"governor-{i}" for i in range(4))
    keys = {r: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for r in (*people, *seats, *governors)}
    policies = {r: ledger.make_policy(k.values()) for r, k in keys.items()}
    genesis = ledger.make_genesis(
        {r: dict(policy=policies[r], balance=100000) for r in people}, {r: policies[r] for r in seats},
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        validator_capacity=ledger.COMPONENT_TEST_PROFILE,
        native_asset=dict(symbol="TEST", decimals=0), governors={r: policies[r] for r in governors},
        native_fees=dict(collector="collector", transfer=2, registration=5),
        native_compute=dict(profile=native.PROFILE, base_fee=2, fuel_price=1))
    return StandardNativeLedger(genesis, crypto), keys


def model(genesis, n):
    seats = names(n)
    from cryptogenesis import ledger
    from repro import ACCOUNTS
    from sovereign_compute import native
    require(genesis["launch_profile"] == ledger.PQ_ONLY_LAUNCH_PROFILE
            and genesis["round_protocol"] == ledger.SUSTAINED_ROUND_PROFILE
            and genesis["native_asset"] == dict(symbol="TEST", decimals=0)
            and genesis["validator_capacity"] == ledger.COMPONENT_TEST_PROFILE
            and set(genesis["validators"]) == set(seats)
            and set(genesis["governors"]) == {f"governor-{i}" for i in range(4)}
            and not {"validator_economics", "native_batch", "financial_authority"} & genesis.keys()
            and genesis["native_fees"] == dict(collector="collector", transfer=2, registration=5)
            and genesis["native_compute"] == dict(profile=native.PROFILE, base_fee=2, fuel_price=1),
            "wrong stock TEST genesis")
    accounts = genesis["accounts"]
    balances = {r: a["balance"] for r, a in accounts.items()}
    require(balances == dict.fromkeys(ACCOUNTS, 100000), "opening balances")
    policies = [a["policy"] for a in accounts.values()] + list(genesis["validators"].values())
    require(all(set(p["keys"]) == FAMILIES and p["threshold"] == 2 for p in policies), "wrong policies")
    return balances, {}


# W1's independent role/fee/escrow checks with the authenticated parent quorum.
def check_step(chain, seal, step, balances, jobs, *, certified=None):
    from cryptogenesis.codec import canonical
    from qualification.unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
    actor, op, data = step
    block = seal["native_block"]
    (tx,) = block["body"]["transactions"]
    signed = tx["body"]
    kind = "transfer" if op == "transfer" else "compute"
    payload = {**data, "fee": 2} if kind == "transfer" else {"action": op, "input": data, "fee": 2}
    require(seal["format"] == SUSTAINED_SEAL_FORMAT and chain.quorum == (2*chain.validator_count)//3+1
            and set(tx["signatures"]) == FAMILIES and len(block["certificate"]) == chain.quorum
            and all(set(sigs) == FAMILIES for sigs in block["certificate"].values()),
            "wrong signature route or quorum")
    require(signed["actor"] == actor and signed["kind"] == kind
            and canonical(signed["payload"]) == canonical(payload), "unexpected signed action")
    parent = chain._state
    chain = verify_certified(chain, seal) if certified is None else certified
    balances[actor] -= 2
    if 'validator_payees' in parent:
        # U3 admits exactly 100% validator rewards and two atomic units per action.
        payees = parent['validator_payees']
        roles = sorted(payees)
        for i in range(2):
            balances[payees[roles[(parent['reward_cursor']+i)%len(roles)]]] += 1
    else:
        balances["collector"] += 2
    if kind == "transfer":
        balances[actor] -= data["amount"]
        balances[data["to"]] += data["amount"]
    else:
        job = data["job"]
        if op == "job_commission":
            require(job not in jobs, "duplicate escrow")
            balances[actor] -= data["amount"]
            jobs[job] = {**{k: v for k, v in data.items() if k != "job"}, "sponsor": actor,
                         "escrow": data["amount"], "status": "open", "reason": None,
                         "evidence": None, "verdict": None, "challenge": None}
        elif op == "job_submit":
            jobs[job].update(status="submitted", evidence=data["evidence"])
        elif op == "job_review":
            jobs[job].update(status="approved", verdict=data["verdict"])
        elif op == "job_accept":
            jobs[job].update(status="accepted")
        elif op == "job_settle":
            balances["worker"] += jobs[job]["escrow"]
            jobs[job].update(status="settled", escrow=0, reason="accepted")
        elif op == "job_cancel":
            balances["sponsor"] += jobs[job]["escrow"]
            jobs[job].update(status="refunded", escrow=0, reason="worker-cancelled")
    state = chain.state
    require({k: v["balance"] for k, v in state["accounts"].items()} == balances, "account delta mismatch")
    require(state["compute"]["jobs"] == jobs, "job record or escrow mismatch")
    require(sum(balances.values()) + sum(v["escrow"] for v in jobs.values()) == 900000,
            "TEST supply mismatch")
    return chain



def take_packets(root, height, members):
    result = {}
    for role in members:
        file = root/role/f'round-{height}.sqlite3'
        if not file.is_file():
            continue
        with closing(sqlite3.connect(file.as_uri()+'?mode=ro', uri=True, timeout=1)) as db:
            result[role] = [loads(raw) for raw, in db.execute('SELECT record FROM peer_outbox ORDER BY name')]
    return result


def supplement(seal,packets):
    # Keep all private journals intact. Omit a public packet only if the exact same
    # signature is independently present for that duty and role in the certified proof.
    certified={'proposal':{seal['proposal']['validator']:seal['proposal']['signatures']},
               'prevote':seal['prevotes']['signatures'],'precommit':seal['precommits']['signatures'],
               'application':seal['native_block']['certificate']}
    result={}
    for role,items in packets.items():
        for item in items:
            if item['kind']=='proposal' and item==seal['proposal']:
                continue
            if item['kind'] in ('prevote','precommit','application'):
                phase=item['kind']
                ref=dict(validator=role,kind=phase,proposal=seal['proposal']['proposal'],
                         signatures=certified[phase].get(role))
                if phase!='application':
                    ref['round']=0
                if item==ref and ref['signatures'] is not None:
                    continue
            result.setdefault(role,[]).append(item)
    return result


def inventory(chain, cfg, cell, pids):
    roster = chain.state['validators']
    members = sorted(roster)
    require(members == names(cfg['n']) and chain.quorum == 2*len(members)//3+1, 'membership')
    return binding(cfg, cell, [pin(roster[r]) for r in members],
                   dict(id=chain.chain_id, genesis=pin(chain.genesis), roles=members), pids)


def duties(chain, seal, packets):
    from qualification.distributed_peer import check_packet, leader
    from qualification.unified_rules import Routes
    from cryptogenesis.ledger import block_id
    roles = sorted(chain.state['validators'])
    rules = Routes(chain, seal['candidates'], prepared_timeouts=True)
    block = seal['native_block']
    tip = block_id(block['body'])
    number = seal['precommits']['round']
    # A timeout changes the duty schedule. Preserve it for a separate audit.
    require(number == seal['prevotes']['round'] == 0, 'additional round requires duty audit')
    assigned = dict(proposal={leader(roles, number, chain.height+1)},
                    prevote=set(roles), precommit=set(roles), application=set(roles))
    included = dict(proposal={seal['proposal']['validator']},
                    prevote=set(seal['prevotes']['signatures']),
                    precommit=set(seal['precommits']['signatures']),
                    application=set(block['certificate']))
    seen = {k: set(v) for k,v in included.items()}
    for role, items in packets.items():
        require(role in roles, 'unknown journal')
        kinds = set()
        for p in items:
            kind = p['kind']
            require(kind in assigned and kind not in kinds and role in assigned[kind]
                    and p['validator']==role and p['proposal']==tip and p.get('round',0)==0
                    and set(p['signatures'])==FAMILIES, 'wrong duty')
            check_packet(rules, p, {tip:block['body']})
            kinds.add(kind)
            seen[kind].add(role)
    require(all(included[k]<=assigned[k] and seen[k]==assigned[k] for k in assigned),
            'unresolved native duty')
    return {k:dict(assigned=len(v), performed=len(seen[k]), included=len(included[k]))
            for k,v in assigned.items()}, seen['application']


def replay(root, cfg, cell):
    from qualification.unified_rules import StandardNativeLedger
    from repro import bind_rows
    bound, rows = read(root/'binding.json'), read(root/'rows.json')
    chain = StandardNativeLedger(read(root/'genesis.json'))
    require(inventory(chain, cfg, cell, bound['pids']) == bound, 'native chain binding')
    members = sorted(chain.state['validators'])
    balances, jobs = model(chain.genesis, cfg['n'])
    steps, _ = bind_rows(rows, offers(cell['kind'], cell['repeat']))
    txs = {h:t for r in rows for h,t in zip(r['heights'],r['txs'],strict=True)}
    require(len(steps) == len(set(txs.values())), 'duplicate action')
    totals, active, observed_tips = {}, set(), {}
    with (root/'certificates.jsonl').open('rb') as f:
        for h, line in enumerate(f,1):
            rec = loads(line)
            seal = rec['seal']
            tx, = seal['native_block']['body']['transactions']
            require(pin(tx) == txs[h], 'signed action digest')
            child = check_step(chain, seal, steps[h], balances, jobs)
            require(child.state['validators']==chain.state['validators'], 'committee changed')
            counts, performed = duties(chain,seal,rec['outboxes'])
            active.update(performed)
            for phase, values in counts.items():
                totals.setdefault(phase,Counter()).update(values)
            require(set(rec['states'])==set(members),'peer roster')
            for r,p in zip(members,bound['pids'],strict=True):
                pid,height,tip=rec['states'][r]
                require(pid==p and h<=height<=len(steps),'peer height or PID')
                observed_tips.setdefault(height,set()).add(tip)
            require(observed_tips.pop(h,set())<={child.tip},'peer convergence')
            chain = child
    require(chain.height==len(steps) and active==set(members) and not any(j['escrow'] for j in jobs.values()),
            'incomplete service or escrow')
    return dict(tip=chain.tip, height=chain.height, balances=balances, active=len(active),
                quorum=chain.quorum, duties=totals, terminal_escrow=0, rows=rows)


def run(work, root, cfg, cell, library, phase):
    from cryptogenesis import ledger, wallet
    from qualification.live_admission import submit
    from qualification.remote_component_consensus import RemoteComponentNetwork
    from plan import deliver, native_actions
    from repro import actions as expected
    first, keys = material(cfg['n'], library)
    seats = sorted(first.state['validators'])
    model(first.genesis,cfg['n'])
    rows = offers(cell['kind'], cell['repeat'])
    actions = {r['id']:native_actions(r) for r in rows}
    for r in rows:
        require(actions[r['id']]==list(expected(r)), 'schedule')
        r.update(heights=[],txs=[],steps_ns=[],offchain_ns=0)
    write(root/'genesis.json', first.genesis)
    pool, cache = work/'public-pages', work/'page-cache'
    pool.mkdir(mode=0o700)
    cache.mkdir(mode=0o700)
    with RemoteComponentNetwork(work/'peers', first, {r:keys[r] for r in seats},
             governed=True, memory_library=library, coalesced_poll=True,
             adaptive_poll=True, inventory_poll=True, batch_pages=False) as net:
        net.peer_type = partial(net.peer_type, shared_certified_pool=pool, shared_page_cache=cache)
        net.start(seats)
        pids = [net.members[r].pid for r in seats]
        write(root/'binding.json', inventory(first,cfg,cell,pids))

        def states():
            observed = {role:net._read_status(role) for role in seats}
            require(all(x and x['active'] for x in observed.values()), 'inactive operator')
            return {r:[x['pid'],x['height'],x['tip']] for r,x in observed.items()}

        phase('idle')
        until = monotonic_ns()+64*NS
        while monotonic_ns()<until:
            require(all(s[1:]==[0,first.tip] for s in states().values()), 'idle fork')
            sleep(.1)
        with (root/'certificates.jsonl').open('xb') as tape, ThreadPoolExecutor(max_workers=5) as pool:
            phase('service')
            zero = monotonic_ns()
            duration = cell['interval_s']*NS
            timer = Timer(duration/NS,phase,args=('drain',))
            timer.start()
            try:
                # U1 admission discipline. Independent actors can submit concurrently.
                pending = {}
                ingress = dict(zip(('alice','bob','sponsor','worker','reviewer'),seats))
                while any('final_ns' not in r for r in rows):
                    elapsed = monotonic_ns()-zero
                    require(elapsed < duration+300*NS, 'drain exhausted')
                    parent = net.ledger
                    for row,step in select(rows,actions,pending,elapsed):
                        actor, op, data = step
                        row.setdefault('sent_ns',monotonic_ns()-zero)
                        kind, payload = ('transfer',data) if op=='transfer' else ('compute',dict(action=op,input=data))
                        body = parent.transaction(kind,actor,payload)
                        tx = ledger.envelope(body,wallet.sign_message(first.crypto,keys[actor],ledger.tx_message(body)))
                        future = pool.submit(submit,net.root/ingress[actor],tx,standard=True)
                        pending[actor] = (row,op,tx,future)
                    for _,_,_,future in pending.values():
                        if future.done():
                            reply = future.result()
                            require(reply['accepted'] and not reply['duplicate'], 'admission')
                    current=states()
                    if not pending or min(s[1] for s in current.values())<=parent.height:
                        sleep(.025)
                        continue
                    seal = net.collect(parent.height+1,seats,allow_ahead=True)
                    observed, = seal['native_block']['body']['transactions']
                    row,op,tx,future = pending.pop(observed['body']['actor'])
                    reply = future.result(timeout=1)
                    require(reply['accepted'] and not reply['duplicate'] and tx==observed, 'action substitution')
                    stamp = monotonic_ns()-zero
                    row['heights'].append(net.ledger.height)
                    row['txs'].append(pin(tx))
                    row['steps_ns'].append(stamp)
                    if op=='job_commission' and row['kind']=='paid':
                        row['offchain_ns']=deliver(row)
                    if len(row['heights'])==len(actions[row['id']]):
                        row['final_ns']=stamp
                    tape.write(encode(dict(seal=seal, states=states(),
                               outboxes=supplement(seal,take_packets(net.root,net.ledger.height,seats))))+b'\n')
                    tape.flush()
                    net.seals.clear()
                    (work/'partial.json').write_bytes(encode(rows))
                timer.join()
            finally:
                timer.cancel()
                timer.join()
        phase('readback')
        write(root/'rows.json',rows)
