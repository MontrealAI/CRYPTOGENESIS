from copy import deepcopy
from random import Random
from unittest import TestCase

from cryptogenesis.codec import canonical
from cryptogenesis.evm_storage_tree import (
    BITS, BRANCH_KIND, EMPTY_ROOT, LEAF_KIND, SlotTree, node_digest, restore, verify_proof,
)


def word(number):
    return f"{number:064x}"


class EVMStorageTreeTests(TestCase):
    def test_accumulated_state_has_canonical_roots_and_independent_recovery(self):
        rng = Random(4920)
        pairs = [(word(rng.getrandbits(256)), word(number)) for number in range(1, 1025)]
        tree = SlotTree.from_slots(dict(pairs))
        shuffled = pairs[:]
        rng.shuffle(shuffled)
        self.assertEqual(len(tree), len(pairs))
        self.assertEqual(tree.root, SlotTree.from_slots(dict(shuffled)).root)
        self.assertIs(deepcopy(tree), tree)

        nodes = dict(tree.objects())
        self.assertEqual(len(nodes), 2 * len(tree) - 1)
        recovered = restore(tree.root, len(tree), nodes.__getitem__)
        self.assertEqual(recovered, tree)
        self.assertEqual(hash(recovered), hash(tree))
        for slot, value in pairs[::37]:
            proof = tree.proof(slot)
            self.assertEqual(recovered.get(slot), value)
            self.assertEqual(verify_proof(tree.root, slot, proof, count=len(tree)), value)
        missing = word(0)
        proof = recovered.proof(missing)
        self.assertEqual(recovered.get(missing, 'absent'), 'absent')
        self.assertIsNone(verify_proof(tree.root, missing, proof, count=len(tree)))

    def test_writes_share_unchanged_paths_and_delete_without_rebuilding_the_tree(self):
        records = {word(key): word(key + 1) for key in (0, 1, 3, 1 << 255, (1 << 255) + 1)}
        initial = SlotTree.from_slots(records)
        self.assertIs(initial.write(word(0), word(1)), initial)
        self.assertIs(initial.write(word(2), None), initial)
        changed = initial.write(word(0), word(1024))
        self.assertIs(changed._root.right, initial._root.right)
        self.assertEqual(initial.get(word(0)), word(1))
        self.assertEqual(changed.get(word(0)), word(1024))
        self.assertEqual(changed.write(word(0), word(1)).root, initial.root)
        for key in records:
            changed = changed.write(key, None)
        self.assertEqual(changed.root, EMPTY_ROOT)
        self.assertEqual(len(changed), 0)
        self.assertIsNone(verify_proof(EMPTY_ROOT, word(0), [], count=0))
        self.assertEqual(restore(EMPTY_ROOT, 0, self.fail).root, EMPTY_ROOT)

    def test_256_bit_keyspace_bounds_the_longest_proof_and_update(self):
        slots = {word(0): word(1)} | {word(1 << bit): word(1) for bit in range(BITS)}
        tree = SlotTree.from_slots(slots)
        path = tree.proof(word(0))
        self.assertEqual(len(path), BITS + 1)
        self.assertEqual([node['bit'] for node in path[:-1]], list(range(BITS)))
        self.assertEqual(verify_proof(tree.root, word(0), path), word(1))
        self.assertLess(len(canonical(path)), 128 * 1024)
        self.assertEqual(tree.write(word(0), None).write(word(0), word(1)).root, tree.root)

    def test_snapshot_and_proof_require_exact_canonical_shape(self):
        tree = SlotTree.from_slots({word(0): word(1), word(1 << 255): word(2)})
        proof = tree.proof(word(0))
        nodes = dict(tree.objects())
        with self.assertRaises(ValueError):
            verify_proof(tree.root, word(0), proof[:1])
        with self.assertRaises(ValueError):
            verify_proof(tree.root, word(0), proof + proof[-1:])
        with self.assertRaises(ValueError):
            verify_proof(tree.root, word(0), proof, count=3)
        with self.assertRaises(ValueError):
            restore(tree.root, 1, nodes.__getitem__)
        with self.assertRaises(ValueError):
            restore(tree.root, 3, nodes.__getitem__)
        with self.assertRaises(KeyError):
            restore(tree.root, 2, {tree.root: nodes[tree.root]}.__getitem__)
        nodes[proof[0]['right']]['value'] = word(3)
        with self.assertRaises(ValueError):
            restore(tree.root, 2, nodes.__getitem__)
        # Both children authenticate, but an independently reconstructed tree
        # still refuses a root whose branch does not separate the two keys.
        first = {'kind': LEAF_KIND, 'slot': word(0), 'value': word(1)}
        second = {'kind': LEAF_KIND, 'slot': word(1), 'value': word(2)}
        left, right = map(node_digest, (first, second))
        branch = {'kind': BRANCH_KIND, 'bit': 0, 'count': 2, 'left': left, 'right': right}
        wrong = node_digest(branch)
        with self.assertRaises(ValueError):
            restore(wrong, 2, {wrong: branch, left: first, right: second}.__getitem__)

    def test_signed_words_require_exact_width_and_explicit_deletion(self):
        tree = SlotTree()
        for slot in ('0', '0x' + word(0), 'A' * 64, False):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                tree.write(slot, word(3))
        for value in (word(0), 'abcdef', 'A' * 64, 42):
            with self.subTest(value=value), self.assertRaises(ValueError):
                tree.write(word(1), value)
