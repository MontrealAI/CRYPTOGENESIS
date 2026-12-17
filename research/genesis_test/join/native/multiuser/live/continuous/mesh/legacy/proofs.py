"""Private JOIN-1 history and challenge-bound current-head checks."""
import json
import time
from cryptogenesis import history, wallet
from port import c, digest, replay
from proof_mirror import PARTS, cid, local, prefix, publish, raw, require
from archive_replay import verify_archive
from recognition import REWARD


def retain(folder, doc):
    folder.mkdir(mode=0o700, exist_ok=True)
    profile = {k: doc[k] for k in ('chain', 'genesis', 'policy', 'pin')}
    manifest = dict(schema='join-native-history-1', profile=cid(raw(profile)),
                    **{k: [cid(raw(x)) for x in doc[k]] for k in PARTS})
    root = cid(raw(manifest))
    pins = dict(chain=doc['chain'], pin=doc['pin'], height=1,
                cid=cid(prefix(manifest, 1)), tip=doc['checkpoints'][0]['statement']['block_id'],
                head=digest(doc['checkpoints'][0]))
    rows, blocks = verify_archive(doc, pins, manifest, root)
    for key, value in blocks.items():
        if (folder/key).exists():
            require(local(folder, key) == value.encode(), 'Retained object changed')
        else:
            publish(folder/key, value.encode())
    return dict(pins=pins, root=root, height=len(rows))


def restore(folder, anchor):
    def get(key):
        data = local(folder, key)
        obj = json.loads(data)
        require(raw(obj) == data, 'Noncanonical public data')
        return obj
    m = get(anchor['root'])
    require(all(len(m[k]) == anchor['height'] for k in PARTS) and 1 <= anchor['height'] <= 512,
            'Unexpected length')
    doc = get(m['profile'])
    for k in PARTS:
        doc[k] = [get(key) for key in m[k]]
    verify_archive(doc, anchor['pins'], m, anchor['root'])
    chain, _, rows = replay(doc, False, recover=True)
    return doc, chain, rows


def receipt(doc, rows, ticket):
    owner = ticket['owner']
    grants = [(i, tx) for i, seal in enumerate(doc['seals'])
              for tx in seal['native_block']['body']['transactions']
              if tx['body']['kind'] == 'sponsor_account' and tx['body']['payload']['account'] == owner]
    require(len(grants) == 1, 'Grant absent or repeated')
    i, tx = grants[0]
    b = tx['body']
    require(doc['chain'] == ticket['chain'] and b['actor'] == 'sponsor' and
            b['payload']['amount'] == REWARD and digest(b['payload']['policy']) == ticket['policy']
            and rows[i]['ids'] == [ticket['tx']] and rows[i]['accounts'][owner] == [REWARD, 0],
            'Wrong reward')
    return dict(height=i+1, tx=ticket['tx'], settlement=rows[i]['settlements'][0],
                receipt=cid(raw(doc['receipts'][i])), reward=REWARD)


def message(anchor, nonce, issued):
    return b'GENESIS-LEGACY/live-TEST/v1\0' + raw(dict(anchor=anchor, nonce=nonce, issued=issued))


def respond(bank, anchor, nonce):
    # Fixture only. Sign the coordinator's own retained head, never a reader-supplied root.
    require(bank.current.height == anchor['height'] and bank.current.chain_id == anchor['pins']['chain'],
            'Head disagreement')
    issued = int(time.time())
    msg = message(anchor, nonce, issued)
    return dict(issued=issued, approvals={name: wallet.sign_message(c, keys, msg)
                                         for name, keys in list(bank.wk.items())[:2]})


def current(doc, chain, anchor, nonce, answer, now=None):
    now = int(time.time()) if now is None else now
    issued = answer['issued']
    require(type(issued) is int and 0 <= now-issued <= 60, 'Live answer expired')
    a, _ = history.authenticate(doc['policy'], anchor['pins']['pin'], doc['checkpoints'][-1],
                                minimum_height=anchor['height'], at_unix=now, backend=c)
    require(a['height'] == chain.height == anchor['height'] and a['block_id'] == chain.tip
            and a['state_root'] == chain.state_commitment(), 'Stale checkpoint')
    history.verify_approvals(doc['policy'], answer['approvals'], message(anchor, nonce, issued), c)
    return a['height']
