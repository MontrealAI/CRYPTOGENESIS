"""Check append-only retention beyond the original TEST journal size."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from types import SimpleNamespace
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest
from qualification import operational_control as protocol, operational_store as store, operational_tasks as tasks
from qualification.unified_network import StandardCrypto
from tests.test_operational_tasks import config_for


class SustainedRetention(unittest.TestCase):
    def test_migrate_segment_and_restore_through_successive_renewals(self):
        crypto = StandardCrypto()
        native = SimpleNamespace(chain_id=digest("chain", 1), height=1, tip=digest("tip", 1),
                                 state_commitment=lambda: digest("state", 1))
        task, keys = config_for(crypto, native, "backup-worker")
        config = {"schema": protocol.CONFIG, "task": task.config, "domain": "native-test", "lease_seconds": 25}
        control = protocol.Control(config, digest(protocol.CONFIG, config))
        now = int(time()) - 60
        published = {"mirror": {"kind": "journal", "domain": control.domain,
                                "locator": "http://127.0.0.1:18080/control.jsonl"}}

        def approval(statement):
            wire = protocol.transcript(statement, "current")
            return {"statement": statement, "incoming": {}, "worker": {},
                    "current": {role: wallet.sign_message(crypto, keys[role], wire)
                                for role in sorted(task.coordinators)[:3]}}

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            legacy, path = root / "legacy.jsonl", root / "control.sqlite"
            view = control.initial
            with legacy.open("wb") as stream:
                for _ in range(protocol.MAX_ENTRIES):
                    request = control.proposal(view, "publish", {"catalog": published, "valid_until": now + 10}, now)
                    entry = approval(request)
                    stream.write(canonical(entry) + b"\n")
                    view = control.advance(view, entry, now)
            prior = view.head
            self.assertEqual(store.initialize(path, control, prior, legacy=legacy), view)
            with closing(tasks.database(path, write=True)) as db:
                beyond = control.proposal(view, "publish", {"catalog": published, "valid_until": now + 10}, now)
                with self.assertRaisesRegex(ledger.LedgerError, "control revision"):
                    control.preview(view, beyond, now)
                checkpoint = control.proposal(view, "checkpoint", {"projection": control.projection(view)}, now)
                view, appended = store.commit(db, control, prior, approval(checkpoint), now)
                self.assertTrue(appended)
                self.assertEqual(view.checkpoint_revision, protocol.MAX_ENTRIES + 1)

                for _ in range(2):
                    expiry, now = view.catalog_until, view.catalog_until - 2
                    request = control.supervise(view, now, renew_before=2, lifetime=10)
                    self.assertEqual(request["action"], "renew")
                    self.assertEqual(view.discoveries(expiry), {})
                    entry = approval(request)
                    past = view.head
                    view, appended = store.commit(db, control, past, entry, now)
                    self.assertTrue(appended)
                    self.assertEqual(view.discoveries(expiry), published)
                    self.assertEqual(store.commit(db, control, past, entry, now), (view, False))

            archive, fresh = root / "archive", root / "restored.sqlite"
            with closing(tasks.database(path)) as db:
                manifest = store.export(db, control, prior, archive)
            self.assertEqual((manifest["segments"], manifest["revision"]), (2, protocol.MAX_ENTRIES + 3))
            self.assertEqual(store.restore(fresh, control, view.head, archive), view)
            with closing(tasks.database(fresh)) as db:
                self.assertEqual(store.read(db, control, prior), view)
            bad_floor = root / "bad-floor.sqlite"
            with self.assertRaisesRegex(ledger.LedgerError, "independently retained floor"):
                store.restore(bad_floor, control, digest("absent-control-floor", 1), archive)
            self.assertFalse(bad_floor.exists())
            tail = archive / "00000000000000000001.jsonl"
            tail.write_bytes(tail.read_bytes().replace(b'"action":"checkpoint"', b'"action":"not-valid"', 1))
            rejected = root / "rejected.sqlite"
            with self.assertRaisesRegex(ledger.LedgerError, "control revision"):
                store.restore(rejected, control, view.head, archive)
            self.assertFalse(rejected.exists())
