from contextlib import closing
from io import BytesIO
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.evm_storage_tree import SlotTree
from qualification.slot_delta import changed_slots, scan_changes
from qualification.slot_snapshot import write
from qualification.slot_store import SlotStore


def word(number):
    return f"{number:064x}"


class SlotDeltaTests(unittest.TestCase):
    def assert_identical(self, before, after):
        budget = len(before) + len(after)
        reference = scan_changes(before, after, maximum_updates=budget)
        candidate = changed_slots(before, after, maximum_updates=len(reference))
        self.assertEqual(candidate, reference)
        rebuilt = before
        for key, value in sorted(candidate.items()):
            rebuilt = rebuilt.write(key, value)
        self.assertEqual(rebuilt.root, after.root)
        if candidate:
            with self.assertRaisesRegex(ValueError, "budget"):
                changed_slots(before, after, maximum_updates=len(reference) - 1)

    def test_equal_commitment_without_shared_node_identity(self):
        slots = {word(k): word(k + 1) for k in range(32)}
        before = SlotTree.from_slots(slots)
        after = SlotTree.from_slots(dict(reversed(tuple(slots.items()))))
        self.assertIsNot(before._root, after._root)
        self.assertEqual(changed_slots(before, after, maximum_updates=0), {})

    def test_prefix_split_collapse_and_disjoint_subtrees(self):
        left = SlotTree.from_slots({word(0): word(1), word(1): word(1)})
        right = SlotTree.from_slots({word(2**255): word(1), word(2**255 + 1): word(3)})
        combined = left.write(word(2**255 + 1), word(3)).write(word(2**255), word(2))
        for before, after in ((left, right), (left, combined), (combined, left),
                              (right, combined), (combined, right), (SlotTree(), left), (left, SlotTree())):
            with self.subTest(before=before.root, after=after.root):
                self.assert_identical(before, after)

    def test_maximum_depth_branches(self):
        before = SlotTree.from_slots({word(0): word(1), **{word(2**bit): word(bit + 1) for bit in range(256)}})
        after = before.write(word(0), word(3)).write(word(1), None).write(word(3), word(123))
        self.assert_identical(before, after)
        self.assert_identical(after, before)

    def test_reconstructed_mixed_transitions(self):
        rng = Random(483)
        keys = [word(rng.getrandbits(256)) for _ in range(70)]
        for _ in range(160):
            before_keys = rng.sample(keys, rng.randrange(len(keys)))
            after_keys = rng.sample(keys, rng.randrange(len(keys)))
            before = SlotTree.from_slots({key: word(rng.randrange(1, 6)) for key in before_keys})
            after = SlotTree.from_slots({key: word(rng.randrange(1, 6)) for key in after_keys})
            self.assert_identical(before, after)

    def test_refused_budget_keeps_durable_parent_and_valid_delta_survives_reopen(self):
        first, second, third = word(1), word(2), word(3)
        before = SlotTree.from_slots({first: word(1), second: word(2)})
        after = before.write(first, word(3)).write(second, None).write(third, word(4))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "slots.db"
            stream = BytesIO()
            write(before, stream)
            stream.seek(0)
            with closing(SlotStore.create(path, stream, root=before.root, words=len(before), maximum_words=9)) as store:
                with self.assertRaisesRegex(ValueError, "budget"):
                    changed_slots(store.tree, after, maximum_updates=2)
                self.assertEqual(store.tree.root, before.root)
                staged = changed_slots(store.tree, after, maximum_updates=3)
                with self.assertRaisesRegex(ValueError, "root"):
                    store.advance(staged, parent=before.root, root=before.root, maximum_updates=3)
                self.assertEqual(store.tree.root, before.root)
                store.advance(staged, parent=before.root, root=after.root, maximum_updates=3)
            with closing(SlotStore(path, root=after.root, words=len(after), maximum_words=9)) as recovered:
                self.assertEqual(recovered.tree.root, after.root)
                self.assertIsNone(recovered.tree.get(second))
