"""Upgrade existing public AGIALPHA event observations to receipt-inclusion evidence."""

from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from .ethereum_receipts import anchor_digest, build_proof, make_anchor, verify_logs
from .lineage import ETHEREUM, INTERIM, OFFICIAL, VAULT, _request, require, rpc


GENESIS = '0xd4e56740f876aef8c010b86a40d5f56745a118d0906a34e69aec8c0db1cb8fa3'
GENESIS_PROVIDERS = (ETHEREUM[1], 'https://rpc.mevblocker.io')
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
DEPOSIT = '0xf5681f9d0db1b911ac18ee83d515a1cf1051853a9eae418316a2fdf7dea427c5'
RESCUE = '0x9b793652de97f04c5168920587bad4b1c6345295a8f5ad31c59ff946a26f91d2'
ZERO_TOPIC = '0x' + '0' * 64
VAULT_TOPIC = '0x' + VAULT[2:].rjust(64, '0')
SCALE = 10**12


def selected_log(log):
    return {name: log[name] for name in ('address', 'topics', 'data')}


def index_input(observation, withdrawal):
    events = observation['events']
    rows = [(kind, log) for kind in ('mint', 'burn', 'vault') for log in events[kind]]
    rows.append(('administrative_withdrawal', withdrawal))
    blocks = defaultdict(list)
    seen = set()
    for kind, log in rows:
        key = log['blockHash'], log['logIndex']
        require(key not in seen, 'Duplicate event in the historical input')
        seen.add(key)
        blocks[log['blockNumber'], log['blockHash']].append((kind, log))
    return blocks


def block_evidence(entry):
    (height, block_hash), expected = entry
    first, second = (rpc(url, 'eth_getBlockByNumber', (height, False)) for url in ETHEREUM)
    anchor = make_anchor(1, GENESIS, first)
    require(anchor == make_anchor(1, GENESIS, second) and anchor['block_hash'] == block_hash,
            'Independent endpoint observations differ from the historical block')
    require(first['transactions'] == second['transactions'], 'Observed transaction rosters differ')
    response = _request(ETHEREUM[1], {'jsonrpc': '2.0', 'id': 1, 'method': 'eth_getBlockReceipts', 'params': [height]})
    receipts = response['result']
    require(type(receipts) is list and [r['transactionHash'] for r in receipts] == first['transactions'],
            'Receipt provider did not return the full observed roster')

    # Build one proof for every receipt selected by the existing event observations.
    selected = defaultdict(list)
    for kind, log in expected:
        selected[first['transactions'].index(log['transactionHash'])].append((kind, log))
    claims = []
    for index, kinds in selected.items():
        receipt = receipts[index]
        proof = build_proof(anchor, receipts, index)
        pin = anchor_digest(anchor)
        positions = {}
        physical = {}
        for kind, observed in kinds:
            (position,) = (p for p, log in enumerate(receipt['logs']) if log['logIndex'] == observed['logIndex'])
            require(selected_log(receipt['logs'][position]) == selected_log(observed), 'Prior event differs from its receipt')
            positions[kind] = position
            physical[position] = selected_log(observed)
        if 'vault' in positions:
            vault_log = physical[positions['vault']]
            sender, recipient = vault_log['topics'][1:]
            vault_amount = int(vault_log['data'][2:66], 16)
            issued = int(vault_log['data'][66:130], 16)
            mint = physical[positions['mint']]
            require(mint['address'] == OFFICIAL and mint['topics'] == [TRANSFER, ZERO_TOPIC, recipient]
                    and int(mint['data'], 16) == issued == vault_amount * SCALE,
                    'Vault issuance terms differ across the matched receipt events')
            (transfer,) = (p for p, log in enumerate(receipt['logs']) if log['address'] == INTERIM
                           and log['topics'] == [TRANSFER, sender, VAULT_TOPIC] and int(log['data'], 16) == vault_amount)
            physical[transfer] = selected_log(receipt['logs'][transfer])
            positions['interim_credit'] = transfer
        if 'administrative_withdrawal' in positions:
            rescue = physical[positions['administrative_withdrawal']]
            require(rescue['address'] == VAULT and rescue['topics'][1] == '0x' + INTERIM[2:].rjust(64, '0'),
                    'Observed withdrawal uses a different vault or token')
            (transfer,) = (p for p, log in enumerate(receipt['logs']) if log['address'] == INTERIM
                           and log['topics'] == [TRANSFER, VAULT_TOPIC, rescue['topics'][2]]
                           and int(log['data'], 16) == int(rescue['data'], 16))
            physical[transfer] = selected_log(receipt['logs'][transfer])
            positions['interim_debit'] = transfer
        verified = verify_logs(anchor, pin, proof, physical)
        economic_amounts(positions, physical)
        claims.append({'transaction_hash_observed_by_rpc': receipt['transactionHash'], 'positions': positions,
                       'logs': physical, 'proof': proof, 'verification': verified})
    return {'anchor': anchor, 'anchor_sha256': anchor_digest(anchor), 'receipt_count': len(receipts), 'claims': claims}


