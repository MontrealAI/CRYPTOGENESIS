from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sqlite3

from cryptogenesis import state_pages
from cryptogenesis.codec import digest
from cryptogenesis.partitioned_import import import_slice
from cryptogenesis.partitioned_state import PartitionedState, verify
from qualification.checkpoint_sync import SCHEMA


class PartitionedStateTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.accounts = {f"owner-{i:02}": {"balance": 10, "nonce": 0} for i in range(34)}
        self.genesis = {"launch_profile": "pq-only-valueless-v1", "accounts": deepcopy(self.accounts)}
        state = {"accounts": self.accounts, "compute": {"contracts": {"1": {"balance": 2}},
                 "jobs": {"escrow": {"escrow": 3}}, "grants": {}, "receipts": {}}}
        self.accounts["owner-00"]["balance"] -= 5
        manifest = state_pages.index(state)
        self.pages = dict(zip(manifest["pages"], state_pages.contents(state), strict=True))
        self.pins = {"height": 1, "chain_id": digest("genesis", self.genesis),
                     "block_id": digest("test-block", 1), "state_root": state_pages.root(manifest)}
        self.package = {"schema": SCHEMA, "head": self.pins, "index": manifest}

    def load(self, store, n=128):
        return import_slice(store, self.package, self.genesis, self.pins, self.pages.__getitem__, max_records=n)

    def test_account_page_cache_preserves_order_and_restored_rows_are_detached(self):
        index, cache = state_pages.index_with_account_cache({"accounts": self.accounts}, [])
        restored = state_pages.restore(index, self.pages.__getitem__)
        self.assertEqual(restored["accounts"], self.accounts)

        records = dict(self.accounts)
        records["new-first"] = {"balance": 0, "nonce": 0}
        records["owner-32"] = {**records["owner-32"], "nonce": 1}
        next_state = {"accounts": records}
        updated, _ = state_pages.index_with_account_cache(next_state, cache)
        self.assertEqual(updated, state_pages.index(next_state))
        self.assertNotEqual(updated["pages"], index["pages"])

        # A fetched page can be returned again or modified by its caller.
        self.pages[index["pages"][0]][0][1]["balance"] = 999
        self.assertEqual(restored["accounts"]["owner-00"]["balance"], 5)

    def test_interrupted_import_portable_proofs_and_resharding(self):
        roots = []
        for bits in (0, 4):
            folder = self.folder / str(bits)
            self.assertFalse(self.load(PartitionedState(folder, bits=bits), 5)["cursor"]["complete"])
            store = PartitionedState(folder)
            out = self.load(store)
            self.assertTrue(out["cursor"]["complete"])
            self.assertEqual(out["cursor"]["buckets"], {"accounts": 335, "contracts": 2, "jobs": 3, "evm": 0})
            self.assertEqual(out, self.load(store))
            roots.append(store.root())
            for section, identity, value in (("accounts", "owner-20", self.accounts["owner-20"]),
                                             ("contracts", "1", {"balance": 2}), ("accounts", "missing", None)):
                proof = store.proof(section, identity, roots[-1])
                self.assertEqual(verify(proof, roots[-1], section, identity), value)
                altered = dict(proof, value={"balance": 123})
                with self.assertRaisesRegex(ValueError, "retained root"):
                    verify(altered, roots[-1], section, identity)
                with self.assertRaises(ValueError):
                    verify(proof, roots[-1], "jobs", identity)
            cursor, discovered = {}, []
            while cursor is not None:
                page = store.discover("accounts", roots[-1], limit=2, **cursor)
                discovered.extend(page["identities"])
                cursor = page["next"]
            self.assertEqual(sorted(discovered), sorted(self.accounts))
            with self.assertRaisesRegex(ValueError, "sealed projection"):
                store.append([("accounts", "impostor", {"balance": 1})], roots[-1])
        self.assertEqual(roots[0], roots[1])

    def test_wrong_anchors_truncated_and_missing_shards(self):
        store = PartitionedState(self.folder / "check", bits=0)
        initial = store.root()
        with self.assertRaisesRegex(ValueError, "authenticated manifest"):
            import_slice(store, self.package, self.genesis, self.pins, lambda h: [])
        wrong = dict(self.pins, block_id=digest("other", 1))
        with self.assertRaisesRegex(ValueError, "exact pinned"):
            import_slice(store, self.package, self.genesis, wrong, self.pages.__getitem__)
        self.assertEqual(store.root(), initial)
        self.load(store)
        (store.directory / "records-00.sqlite3").unlink()
        with self.assertRaisesRegex(ValueError, "physical shard"):
            store.proof("accounts", "owner-01", store.root())

    def test_concurrent_stale_writer_batch_atomicity(self):
        store = PartitionedState(self.folder / "writes", bits=2)
        empty = store.root()
        store.append([("accounts", "one", {"balance": 1})], empty)
        after = store.root()
        with self.assertRaisesRegex(ValueError, "stale partitioned root"):
            store.append([("accounts", "two", {"balance": 2})], empty)
        with self.assertRaisesRegex(ValueError, "already exists"):
            store.append([("accounts", "two", {"balance": 2}), ("accounts", "one", {"balance": 1})], after)
        self.assertEqual(store.root(), after)
        self.assertIsNone(store.proof("accounts", "two", after)["value"])

    def test_independent_writers_serialized_at_the_same_expected_root(self):
        folder = self.folder / "concurrent"
        reader = PartitionedState(folder, bits=2)
        expected = reader.root()
        barrier = Barrier(2)

        def write(name):
            store = PartitionedState(folder)
            barrier.wait(timeout=5)
            try:
                return store.append([("accounts", name, {"balance": 0})], expected)
            except ValueError as err:
                if "stale partitioned root" not in str(err):
                    raise
                return None

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(write, ["alice", "bob"]))
        self.assertEqual([root for root in results if root], [reader.root()])
        stored = [reader.proof("accounts", name, reader.root())["value"] for name in ("alice", "bob")]
        self.assertCountEqual(stored, [{"balance": 0}, None])

    def test_unrelated_directory_and_shard_databases_remain_untouched(self):
        path = self.folder / "existing"
        path.mkdir()
        index = path / "directory.sqlite3"
        with sqlite3.connect(index) as db:
            db.execute("CREATE TABLE unrelated (payload TEXT)")
        original = index.read_bytes()
        with self.assertRaisesRegex(ValueError, "unexpected partition database"):
            PartitionedState(path, bits=0)
        self.assertEqual(index.read_bytes(), original)
        store = PartitionedState(self.folder / "native", bits=0)
        shard = store.directory / "records-00.sqlite3"
        with sqlite3.connect(shard) as db:
            db.execute("CREATE TABLE unrelated (payload TEXT)")
        original = shard.read_bytes()
        with self.assertRaisesRegex(ValueError, "unexpected partition database"):
            store.append([("accounts", "untouched", {"balance": 0})], store.root())
        self.assertEqual(shard.read_bytes(), original)
