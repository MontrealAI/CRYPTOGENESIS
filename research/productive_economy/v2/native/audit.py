"""Read-only reconstruction of the sealed research history. No producer results are inputs."""
import argparse
from base64 import b32encode, b64decode
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import block_id
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto


class Observer(StandardCrypto):
    def sign(self, *args, **kwargs):
        raise PermissionError('observer cannot sign')

    def generate(self, *args, **kwargs):
        raise PermissionError('observer cannot generate keys')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def balances(state):
    return {name: row['balance'] for name, row in state['accounts'].items()}


def scheduled_fee(policy, action, data):
    fee = policy['base_fee']
    if action == 'job_milestones':
        return fee * len(data['steps'])
    if action == 'deploy':
        return fee + len(b64decode(data['module'], validate=True)) * policy['compile_byte_fee']
    if action == 'invoke':
        return fee + data['call']['fuel'] * policy['fuel_price']
    if action == 'omega_buy_licence':
        require('payment_contract' not in data, 'non-native licence price')
        return fee + 1200 * policy['fuel_price']
    return fee


def audit(root):
    root = Path(root)
    pin = json.loads((root / 'pin.json').read_bytes())
    genesis = read_json(root / 'genesis.json')
    require(genesis['native_asset']['symbol'] == 'TEST' and 'financial_authority' not in genesis, 'scope')
    require('validator_economics' not in genesis, 'this fixture uses one fee collector')
    collector = genesis['native_fees']['collector']
    policy = genesis['native_compute']
    terms_path = Path(__file__).with_name('terms.json')
    terms_hash = sha256(terms_path.read_bytes()).hexdigest()
    terms_doc = json.loads(terms_path.read_bytes())
    caps = terms_doc['cap_TEST']
    spent = Counter()
    held = Counter()
    seals = root / 'seals'
    require(type(pin['height']) is int and pin['height'] > 0, 'empty history')
    require({p.name for p in seals.iterdir()} == {f'{i:08d}.json' for i in range(1, pin['height']+1)},
            'incomplete, duplicate or unaccounted seal')
    inventory = {k: v['balance'] for k, v in genesis['accounts'].items()}
    supply = sum(inventory.values())
    expected = inventory.copy()
    jobs, price, sources, costs, used, seen, rows = {}, {}, {}, {}, set(), set(), []
    grants = {}
    totals = Counter()
    events = Counter()
    refusals=[]
    adverse = json.loads((root/'results.json').read_bytes())['adverse']
    with closing(NativeHistory(genesis, pin['chain_id'], seal_reader(seals), backend=Observer())) as history:
        require(balances(history.ledger.state) == inventory, 'initial allocation')
        names = {v['compute_id']: k for k, v in history.ledger.state['accounts'].items()}
        for height in range(1, pin['height'] + 1):
            signed = history.read_seal(height)['native_block']
            tip = block_id(signed['body'])
            from reread import advance
            ledger, _ = advance(history, height, tip)
            require(history.blocks[-1] == signed, 'seal changed during replay')
            # A proposal was *not* certified. Check only the signed refused packets at their exact parents.
            for example in adverse:
                if example['at']!=height:continue
                request = example['proposal']
                if example['test']=='lost acknowledgement retry':
                    request, = signed['body']['transactions']
                if request is None:continue
                trusted=(ledger.height,ledger.tip,ledger.state_commitment())
                try:
                    ledger.prepare_block([request])
                except ValueError as error:
                    require(str(error)==example['error'],'refusal changed '+example['test']+' / '+str(error))
                else:raise ValueError('alleged refusal would have passed')
                require((ledger.height,ledger.tip,ledger.state_commitment())==trusted,'state changed')
                refusals.append(dict(height=height,proposal=sha256(canonical(request)).hexdigest(),
                                     reason=example['error'],case=example['test']))
            state = ledger.state
            compute = state['compute']
            before = expected.copy()
            txrows = []
            for tx in signed['body']['transactions']:
                txid = sha256(canonical(tx)).hexdigest()
                require(txid not in seen, 'duplicate transaction')
                seen.add(txid)
                body = tx['body']
                actor, kind, payload = body['actor'], body['kind'], body['payload']
                action = payload['action'] if kind == 'compute' else kind
                events[action] += 1
                row = dict(id=txid, actor=actor, action=action, fee=0)
                txrows.append(row)
                if kind != 'compute':
                    require(kind in {'set_recovery', 'recover', 'rotate', 'replace_validator',
                                     'rotate_validator', 'clear_recovery'}, 'unsupported non-compute movement')
                    continue
                data = payload['input']
                fee = scheduled_fee(policy, action, data)
                payer = payload.get('fee_sponsor', {}).get('account', actor)
                rec = compute['receipts'][txid]
                require(rec['action'] == action and rec['height'] == height and
                        rec['fee'] == payload['fee'] == fee, 'fee or receipt identity')
                row.update(fee=fee, payer=payer, status=rec['status'])
                spent[payer] += fee
                expected[payer] -= fee
                expected[collector] += fee
                totals['fees'] += fee
                require(expected[payer] >= 0, 'fee liquidity')
                if rec['status'] == 'reverted':
                    totals['reverted_fees'] += fee
                    continue
                require(rec['status'] == 'committed', 'unknown execution status')
                if action in {'omega_quote_licence', 'deploy'}:
                    costs[txid] = (payer, data['contract'], fee)
                terms = []
                if action == 'economic_grant':
                    grant = data['grant']
                    require(grant not in grants and data['scope']['kind'] == 'submit' and
                            data['max_uses'] == 1 and len(data['scope']['jobs']) == 1 and
                            actor != data['agent'], 'delegation scope')
                    grants[grant] = dict(owner=actor, agent=data['agent'], scope=data['scope'], spent=fee,
                                         uses=0, limit=data['limit'], per_use=data['per_use'], revoked=False)
                    row['grant'] = grant
                elif action in {'economic_act', 'economic_revoke'}:
                    grant = data['grant']
                    permit = grants[grant]
                    require(not permit['revoked'], 'revoked authorization used')
                    if action == 'economic_act':
                        job = data['request']['job']
                        require(data['kind'] == 'submit' and actor == permit['agent'] and
                                permit['uses'] == 0 and permit['scope']['jobs'] == [job] and
                                permit['owner'] == jobs[job]['worker'] and fee <= permit['per_use'] and
                                compute['jobs'][job]['evidence'] == data['request']['evidence'] and
                                rec['economic_delegation']['principal'] == 0, 'unauthorized delegated work')
                        permit['uses'] += 1
                        row['job'] = job
                    else:
                        require(actor == permit['owner'] and data['revocation_fee'] == fee, 'wrong revocation')
                        permit['revoked'] = True
                    permit['spent'] += fee
                    require(permit['spent'] <= permit['limit'], 'delegated overspend')
                    row['grant'] = grant
                elif action == 'job_milestones':
                    terms = data['steps']
                elif action == 'job_commission':
                    terms = [data]
                elif action == 'omega_buy_licence':
                    seller = names[data['seller']]
                    amount = data['amount']
                    require(seller != actor and amount > 0, 'invalid sale')
                    require(rec['capital_sale'] == dict(buyer=actor, seller=seller, gross=amount),
                            'inconsistent capital receipt')
                    pre_sale_balance = expected[seller] + (fee if payer == seller else 0)
                    free_before = pre_sale_balance - held[seller]
                    require(pre_sale_balance == before[seller] and free_before >= 0, 'pre-sale balance')
                    spent[actor] += amount
                    expected[actor] -= amount
                    expected[seller] += amount
                    totals['licence_sales'] += amount
                    price[txid] = dict(buyer=actor, seller=seller, gross=amount,
                                       sale_height=height, pre_sale_balance=pre_sale_balance,
                                       prior_holdbacks=held[seller], free_before=free_before,
                                       contract=data['contract'], seller_fee=fee if seller == payer else 0)
                    row.update(price[txid])
                elif action == 'capital_reinvest':
                    source = data['purchase']
                    sale = price[source]
                    require(source not in sources and actor == sale['seller'], 'capital source reused or unauthorized')
                    jid = 'capital.' + b32encode(bytes.fromhex(source)).decode().rstrip('=').lower()
                    terms = [dict(job=jid, **data['successor'])]
                    charges = {}
                    for cost in data['expense_receipts']:
                        owner, asset, charge = costs[cost]
                        require(cost not in used and owner == actor and asset == sale['contract'], 'expense attribution')
                        used.add(cost)
                        charges[cost] = charge
                    refund = data['refund_units']
                    require(data['cost_evidence'] == terms_hash and
                            data['expenses_units'] == sum(terms_doc['cost_allowance_TEST'].values()),
                            'unbound cost declaration')
                    held[actor] += data['refund_reserve_units'] + data['expenses_units']
                    spent[actor] += refund
                    expected[actor] -= refund
                    expected[sale['buyer']] += refund
                    totals['buyer_refunds'] += refund
                    principal = data['successor']['amount']
                    require(sale['free_before'] < principal == terms_doc['price_TEST']['successor'] == 3500,
                            'counterfactual can finance successor without sale')
                    totals['committed_from_sales'] += principal
                    totals['declared_expenses'] += data['expenses_units']
                    totals['declared_reserve'] += data['refund_reserve_units']
                    retained = (sale['gross'] - principal - refund - data['expenses_units'] -
                                data['refund_reserve_units'] - sum(charges.values()) - fee - sale['seller_fee'])
                    require(retained >= 0, 'allocation exceeds realized proceeds')
                    sources[source] = dict(sale, job=jid, reinvestment=txid, principal=principal,
                        reinvestment_fee=fee, expense_receipts=charges, paid_refund=refund,
                        declared_expense=data['expenses_units'], declared_reserve=data['refund_reserve_units'],
                        residual_before_unreported_costs=retained)
                    row.update(purchase=source, refund=refund)
                elif action in {'job_submit', 'job_review', 'job_dispute', 'job_accept',
                                'job_settle', 'job_cancel', 'job_refund'}:
                    jid = data['job']
                    job = jobs[jid]
                    row.update(job=jid)
                    require(job['escrow'] > 0, 'operation on closed escrow')
                    if action in {'job_settle', 'job_cancel', 'job_refund'}:
                        settle = action == 'job_settle'
                        recipient = job['worker' if settle else 'sponsor']
                        amount = job['escrow']
                        expected[recipient] += amount
                        totals['settled' if settle else 'job_refunds'] += amount
                        row.update(recipient=recipient, amount=amount)
                        job.update(escrow=0, closed_height=height, resolution=action, payment=txid)
                elif action not in {'omega_quote_licence', 'deploy', 'invoke', 'omega_cancel_licence'}:
                    raise ValueError('unaccounted action ' + action)
                if terms:
                    row['reserved'] = {}
                    for order in terms:
                        jid, amount = order['job'], order['amount']
                        require(jid not in jobs and amount > 0, 'duplicate or empty commission')
                        jobs[jid] = dict(sponsor=actor, worker=order['worker'], amount=amount,
                                         escrow=amount, opened_height=height, reservation=txid)
                        spent[actor] += amount
                        expected[actor] -= amount
                        row['reserved'][jid] = amount
                        totals['reserved'] += amount
                require(min(expected.values()) >= 0, 'negative free balance')
            require(all(name in caps and value <= caps[name] for name, value in spent.items()),
                    'gross delegated budget exceeded')
            require(all(expected[name] >= amount for name, amount in held.items()), 'unfunded declared holdback')
            require(expected == balances(state), f'balance mismatch H{height}')
            require(set(grants) == set(compute['grants']), 'unexpected capability')
            for grant, permit in grants.items():
                require(all(compute['grants'][grant][k] == v for k,v in permit.items()),
                        'grant accounting mismatch')
            require(set(compute['jobs']) == set(jobs), 'unaccounted job')
            for key, job in jobs.items():
                actual = compute['jobs'][key]
                require(all(job[k] == actual[k] for k in ['sponsor', 'worker', 'amount', 'escrow']),
                        'wrong escrow or ownership')
                job['status'] = actual['status']
                if 'resolution' in job:
                    require(actual['status'] == ('settled' if job['resolution']=='job_settle' else 'refunded'),
                            'wrong resolution')
            outstanding = sum(row['escrow'] for row in jobs.values())
            require(all(r['balance'] == 0 for k in ('contracts','evm') for r in compute.get(k, {}).values()),
                    'unexpected VM balance')
            require(sum(expected.values()) + outstanding == supply and
                    totals['reserved'] == outstanding + totals['settled'] + totals['job_refunds'],
                    'supply or escrow conservation')
            require(signed['body']['state_root'] == ledger.state_commitment(), 'root mismatch')
            rows.append(dict(height=height, tip=tip, root=ledger.state_commitment(), transactions=txrows,
                             deltas={k:v-before[k] for k,v in expected.items() if v!=before[k]},
                             conditional_holds=dict(held), outstanding=outstanding, account_total=sum(expected.values()), cumulative_fees=totals['fees']))
        require(ledger.tip == pin['tip'] and ledger.state_commitment() == pin['root'], 'terminal mismatch')
    # Compare the public event export only after deriving the financial trajectory.
    results = json.loads((root / 'results.json').read_bytes())
    derived = [dict(height=h['height'], transaction=tx['id'], actor=tx['actor'], action=tx['action'],
                    fee=tx['fee']) for h in rows for tx in h['transactions']]
    require(results['events'] == derived, 'published transaction list does not match signed seals')
    require(results['inputs']['terms.json'] == terms_hash, 'published terms mismatch')
    require(results['pin'] == pin and results['fees'] == totals['fees'] and int(results['supply']) == supply,
            'reported terminal identity, supply or fees differ')
    require(results['holdbacks'] == sum(held.values()) and
            results['remaining'] == {k:v-spent[k] for k,v in caps.items()}, 'reported liquidity mismatch')
    require(results['job_status'] == {k:v['status'] for k,v in jobs.items()}, 'reported disposition mismatch')
    require(all(grant['revoked'] and grant['uses']==1 for grant in grants.values()), 'mandate not closed')
    require(len(grants) == len(sources) == 2 and len(price) == 2 and outstanding == 0, 'incomplete cycle')
    require(len(results['capital'])==2 and {c['purchase']['transaction'] for c in results['capital']} == set(sources),
            'reported capital sales do not match original transaction IDs')
    for allocation in results['capital']:
        sale = sources[allocation['purchase']['transaction']]
        require(sale['buyer'] == allocation['buyer'] and sale['free_before'] == allocation['free_before']
                and sale['sale_height'] == allocation['purchase']['height'], 'reported liquidity counterfactual differs')
    require(len(results['orders']) == len(terms_doc['milestones']) == 3, 'incomplete order set')
    for order, batch in zip(results['orders'], terms_doc['milestones'], strict=True):
        job = jobs[order['job']]
        require(order['agreement']['milestone'] == batch and job['status'] == 'settled' and
                job['reservation'] == order['funding']['transaction'] and
                job['payment'] == order['payment']['transaction'], 'order financial linkage')
    require(len(adverse)>=len(refusals) and {'accepted right cannot expire','deficient delivery cannot settle',
            'displaced reviewer','lost acknowledgement retry','sponsor cannot reclaim accepted principal',
            'duplicate refund','settled Job cannot pay again'} <= {q['case'] for q in refusals},
            'missing native refusal')
    require(totals['reserved']==9514 and totals['settled']==9360 and totals['job_refunds']==154 and
            totals['committed_from_sales']==7000,'expected gross cash flows')
    return dict(native_refusals=refusals,controller_observations=len(adverse)-len(refusals),scope='Keyless replay of one isolated TEST history. Declared reserves are not escrow.',
                status='PASS', pin=pin, initial=inventory, final=expected, supply=supply, collector=collector,
                gross_budget_used=dict(spent), remaining_budget={k: v-spent[k] for k,v in caps.items()},
                declared_holdbacks=dict(held), free_after_holdbacks={k:v-held[k] for k,v in expected.items()},
                totals=dict(totals), events=dict(events), unique_transactions=len(seen), outstanding=outstanding,
                jobs=jobs, grants=grants, allocations=sources, unassigned_purchases=sorted(set(price)-set(sources)), heights=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    print(json.dumps(audit(parser.parse_args().root), sort_keys=True, indent=2))
