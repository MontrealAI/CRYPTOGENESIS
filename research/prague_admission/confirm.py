"""Check seven attempted IDs against independent native replay. Never broadcasts."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from cryptogenesis.wallet import read_json
from qualification.prague.developer.verify import verify


def require(ok):
    if not ok:
        raise ValueError('incomplete admission or mismatched receipt, retain the original ID')


def reconcile(root, pin, rows):
    start = read_json(root/'opening.json')
    height, tip = start['height'], start['block_id']
    clients = read_json(root/'clients.json')
    require([x['client'] for x in clients] == ['forge', 'cast', 'hardhat', 'viem', 'ethers', 'web3', 'chromium'])
    require(clients[-1]['lostReply'] is True)
    events = read_json(root/'admission.json')
    directory = root/'attempts'
    require({p.name for p in directory.iterdir()} ==
            {f'{i}.{name}.json' for i in range(7) for name in ('before','queued')})
    require(start['chain_id'] == pin['chain_id'] and len(rows) == len(events) == 7)
    ids = []
    for i, (client, event, record) in enumerate(zip(clients, events, rows, strict=True)):
        tx, receipt = record['transaction'], record['receipt']
        key = tx['hash'][2:]
        expected = dict(id=key, chain_id=start['chain_id'], height=height, tip=tip,
                        actor='sponsor-0', nonce=i)
        require(read_json(directory/f'{i}.before.json') == expected)
        require(read_json(directory/f'{i}.queued.json') == event)
        require(event['admission'] == 'queued' and event['id'] == key and key not in ids)
        require(tx['hash'] == client['hash'] == receipt['transactionHash'] == '0x'+key)
        require(tx['nativeChainId'] == start['chain_id'] and tx['nonce'] == hex(i))
        height += 1
        require(tx['blockNumber'] == hex(height) and client['height'] == height and receipt['status'] == '0x1')
        ids.append(key)
        tip = tx['nativeBlockId']
    require(height == pin['height'] and tip == pin['block_id'])
    require(any(e['forced_drop'] and e['lookups'] for e in events))
    return dict(verified_ids=ids, heights=[start['height']+1, height], chain_id=start['chain_id'],
                lookups=sum(e['lookups'] for e in events), authority='NONE', scope='disposable developer TEST')


if __name__ == '__main__':
    folder, digest = Path(sys.argv[1]), sys.argv[2]
    require(sha256((folder/'head.json').read_bytes()).hexdigest() == digest)
    terminal = read_json(folder/'head.json')
    history = verify(folder, terminal)
    print(json.dumps(reconcile(folder, terminal, history['records']), indent=2))
