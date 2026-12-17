"""Loaded in the browser worker after the pinned native port and #204 proof helpers."""

parts_names = ('seals', 'receipts', 'checkpoints')
private_keys = None
last_root = None
payment = None
prepared = None
checked = None


def verify_graph(parts, anchor):
    doc = decode_parts(parts)
    pins = anchor['pins']
    require(set(doc) == {'chain', 'pin', 'policy', 'genesis', *parts_names}
            and doc['chain'] == pins['chain'] and doc['pin'] == pins['pin']
            and pins['height'] == 1 and all(len(doc[k]) == anchor['height'] for k in parts_names)
            and 1 <= anchor['height'] <= 4, 'Unrecognized fixture')
    manifest = dict(schema='join-native-history-1',
                    profile=cid(raw({k: doc[k] for k in ('chain', 'pin', 'policy', 'genesis')})),
                    **{key: [] for key in parts_names})
    roots = []
    for i in range(anchor['height']):
        for key in parts_names:
            manifest[key].append(cid(raw(doc[key][i])))
        roots.append(cid(raw(manifest)))
    require(roots[0] == pins['cid'] and roots[-1] == anchor['root']
            and (not last_root or last_root in roots), 'Wrong certified prefix')
    chain, _, rows = replay(doc, False, recover=True)
    require(rows[0]['receipt']['block_hash'] == pins['tip']
            and digest(doc['checkpoints'][0]) == pins['head'], 'Wrong first checkpoint')
    return doc, chain, rows


def owner_claim(doc, chain, rows):
    # No recognition record, receipt locator, account name or wallet cache on recovery.
    public = policy(private_keys)
    matches = [item for seal in doc['seals']
               for item in seal['native_block']['body']['transactions']
               if item['body']['kind'] == 'sponsor_account'
               and item['body']['payload']['policy'] == public]
    require(len(matches) == 1, 'No unique grant for this policy')
    owner = matches[0]['body']['payload']['account']
    require(owner.startswith('legacy-') and chain.state['accounts'][owner]['policy'] == public,
            'Current owner differs')
    ticket = dict(owner=owner, policy=digest(public), chain=chain.chain_id, tx=transaction_id(matches[0]))
    return owner, receipt(doc, rows, ticket)


def dispatch(op, *args):
    global private_keys, payment, last_root, prepared, checked
    if op == 'activate' and private_keys is None:
        private_keys = fresh()
        return True
    require(private_keys is not None, 'Wallet unavailable')
    if op == 'prepare' and not last_root:
        parts, anchor, record = args
        doc, chain, _ = verify_graph(parts, anchor)
        require(chain.height == 1 and record['chain'] == chain.chain_id, 'Wrong entitlement')
        history.authenticate(doc['policy'], doc['pin'], doc['checkpoints'][-1],
                             at_unix=int(time.time()), backend=c)
        body = grant(chain, record, policy(private_keys))
        prepared = body
        last_root = anchor['root']
        return dict(body=body, proof=wallet.sign_message(c, private_keys, ledger.proof_message(body)),
                    challenge=challenge(record, body).hex())
    if op == 'verify':
        parts, anchor, nonce, answer = args
        doc, chain, rows = verify_graph(parts, anchor)
        owner, claim = owner_claim(doc, chain, rows)
        if prepared:
            require(chain.height == 2 and
                    doc['seals'][1]['native_block']['body']['transactions'][0]['body'] == prepared,
                    'Claim differs')
        else:
            require(chain.height == (4 if payment else 3), 'Wrong recovery height')
        current(doc, chain, anchor, nonce, answer)
        checked = (doc, chain, anchor, nonce, answer)
        last_root = anchor['root']
        balance, number = rows[-1]['accounts'][owner]
        result = dict(claim=claim, height=chain.height, balance=balance, account_nonce=number,
                      tip=chain.tip, root=last_root)
        if payment:
            require(rows[-1]['ids'] == [transaction_id(payment)], 'Missing payment')
            result['payment'] = dict(tx=transaction_id(payment), height=chain.height,
                receipt=cid(raw(doc['receipts'][-1])), settlement=rows[-1]['settlements'][0],
                balance=balance)
        return result
    if op == 'pay' and checked and not payment and not prepared:
        doc, chain, anchor, nonce, answer = checked
        require(chain.height == 3 and current(*checked) == 3, 'Refresh the witness response')
        owners = [n for n, a in chain.state['accounts'].items() if a['policy'] == policy(private_keys)]
        require(len(owners) == 1 and owners[0].startswith('legacy-'), 'Ambiguous control')
        tx = chain.transaction('transfer', owners[0], dict(to='bob', amount=5))
        require(tx['payload']['fee'] == 9, 'Fee changed')
        item = ledger.envelope(tx, wallet.sign_message(c, private_keys, ledger.tx_message(tx)))
        certified_time.preview_at_head(chain, [item])
        payment = item
        return item
    raise ValueError('Unsupported action')
