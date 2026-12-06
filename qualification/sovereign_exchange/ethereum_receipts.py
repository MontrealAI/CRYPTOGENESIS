"""Build and verify Ethereum event inclusion against an externally selected receipt root."""

from hashlib import sha256
import json
import re

import rlp
from trie import HexaryTrie
from trie.exceptions import BadTrieProof

from .lineage import require


SUPPORTED_TYPES = (0, 1, 2, 3, 4)


def _hex(value, size=None):
    require(type(value) is str and re.fullmatch(r'0x(?:[0-9a-f]{2})*', value), 'Invalid byte field')
    raw = bytes.fromhex(value[2:])
    require(size is None or len(raw) == size, 'Invalid byte field width')
    return raw


def _quantity(value):
    require(type(value) is str and re.fullmatch(r'0x(?:0|[1-9a-f][0-9a-f]*)', value), 'Invalid Ethereum quantity')
    return int(value, 16)


def _log(value):
    topics = value['topics']
    require(type(topics) is list and len(topics) <= 4, 'Invalid Ethereum event topics')
    return [_hex(value['address'], 20), [_hex(topic, 32) for topic in topics], _hex(value['data'])]


def _receipt(value):
    kind = _quantity(value['type'])
    status = _quantity(value['status'])
    require(kind in SUPPORTED_TYPES and status in (0, 1), 'Unsupported transaction receipt')
    payload = rlp.encode([status, _quantity(value['cumulativeGasUsed']), _hex(value['logsBloom'], 256),
                          [_log(log) for log in value['logs']]])
    return bytes([kind]) + payload if kind else payload


def make_anchor(chain_id, genesis, header):
    """Select the execution fields whose provenance the caller must establish."""
    anchor = {'chain_id': chain_id, 'genesis': genesis, 'number': _quantity(header['number']),
              'block_hash': header['hash'], 'receipts_root': header['receiptsRoot']}
    anchor_digest(anchor)
    return anchor


def anchor_digest(anchor):
    require(set(anchor) == {'chain_id', 'genesis', 'number', 'block_hash', 'receipts_root'}, 'Unexpected anchor fields')
    require(type(anchor['chain_id']) is int and anchor['chain_id'] > 0
            and type(anchor['number']) is int and anchor['number'] >= 0, 'Invalid chain or block number')
    for name in ('genesis', 'block_hash', 'receipts_root'):
        _hex(anchor[name], 32)
    return sha256(json.dumps(anchor, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()


def build_proof(anchor, receipts, index):
    """Rebuild the trie from complete RPC receipts and retain one inclusion path."""
    require(type(index) is int and 0 <= index < len(receipts), 'Missing selected receipt')
    trie = HexaryTrie(db={})
    for position, value in enumerate(receipts):
        require(_quantity(value['transactionIndex']) == position and value['blockHash'] == anchor['block_hash']
                and _quantity(value['blockNumber']) == anchor['number'], 'Receipt sequence or block differs')
        trie[rlp.encode(position)] = _receipt(value)
    require(trie.root_hash == _hex(anchor['receipts_root'], 32), 'Rebuilt receipt root differs from the selected block')
    return {'anchor_sha256': anchor_digest(anchor), 'transaction_index': index,
            'nodes': ['0x' + rlp.encode(node).hex() for node in trie.get_proof(rlp.encode(index))]}


def verify_logs(anchor, selected_pin, proof, expected_logs):
    """Verify exact ordered log positions under the supplied anchor pin."""
    require(anchor_digest(anchor) == selected_pin == proof['anchor_sha256'], 'Receipt anchor differs from the selected pin')
    index = proof['transaction_index']
    require(type(index) is int and index >= 0, 'Invalid transaction index')
    try:
        nodes = tuple(rlp.decode(_hex(node)) for node in proof['nodes'])
        raw = HexaryTrie.get_from_proof(_hex(anchor['receipts_root'], 32), rlp.encode(index), nodes)
    except (BadTrieProof, rlp.DecodingError) as error:
        raise ValueError('Invalid Ethereum receipt inclusion path') from error
    require(bool(raw), 'Selected receipt is absent')
    if raw[0] < 0xc0:
        require(raw[0] in SUPPORTED_TYPES[1:], 'Unsupported typed receipt')
        raw = raw[1:]
    status, _, bloom, logs = rlp.decode(raw)
    require(status == b'\x01' and len(bloom) == 256, 'Selected receipt did not succeed')
    require(bool(expected_logs), 'Select at least one exact event')
    for position, expected in expected_logs.items():
        require(type(position) is int and 0 <= position < len(logs) and logs[position] == _log(expected),
                'Selected emitter, topics, data or event position differs')
    return {'anchor_sha256': selected_pin, 'transaction_index': index,
            'payload_sha256': sha256(raw).hexdigest(), 'verified_log_positions': sorted(expected_logs)}
