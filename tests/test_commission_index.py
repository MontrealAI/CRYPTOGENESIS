from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import commission_archive as archive, commission_index as durable
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import block_id


def hashed(name):
    return sha256(name.encode()).hexdigest()


def opening(number):
    job = f"work-{number}"
    return {"body": {"kind": "commission_contribution", "payload": {"job": job, "work_id": hashed(job),
            "amount": 2}}, "approvals": {"governor": {}}}


def reward(number):
    return {"body": {"kind": "reward_contribution", "payload": {"job": f"work-{number}",
            "artifact": hashed(f"output-{number}"), "evidence": hashed(f"measurement-{number}")}},
            "proof": {"reviewers": {"reviewer": {}}}}


class DurableCommissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "index.sqlite"
        self.chain = digest("test-history", 0)
        self.memory = archive.Index()
        self.blocks = {}
        self.parent = self.chain

    def next(self, packets):
        height = len(self.blocks) + 1
        state = digest("test-state", height)
        body = {"chain_id": self.chain, "parent_hash": self.parent, "height": height, "state_root": state,
                "transactions": packets}
        self.parent = block_id(body)
        self.blocks[height] = {"body": body}
        for packet in packets:
            self.memory.record(packet, height)
        return {"chain_id": self.chain, "height": height, "block_id": self.parent, "state_root": state,
                "archive_root": self.memory.root}

    def test_readers_index_certified_prefix_reopen_proofs_and_reject_corrupt_cache(self):
        head = self.next([opening(1), opening(2)])
        with durable.open_index(self.db) as index:
            index.extend(head, self.blocks.__getitem__)
            packet = opening(3)["body"]["payload"]
            self.assertEqual(index.commission_payload(packet), self.memory.commission_payload(packet))
            self.assertEqual(index.root, head["archive_root"])
            with index.staged():
                index._write(archive.opening_records(packet))
                self.assertNotEqual(index.root, head["archive_root"])
            self.assertEqual(index.root, head["archive_root"])
            index.extend(head, lambda _: self.fail("idempotent read accessed history"))
        final = self.next([reward(2), reward(1)])
        with durable.open_index(self.db) as index:
            bad = {**final, "archive_root": "f" * 64}
            with self.assertRaises(ValueError):
                index.extend(bad, self.blocks.__getitem__)
            self.assertEqual(index.root, head["archive_root"])
            with self.assertRaises(ValueError):
                index.extend({**final, "height": head["height"] + durable.MAX_BLOCKS + 1}, self.blocks.__getitem__)
            index.extend(final, self.blocks.__getitem__)
            for kind, identity, present in (("job", "work-1", True), ("receipt", "work-2", True),
                    ("content", hashed("output-1"), True), ("receipt", "unknown", False)):
                with self.subTest(kind=kind, identity=identity):
                    packet = index.prove(kind, identity, self.memory.root)
                    self.assertEqual(packet["exists"], present)
                    self.assertEqual(packet["path"], self.memory.path(archive.key(kind, identity)))
                    self.assertEqual(durable.verify(packet, kind, identity, self.memory.root), packet["value"])
                    with self.assertRaises(ValueError):
                        durable.verify(packet, kind, identity, head["archive_root"])
                    with self.assertRaises(ValueError):
                        durable.verify(packet, kind, identity + "x", self.memory.root)
            index.db.execute("UPDATE sparse_nodes SET value=? WHERE key=? AND height=0",
                             (canonical("different-job"), archive.key("content", hashed("output-1"))))
            with self.assertRaises(ValueError):
                index.prove("content", hashed("output-1"), self.memory.root)

    def test_checkpoint_anchors_lineage_scope_and_duplicates_roll_back_all_records(self):
        target = self.next([opening(1)])
        with durable.open_index(self.db) as index:
            index.extend(target, self.blocks.__getitem__)
            final = self.next([opening(2)])
            for bad in ({**final, "block_id": self.chain}, {**final, "chain_id": digest("other", 0)},
                        {**final, "state_root": self.chain}):
                with self.assertRaises(ValueError):
                    index.extend(bad, self.blocks.__getitem__)
                self.assertEqual(index.root, target["archive_root"])
            wrong = deepcopy(self.blocks[2])
            wrong["body"]["parent_hash"] = self.chain
            with self.assertRaises(ValueError):
                index.extend(final, lambda _: wrong)
            duplicate = deepcopy(self.blocks[2])
            duplicate["body"]["transactions"].append(opening(1))
            with self.assertRaises(ValueError):
                index.extend(final, lambda _: duplicate)
            self.assertEqual(index.root, target["archive_root"])
            index.extend(final, self.blocks.__getitem__)
