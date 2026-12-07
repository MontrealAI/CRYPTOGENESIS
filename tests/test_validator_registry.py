import hashlib
import itertools
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from qualification import validator_registry as vr
from qualification.validator_committee_risk import committee_risk, horizon_risk


def identity(number):
    return hashlib.sha256(number.to_bytes(8, "big")).digest()


class RegistryTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "registry.db"
        self.registry = vr.Registry(self.path, identity(0))
        self.addCleanup(self.registry.close)
        self.empty = self.registry.snapshot()
        self.changes = [(42, identity(1)), (0, identity(2)), (vr.CAPACITY - 1, identity(3))]

    def test_membership_absence_and_rank_with_sparse_high_slots(self):
        root = self.registry.apply(self.empty, self.changes)
        self.assertEqual(root.root.count, 3)
        for rank, (slot, credential) in enumerate(sorted(self.changes)):
            proof = self.registry.prove_rank(root, rank)
            self.assertEqual(proof, self.registry.prove(root, slot))
            self.assertEqual((proof.slot, proof.identity), (slot, credential))
            self.assertEqual(vr.verify_proof(root, vr.Proof.decode(proof.encode())), rank)
        proof = self.registry.prove(root, vr.CAPACITY - 2)
        self.assertIsNone(proof.identity)
        self.assertEqual(vr.verify_proof(root, vr.Proof.decode(proof.encode())), 2)
        for slot in (-1, vr.CAPACITY, True):
            with self.assertRaises(ValueError):
                self.registry.prove(root, slot)

    def test_atomic_duplicate_and_stale_write_refusal(self):
        root = self.registry.apply(self.empty, self.changes)
        for changes in (
            [(1, identity(20)), (2, identity(2))],
            [(1, identity(20)), (42, identity(21))],
            [(1, identity(20)), (43, None)],
            [(1, identity(20)), (42, b"short")],
            [(1, identity(20)), (vr.CAPACITY, identity(21))],
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.registry.apply(root, changes)
            self.assertEqual(self.registry.snapshot(), root)
        with self.assertRaises(ValueError):
            self.registry.apply(self.empty, [(3, identity(30))])
        self.assertIsNone(self.registry.prove(root, 1).identity)

    def test_revoke_keyless_historical_replay_and_restart(self):
        old = self.registry.apply(self.empty, self.changes)
        high = vr.CAPACITY - 1
        prior = self.registry.prove(old, high)
        changes = [(high, None), (1, identity(10))]
        new = self.registry.apply(old, changes)
        self.assertEqual(new.root.count, 3)
        self.assertEqual(vr.verify_proof(old, prior), 2)
        with self.assertRaises(ValueError):
            vr.verify_proof(new, prior)
        with closing(vr.Registry(self.path, self.empty.registry)) as restarted:
            self.assertEqual(restarted.snapshot(), new)
            self.assertIsNone(restarted.prove(new, high).identity)
            with self.assertRaises(ValueError):
                restarted.prove(old, high)
        with closing(vr.Registry(self.path.with_name("replayed.db"), self.empty.registry)) as restored:
            self.assertEqual(restored.apply(self.empty, self.changes), old)
            self.assertEqual(restored.apply(old, changes), new)
        with self.assertRaises(ValueError):
            vr.Registry(self.path, identity(99))

    def test_revision_guards_a_repeated_tree_root(self):
        first = self.registry.apply(self.empty, [(0, identity(1))])
        removed = self.registry.apply(first, [(0, None)])
        self.assertEqual(removed.root, self.empty.root)
        self.assertNotEqual(removed.digest, self.empty.digest)
        with self.assertRaises(ValueError):
            self.registry.apply(self.empty, [(1, identity(2))])

    def test_mutated_proofs_and_corrupted_rows_fail_closed(self):
        root = self.registry.apply(self.empty, self.changes)
        proof = self.registry.prove(root, 42)
        first = proof.siblings[0]
        mutations = (
            replace(proof, identity=identity(99)),
            replace(proof, slot=41),
            replace(proof, siblings=proof.siblings[1:]),
            replace(proof, siblings=(first,) + proof.siblings),
            replace(proof, siblings=tuple(reversed(proof.siblings))),
            replace(proof, siblings=(replace(first, node=replace(first.node, count=2)),) + proof.siblings[1:]),
            replace(proof, siblings=(vr.Sibling(0, vr._EMPTY[0]),) + proof.siblings),
        )
        for mutated in mutations:
            with self.subTest(mutated=mutated), self.assertRaises(ValueError):
                vr.verify_proof(root, mutated)
        wire = proof.encode()
        for encoded in (wire[:-1], wire + b"x", wire[:12] + b"\x01" + wire[13:],
                        wire + b"x" * 2000, bytes(13)):
            with self.assertRaises(ValueError):
                vr.Proof.decode(encoded)
        with self.registry.db:
            self.registry.db.execute("UPDATE registry_identities SET identity=? WHERE slot=42", (identity(99),))
        with self.assertRaises(ValueError):
            self.registry.prove(root, 42)

    def test_partition_reconstruction_authenticates_independent_fragments(self):
        root = self.registry.apply(self.empty, self.changes)
        high_index = (vr.CAPACITY - 1) >> 28
        low = self.registry.prove_partition(root, 28, 0)
        middle = self.registry.prove_partition(root, 28, high_index // 2)
        high = self.registry.prove_partition(root, 28, high_index)
        for partition, records, before in ((low, sorted(self.changes[:2]), 0),
                                           (middle, [], 2), (high, self.changes[2:], 2)):
            rebuilt = vr.reconstruct_partition(partition.height, partition.index, records)
            self.assertEqual(rebuilt, partition.root)
            self.assertEqual(vr.verify_partition(root, replace(partition, root=rebuilt)), before)
        self.assertEqual(vr.reconstruct_partition(vr.DEPTH, 0, sorted(self.changes)), root.root)
        with self.assertRaises(ValueError):
            vr.verify_partition(root, replace(low, root=high.root))
        for records in (self.changes[:2], [(1, identity(4)), (2, identity(4))],
                        [(1, identity(4)), (1, identity(5))], self.changes[2:]):
            with self.assertRaises(ValueError):
                vr.reconstruct_partition(28, 0, records)

    def test_committee_verifies_sample_order_context_and_exact_identity(self):
        root = self.registry.apply(self.empty, self.changes)
        duty, seed = identity(500), identity(501)
        ranks = vr.committee_ranks(root, 3, 5, duty, seed)
        self.assertEqual(sorted(ranks), [0, 1, 2])
        proofs = tuple(self.registry.prove_rank(root, rank) for rank in ranks)
        self.assertEqual(vr.verify_committee(root, 3, 5, duty, seed, proofs),
                         tuple(p.identity for p in proofs))
        for invalid in (proofs[:-1], (proofs[0],) * 3, tuple(reversed(proofs))):
            with self.assertRaises(ValueError):
                vr.verify_committee(root, 3, 5, duty, seed, invalid)
        changed = self.registry.apply(root, [(1, identity(4))])
        with self.assertRaises(ValueError):
            vr.verify_committee(changed, 3, 5, duty, seed, proofs)


class SamplingTest(unittest.TestCase):
    def test_stable_vectors_and_duty_isolation(self):
        context = (identity(1), 23, identity(2), identity(3))
        self.assertEqual(vr.sample_ranks(vr.CAPACITY, 8, *context),
                         (169344557879, 438960931287, 126395676070, 869795691381,
                          452337886478, 116296284983, 690653207958, 570616051262))
        ranks = vr.sample_ranks(vr.CAPACITY, 128, *context)
        self.assertEqual(len(set(ranks)), 128)
        self.assertTrue(all(0 <= rank < vr.CAPACITY for rank in ranks))
        self.assertEqual(ranks, vr.sample_ranks(vr.CAPACITY, 128, *context))
        for changed in ((identity(4), *context[1:]),
                        (context[0], 24, *context[2:]),
                        (*context[:2], identity(4), context[3]),
                        (*context[:3], identity(4))):
            self.assertNotEqual(ranks, vr.sample_ranks(vr.CAPACITY, 128, *changed))

    def test_toy_permutations_exhaustive_and_bounded_rejection(self):
        # Enumerate every possible sequence of accepted draws at remaining sizes 4,3,2,1.
        original = vr._hash
        permutations = set()
        for draws in itertools.product(range(4), range(3), range(2), range(1)):
            stream = iter(draws)

            def controlled(label, *fields):
                return next(stream).to_bytes(8, "big") + bytes(24) if label == b"draw" else original(label, *fields)

            with patch.object(vr, "_hash", side_effect=controlled):
                permutations.add(vr.sample_ranks(4, 4, identity(1), 0, identity(2), identity(3)))
        self.assertEqual(permutations, set(itertools.permutations(range(4))))

        rejected = ((1 << 64) - 1).to_bytes(8, "big") + bytes(24)
        with patch.object(vr, "_hash", return_value=rejected) as mock:
            with self.assertRaisesRegex(ValueError, "draw exhausted"):
                vr.sample_ranks(3, 1, identity(1), 0, identity(2), identity(3))
            self.assertEqual(mock.call_count, 129)

    def test_exact_risk_matches_exhaustive_small_committee_counts(self):
        for n in range(1, 9):
            for a in range(n + 1):
                for size in range(1, n + 1):
                    sets = list(itertools.combinations(range(n), size))
                    unsafe = sum(sum(member < a for member in group) > (size - 1) // 3 for group in sets)
                    self.assertEqual(committee_risk(n, a, size), Fraction(unsafe, len(sets)))
        self.assertEqual(horizon_risk(4, 1, 1, 2), Fraction(1, 2))
        self.assertEqual(horizon_risk(4, 1, 1, 5), Fraction(1))
        self.assertEqual(committee_risk(vr.CAPACITY, 0, 1024), 0)

    def test_invalid_populations_and_resources(self):
        context = (identity(1), 0, identity(2), identity(3))
        for population, size in ((0, 1), (True, 1), (vr.CAPACITY + 1, 1), (1, 2), (10_000, 1025)):
            with self.assertRaises(ValueError):
                vr.sample_ranks(population, size, *context)
        with self.assertRaises(ValueError):
            committee_risk(4, 5, 3)


if __name__ == "__main__":
    unittest.main()
