"""Recheck independently pinned Ethereum storage paths for the AGIALPHA accounting inputs."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from eth_hash.auto import keccak
import rlp
from trie import HexaryTrie

from .lineage import INTERIM, OFFICIAL, PROXY_SLOTS, VAULT, require, unhex, verify_account


def verify(path, pinned_hash, pinned_root, pinned_evidence):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == pinned_evidence, 'Ethereum storage evidence differs from the selected digest')
    evidence = json.loads(raw)
    anchor = evidence['anchor']
    require(anchor['hash'] == pinned_hash and anchor['stateRoot'] == pinned_root,
            'Ethereum storage witness differs from the selected execution checkpoint')
    rows = evidence['observations']
    require(set(rows) == {'official', 'interim', 'beacon', 'interim_implementation'} and not evidence['failures'],
            'Unexpected or incomplete Ethereum storage witness set')
    require(rows['interim']['address'] == INTERIM and rows['official']['address'] == OFFICIAL,
            'Ethereum token address differs from the selected lineage')
    for name, row in rows.items():
        proof = row['proof']
        actual_code = verify_account(pinned_root, row['address'], proof)
        require(actual_code == unhex(row['account_code_keccak256'], 32), 'Deployed account code differs')
        root = unhex(proof['storageHash'], 32)
        require(len(row['slots']) == len(proof['storageProof']) == len(row['values']), 'Storage roster differs')
        for label, slot in row['slots'].items():
            indices = [entry for entry in proof['storageProof'] if int(entry['key'], 16) == int(slot, 16)]
            require(len(indices) == 1, 'Missing or duplicate pinned storage slot')
            witness = indices[0]
            nodes = tuple(rlp.decode(unhex(node)) for node in witness['proof'])
            leaf = HexaryTrie.get_from_proof(root, keccak(unhex(slot, 32)), nodes)
            value = int.from_bytes(rlp.decode(leaf), 'big') if leaf else 0
            require(value == int(witness['value'], 16) == int(row['values'][label]), 'Storage proof and recorded value differ')

    for name, address, layout_pin_field in (('official', OFFICIAL, 'official'),
                                           ('interim', INTERIM, 'interim_implementation')):
        raw = path.with_name(name + '-verified-layout.json').read_bytes()
        require(sha256(raw).hexdigest() == evidence['compiled_layout_sha256'][layout_pin_field],
                'Compiler-derived storage layout differs from its selected digest')
        layout = json.loads(raw)['layout']['storage']
        (supply,) = (int(item['slot']) for item in layout if item['label'] == '_totalSupply')
        (balances,) = (int(item['slot']) for item in layout if item['label'] == '_balances')
        slots = {'total_supply': '0x' + supply.to_bytes(32, 'big').hex(),
                 'vault_balance': '0x' + keccak(unhex(VAULT, 20).rjust(32, b'\0') + balances.to_bytes(32, 'big')).hex()}
        require(all(rows[name]['slots'][key] == value for key, value in slots.items()),
                f'{address} requested slots do not follow the compiled layout')

    require(rows['interim']['slots']['beacon'] == PROXY_SLOTS['beacon']
            and f"0x{int(rows['interim']['values']['beacon']):040x}" == rows['beacon']['address']
            and evidence['interim_implementation_matching_view'] == rows['interim_implementation']['address'],
            'Interim proxy or recorded beacon implementation differs')
    return {'block_number': int(anchor['number'], 16), 'proved_official_supply_raw': rows['official']['values']['total_supply'],
            'proved_interim_supply_raw': rows['interim']['values']['total_supply'],
            'proved_interim_vault_balance_raw': rows['interim']['values']['vault_balance'],
            'beacon_getter_provenance': 'MATCHING_RPC_VIEW'}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--block-hash', required=True)
    parser.add_argument('--state-root', required=True)
    parser.add_argument('--evidence-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.evidence, args.block_hash, args.state_root, args.evidence_sha256), sort_keys=True))


if __name__ == '__main__':
    main()
