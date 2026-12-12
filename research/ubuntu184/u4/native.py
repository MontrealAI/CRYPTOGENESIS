"""Full-roster overlap model and certified per-duty evidence for rotating TEST."""
from contract import check as require, loads
from native_pilot import FAMILIES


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



def take_packets(root, parent, seal):
    from cryptogenesis.ledger import block_id
    from qualification.unified_rules import Routes
    from vote_capture import capture
    rules = Routes(parent, seal['candidates'], prepared_timeouts=True)
    tip = block_id(seal['native_block']['body'])
    require(rules.anchor == seal['anchor'], 'wrong parent')
    return capture(root, rules.anchor, sorted(parent.state['validators']), seal, tip, loads)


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