def capture(observation, withdrawal):
    require(all(rpc(url, 'eth_chainId') == '0x1' for url in (*ETHEREUM, GENESIS_PROVIDERS[1])),
            'Unexpected source chain identity')
    require(all(rpc(url, 'eth_getBlockByNumber', ('0x0', False))['hash'] == GENESIS for url in GENESIS_PROVIDERS),
            'Archive providers disagree on the selected genesis')
    entries = sorted(index_input(observation, withdrawal).items(), key=lambda entry: int(entry[0][0], 16))
    completed, failures = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(block_evidence, entry) for entry in entries]
        for entry, job in zip(entries, jobs):
            try:
                completed.append(job.result())
            except (OSError, ValueError, KeyError, TypeError) as error:
                failures.append({'block_hash': entry[0][1], 'reason': str(error)})
    return {'schema': 'sovereign.exchange.historical.receipt-audit.v1', 'providers': list(ETHEREUM),
            'genesis_providers': list(GENESIS_PROVIDERS),
            'anchor_scope': 'Provider-agreed historic execution roots. Receipt inclusion is verified against those roots.',
            'consensus_finality_independently_verified': False, 'blocks': completed, 'failures': failures}


def economic_amounts(positions, logs):
    events = {kind: logs[position] for kind, position in positions.items()}
    require(set(events) <= {'mint', 'burn', 'vault', 'interim_credit', 'administrative_withdrawal', 'interim_debit'},
            'Unknown historical event classification')
    amounts = {}
    for kind, zero_index in (('mint', 1), ('burn', 2)):
        if kind in events:
            log = events[kind]
            require(log['address'] == OFFICIAL and len(log['topics']) == 3 and log['topics'][0] == TRANSFER
                    and log['topics'][zero_index] == ZERO_TOPIC and log['topics'][3 - zero_index] != ZERO_TOPIC,
                    'Official supply event differs from its classification')
            amounts[kind] = int(log['data'], 16)
    require(('vault' in events) == ('interim_credit' in events), 'Missing paired vault credit')
    if 'vault' in events:
        vault, deposit, mint = (events[kind] for kind in ('vault', 'interim_credit', 'mint'))
        require(vault['address'] == VAULT and len(vault['topics']) == 3 and vault['topics'][0] == DEPOSIT
                and len(vault['data']) == 130, 'Vault deposit event differs')
        amounts['vault'] = int(vault['data'][66:], 16)
        amounts['interim_credit'] = int(vault['data'][2:66], 16)
        require(deposit['address'] == INTERIM and deposit['topics'] == [TRANSFER, vault['topics'][1], VAULT_TOPIC]
                and int(deposit['data'], 16) == amounts['interim_credit']
                and mint['topics'][2] == vault['topics'][2]
                and amounts['mint'] == amounts['vault'] == amounts['interim_credit'] * SCALE,
                'Vault transfer, mint and exact denominations do not reconcile')
    require(('administrative_withdrawal' in events) == ('interim_debit' in events), 'Missing paired vault debit')
    if 'administrative_withdrawal' in events:
        withdrawal, debit = (events[kind] for kind in ('administrative_withdrawal', 'interim_debit'))
        require(withdrawal['address'] == VAULT and len(withdrawal['topics']) == 3 and withdrawal['topics'][0] == RESCUE
                and withdrawal['topics'][1] == '0x' + INTERIM[2:].rjust(64, '0') and debit['address'] == INTERIM
                and debit['topics'] == [TRANSFER, VAULT_TOPIC, withdrawal['topics'][2]]
                and int(debit['data'], 16) == int(withdrawal['data'], 16), 'Vault withdrawal and transfer do not reconcile')
        amounts['administrative_withdrawal'] = amounts['interim_debit'] = int(debit['data'], 16)
    return amounts


def verify_document(bundle, selected_pins):
    counts = defaultdict(int)
    totals = defaultdict(int)
    seen, blocks = set(), set()
    require(bundle['schema'] == 'sovereign.exchange.historical.receipt-audit.v1', 'Unsupported historical proof format')
    for block in bundle['blocks']:
        block_id = block['anchor']['block_hash']
        pin = selected_pins[block_id]
        require(block_id not in blocks and pin == block['anchor_sha256'], 'Unexpected or duplicate historical anchor')
        blocks.add(block_id)
        for claim in block['claims']:
            logs = {int(position): entry for position, entry in claim['logs'].items()}
            result = verify_logs(block['anchor'], pin, claim['proof'], logs)
            require(result == claim['verification'], 'Stored receipt verification differs')
            for kind, position in claim['positions'].items():
                key = block['anchor']['block_hash'], result['transaction_index'], position
                require(key not in seen and position in logs, 'Missing or repeated proved economic event')
                seen.add(key)
                counts[kind] += 1
            for kind, amount in economic_amounts(claim['positions'], logs).items():
                totals[kind] += amount
    require(blocks == set(selected_pins), 'Historical evidence misses one or more selected anchors')
    return {'proved_blocks': len(blocks), 'proved_events': dict(sorted(counts.items())),
            'proved_raw_totals': {kind: str(amount) for kind, amount in sorted(totals.items())},
            'capture_failures': len(bundle['failures'])}


def main():
    command = ArgumentParser(description=__doc__)
    modes = command.add_subparsers(dest='mode', required=True)
    produce = modes.add_parser('capture')
    produce.add_argument('observation', type=Path)
    produce.add_argument('withdrawal', type=Path)
    produce.add_argument('output', type=Path)
    replay = modes.add_parser('verify')
    replay.add_argument('evidence', type=Path)
    replay.add_argument('anchor_pins', type=Path)
    replay.add_argument('--pins-sha256', required=True)
    args = command.parse_args()
    if args.mode == 'capture':
        result = capture(json.loads(args.observation.read_bytes()), json.loads(args.withdrawal.read_bytes()))
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
        return
    pins = args.anchor_pins.read_bytes()
    require(sha256(pins).hexdigest() == args.pins_sha256, 'Historical anchor list differs from the selected digest')
    print(json.dumps(verify_document(json.loads(args.evidence.read_bytes()), json.loads(pins)), sort_keys=True))


if __name__ == '__main__':
    main()
