import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import block_id
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from sovereign_compute import native_sdk

parser = argparse.ArgumentParser(description='Authenticate the preserved h53–h57 native witness and h57 Geth control.')
parser.add_argument('--history', required=True, type=Path)
parser.add_argument('--geth', required=True, type=Path)
args = parser.parse_args()
root = args.history
trusted = {}
for name, expected in [('h53-pins.json', 'f0b03192fd5271e6919baa3dd41b942e76a0102c4af451bf66c23b4ba0838b60'),
                       ('pins.json', '1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9')]:
    blob = (root/name).read_bytes()
    assert sha256(blob).hexdigest() == expected
    trusted[name] = json.loads(blob)
manager = json.loads((root/'h53-reconciliation.json').read_bytes())['addresses']['AGIJobManager']
geth = json.loads(args.geth.read_bytes())['receipts']['supplement-assign-buyer-explicit-acceptance']
seal = seal_reader(root/'seals')
with closing(NativeHistory(json.loads((root/'genesis.json').read_bytes()), trusted['pins.json']['chain_id'],
                           seal, retain_blocks=False)) as history:
    prefix, _ = history.advance(53, trusted['h53-pins.json']['tip'])
    assert pins(prefix) == trusted['h53-pins.json']
    before, _ = history.advance(56, block_id(seal(56)['native_block']['body']))
    after, blocks = history.advance(57, trusted['pins.json']['tip'])
    assert pins(after) == trusted['pins.json']
    packet, = blocks[-1]['body']['transactions']
    txid = transaction_id(packet)
    proof = native_sdk.record_proof(after, 'receipts', txid)
    receipt = native_sdk.verify_record_proof(proof, pins(after)['root'], 'receipts', txid)
    orig = before.state['compute']['evm'][manager]
    current = after.state['compute']['evm'][manager]
    assert orig == current and len(orig['storage']) == 95 and receipt['status'] == 'reverted'
    assert receipt['fee'] == 2_000_003 and 'evm' not in receipt
    assert geth['height'] == 57 and geth['contract_slots_before'] == 95
    assert geth['contract_slots_after_geth'] == 101 and geth['geth_message_gas'] == 216363
    print(json.dumps({'manager': manager, 'parent': pins(before), 'terminal': pins(after), 'receipt': receipt, 'tx_id': txid,
                      'native_slots': [len(orig['storage']), len(current['storage'])],
                      'manager_row_sha256': sha256(canonical(orig)).hexdigest(),
                      'verified_receipt_proof_bytes': len(canonical(proof)), 'standalone_geth': geth},
                      indent=2, sort_keys=True))
