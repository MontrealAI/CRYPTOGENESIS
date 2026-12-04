"""Compare authenticated six-slot updates on identical predecessor data."""

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns


SIZES = (95, 1024, 4096, 12000)
REPETITIONS = 7
ADDRESS = 'f' * 40


def word(label, number):
    return sha256(f'r13-slot-benchmark/{label}/{number}'.encode('ascii')).hexdigest()


def vector(size, shape):
    old = {word('position', index): word('initial', index) for index in range(size)}
    delta = {word('position', size + index): word('inserted', index) for index in range(6)}
    if shape == 'mixed':
        delta = dict(list(delta.items())[:3])
        delta.update({word('position', 0): None, word('position', 1): None, word('position', 2): word('updated', 2)})
    return old, delta


def update_flat(predecessor, delta):
    updated = predecessor.copy()
    for key, value in delta.items():
        if value is None:
            updated.pop(key)
        else:
            updated[key] = value
    return updated


def suite(size, shape):
    from ethereum.prague import trie as eels
    from ethereum_types.bytes import Bytes32
    from ethereum_types.numeric import U256

    from cryptogenesis import evm_storage_tree as sparse, state_pages
    from cryptogenesis.codec import CodecError, canonical
    from sovereign_compute import evm

    initial, delta = vector(size, shape)
    expected = update_flat(initial, delta)
    native_record = {'code': '6000', 'nonce': 1, 'balance': 0, 'storage': expected}
    try:
        evm.validate_world({ADDRESS: native_record})
        v4 = 'admitted account storage size'
    except ValueError as error:
        v4 = str(error)

    native = sparse.SlotTree.from_slots(initial)
    eels_initial = {Bytes32(bytes.fromhex(slot)): U256(int(value, 16)) for slot, value in initial.items()}
    eels_delta = [(Bytes32(bytes.fromhex(slot)), U256(int(value or '0', 16))) for slot, value in delta.items()]
    reference = eels.Trie(secured=True, default=U256(0), _data=eels_initial)

    def new_state():
        result = native
        for key, value in delta.items():
            result = result.write(key, value)
        return result, result.root

    def entire_native_row():
        result = update_flat(initial, delta)
        page = [[ADDRESS, {**native_record, 'storage': result}]]
        return result, state_pages.page_digest(page)

    def reference_trie():
        result = eels.copy_trie(reference)
        for key, value in eels_delta:
            eels.trie_set(result, key, value)
        return result, eels.root(result).hex()

    algorithms = {'persistent_native_slots': new_state, 'flat_native_row': entire_native_row,
                  'eels_secured_trie_reference': reference_trie}
    warm, rejected = {}, {}
    for name, operation in algorithms.items():
        try:
            warm[name] = operation()
        except CodecError as error:
            if name != 'flat_native_row':
                raise
            rejected[name] = str(error)
    tree, _ = warm['persistent_native_slots']
    assert len(tree) == len(expected)
    assert all(tree.get(slot) == value for slot, value in expected.items())
    assert all(tree.get(slot) == value for slot, value in delta.items())
    if 'flat_native_row' in warm:
        assert warm['flat_native_row'][0] == expected
    assert {slot.hex(): f'{int(value):064x}' for slot, value in warm['eels_secured_trie_reference'][0]._data.items()} == expected
    assert tree.root == sparse.SlotTree.from_slots(dict(reversed(list(expected.items())))).root
    for slot in delta:
        assert sparse.verify_proof(tree.root, slot, tree.proof(slot), count=len(tree)) == expected.get(slot)

    timings = {name: [] for name in warm}
    order = tuple(warm)
    for trial in range(REPETITIONS):
        offset = trial % len(order)
        for name in order[offset:] + order[:offset]:
            start = perf_counter_ns()
            result, commitment = algorithms[name]()
            timings[name].append(perf_counter_ns() - start)
            assert commitment == warm[name][1]
            del result
    proofs = [tree.proof(slot) for slot in delta]
    vector_bytes = json.dumps({'before': initial, 'delta': delta}, sort_keys=True, separators=(',', ':')).encode('ascii')
    return {'shape': shape, 'predecessor_slots': len(initial), 'result_slots': len(expected), 'mutated_keys': len(delta),
            'vector_sha256': sha256(vector_bytes).hexdigest(), 'representation_refusals': rejected,
            'v4_validation': v4, 'native_longest_proof_objects': max(map(len, proofs)),
            'native_largest_proof_bytes': max(len(canonical(proof)) for proof in proofs),
            'commitments': {name: value[1] for name, value in warm.items()},
            'measurements': {name: {'samples_ns': values, 'median_ns': int(median(values))}
                             for name, values in timings.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-checkout', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.candidate_checkout.resolve()))

    from cryptogenesis import evm_storage_tree, state_pages
    from ethereum.prague import trie as eels

    def source(module):
        return sha256(Path(module.__file__).read_bytes()).hexdigest()

    print(json.dumps({'schema': 'sovereign.evm-slot-update-benchmark.v1', 'python': platform.python_version(),
                      'platform': platform.system() + '-' + platform.machine(), 'operation': 'warm copy/update and commit',
                      'eels_version': version('ethereum-execution'), 'eels_source_sha256': source(eels),
                      'flat_native_source_sha256': source(state_pages), 'slot_tree_source_sha256': source(evm_storage_tree),
                      'rows': [suite(size, shape) for size in SIZES for shape in ('insert_six', 'mixed')]},
                     indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
