"""Offline execution ancestry, signer and inclusion check for the isolated W1 cohort.

Consumes the read-only repro_eth capture. Requires no keys and makes no requests.
The baseline checkpoint and recorded finality attestations are external anchors.
This reader verifies the EL path and tries, not beacon consensus or observation time.
"""
import argparse
import json
from pathlib import Path

from eth_account import Account
from eth_utils import keccak
import rlp
from trie import HexaryTrie

if __package__:
    from .equiv_proofs import data, number, encode_header, require
else:
    from equiv_proofs import data, number, encode_header, require


def signed_bytes(tx):
    """Reconstruct the exact signed EIP-1559 wire encoding in memory."""
    require(number(tx['type']) == 2 and number(tx['chainId']) == 184184, 'unexpected transaction kind')
    require(tx['accessList'] == [] and number(tx['v']) in (0,1), 'unexpected access list or parity')
    require(number(tx['maxPriorityFeePerGas']) == 10**9 and number(tx['maxFeePerGas']) == 3*10**9,
            'fee configuration differs')
    dest = b'' if tx['to'] is None else data(tx['to'])
    fields = [number(tx[k]) for k in ('chainId','nonce','maxPriorityFeePerGas','maxFeePerGas','gas')]
    sig = [number(tx[k]) for k in ('v','r','s')]
    fields.extend([dest, number(tx['value']), data(tx['input']), [], *sig])
    wire = b'\x02'+rlp.encode(fields)
    require(keccak(wire) == data(tx['hash']), 'signed transaction hash mismatch')
    require(Account.recover_transaction(wire).lower() == tx['from'].lower(), 'transaction signer mismatch')
    return wire


def receipt_bytes(rc):
    require(number(rc['type']) == 2 and number(rc['status']) == 1, 'wrong receipt kind or failed action')
    logs = [[data(log['address']),[data(topic) for topic in log['topics']], data(log['data'])]
            for log in rc['logs']]
    return b'\x02'+rlp.encode([1,number(rc['cumulativeGasUsed']),data(rc['logsBloom']),logs])


def verify_block(block, get, expected, seen):
    height = number(block['number'])
    require(keccak(encode_header(block)) == data(block['hash']), 'EL header hash mismatch')
    txs, receipts = HexaryTrie({}), HexaryTrie({})
    cumulative = 0
    for i, txid in enumerate(block['transactions']):
        require(txid not in seen and expected.get(txid) == height, 'unexpected transaction or position')
        seen.add(txid)
        tx = get('eth_getTransactionByHash',txid)
        rc = get('eth_getTransactionReceipt',txid)
        require(tx['hash'] == rc['transactionHash'] == txid, 'wrong transaction identity')
        for row in (tx,rc):
            require(row['blockHash'] == block['hash'] and number(row['blockNumber']) == height
                    and number(row['transactionIndex']) == i, 'wrong receipt or transaction position')
        fee = min(number(tx['maxFeePerGas']), number(block['baseFeePerGas'])+number(tx['maxPriorityFeePerGas']))
        cumulative += number(rc['gasUsed'])
        require(fee == number(rc['effectiveGasPrice']) and cumulative == number(rc['cumulativeGasUsed']),
                'wrong fee or cumulative gas')
        index = rlp.encode(i)
        txs[index] = signed_bytes(tx)
        receipts[index] = receipt_bytes(rc)
    require(cumulative == number(block['gasUsed']), 'used gas mismatch')
    require(txs.root_hash == data(block['transactionsRoot']), 'transaction inclusion mismatch')
    require(receipts.root_hash == data(block['receiptsRoot']), 'receipt inclusion mismatch')


def verify(doc, archive):
    def get(method,*args):
        return archive[json.dumps([method,*args],separators=(',',':'))]
    gate, end = doc['gate']['checkpoint'], doc['terminal']
    start, stop = gate['height'], end['height']
    require(0 < start < stop, 'nonadvancing or invalid checkpoint')
    checkpoints = [gate,end]
    expected = {}
    for run in doc['runs']:
        require(run['deployment'] not in expected, 'repeated deployment')
        expected[run['deployment']] = run['opening']
        for row in run['rows']:
            cp = row['checkpoint']
            checkpoints.append(cp)
            for h, txid in zip(row['heights'],row['txs'],strict=True):
                require(txid not in expected and run['opening'] < h <= cp['height'], 'wrong action range')
                expected[txid] = h
    require(len(expected) == 42*len(doc['runs']) > 0, 'cohort size')
    seen, headers, parent = set(), {}, None
    for h in range(start,stop+1):
        block = get('eth_getBlockByNumber',hex(h),False)
        require(number(block['number']) == h, 'wrong EL height')
        if parent is not None:
            require(block['parentHash'] == parent, 'broken ancestry')
        verify_block(block,get,expected,seen)
        headers[h] = block
        parent = block['hash']
    require(seen == set(expected), 'missing action')
    for cp in checkpoints:
        block = headers[cp['height']]
        require(block['hash'] == cp['execution_hash'] and block['stateRoot'] == cp['state_root']
                and block['receiptsRoot'] == cp['receipts_root'], 'incorrect checkpoint reference')
    return dict(headers=len(headers), first_height=start, last_height=stop, terminal_hash=parent,
                transactions_and_receipts=len(seen), deployments=len(doc['runs']),
                checkpoint_heights=sorted({cp['height'] for cp in checkpoints}))


def read(path):
    def unique(items):
        obj = dict(items)
        require(len(items) == len(obj), 'duplicate field')
        return obj
    return json.loads(path.read_bytes(),object_pairs_hook=unique)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('eth_json',type=Path)
    parser.add_argument('readback',type=Path)
    opts = parser.parse_args()
    print(json.dumps(verify(read(opts.eth_json), read(opts.readback)), sort_keys=True))
