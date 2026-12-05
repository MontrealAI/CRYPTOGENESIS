"""Verify state-page and slot proofs on one synthetic v5 snapshot."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace


def word(value):
    return f'{value:064x}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-checkout', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.candidate_checkout.resolve()))

    from cryptogenesis import application_storage, evm_storage, evm_storage_tree as tree, state_pages
    from cryptogenesis.codec import canonical
    from sovereign_compute import native_sdk, prague_state_intent

    addresses = ('a' * 40, 'b' * 40)
    slots = {word(i): word(i+1) for i in range(257)}
    contract = {'code': '6000', 'nonce': 1, 'balance': 0}
    compute = {'evm': {address: {**contract, 'storage': tree.SlotTree.from_slots(slots)} for address in addresses},
               'storage': {'profile': application_storage.PROFILE, 'pages': 16, 'reserved_bytes': 3_000_000},
               'contracts': {}, 'jobs': {}, 'grants': {}, 'receipts': {}, 'retired_jobs': {}, 'retired_job_bytes': 0,
               evm_storage.ACTIVATION: 6}
    state = {'accounts': {'owner': {'balance': 25}}, 'compute': compute,
             'evolution_registry': {'active': {'evm': {'implementation': prague_state_intent.PROFILE}}}}
    manifest = state_pages.index(state)
    root = state_pages.root(manifest)
    objects = list(state_pages.snapshot_objects(state, manifest))
    payloads = dict(objects)
    assert len(objects) == len(payloads) == len(manifest['pages']) + 513
    assert len(manifest['pages']) == 3
    assert manifest['evm_storage_words'] == 514
    assert all(state_pages.object_digest(payload) == identity for identity, payload in objects)
    recovered = state_pages.restore(manifest, payloads.__getitem__)
    assert recovered == state and state_pages.root(state_pages.index(recovered)) == root
    address = addresses[0]
    header_proof = native_sdk.record_proof(SimpleNamespace(_state=state), 'evm', address)
    header = native_sdk.verify_record_proof(header_proof, root, 'evm', address)
    for slot, expected in ((word(42), word(43)), (word(999), None)):
        restored_slots = recovered['compute']['evm'][address]['storage']
        proved = tree.verify_proof(header['storage']['root'], slot, restored_slots.proof(slot),
                                   count=header['storage']['count'])
        assert proved == expected
    object_key = header['storage']['root']
    payloads[object_key] = {**payloads[object_key], 'count': 256}
    try:
        state_pages.restore(manifest, payloads.__getitem__)
    except ValueError:
        pass
    else:
        raise ValueError('checkpoint accepted changed slot-node content')

    summary = {'scope': 'synthetic state-page composition without a finality claim',
               'schema': manifest['schema'], 'authenticated_active_words': manifest['evm_storage_words'],
               'unique_objects': len(objects), 'flat_pages': len(manifest['pages']),
               'manifest_bytes': len(canonical(manifest)), 'header_proof_bytes': len(canonical(header_proof)),
               'state_pages_source_sha256': sha256(Path(state_pages.__file__).read_bytes()).hexdigest(),
               'checks': ['same committed root cold restore', 'shared slot objects deduplicated',
                          'present and absent slot proofs', 'altered content refused']}
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
