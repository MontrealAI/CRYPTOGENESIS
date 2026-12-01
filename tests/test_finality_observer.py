"""Test durable observer behavior independently of the live signature qualification."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.wallet import read_json, write_json
from qualification.finality_observer import export, open_journal


@dataclass(frozen=True)
class Tip:
    height: int = 0
    tip: str = "genesis"
    chain_id: str = "chain"
    genesis = {}
    crypto = None


def accept(parent, record):
    if record.get("parent") != parent.tip or type(record.get("tip")) is not str:
        raise ValueError("invalid test commitment")
    return Tip(parent.height + 1, record["tip"])


class ObserverJournalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "journal"
        self.pool = self.enterContext(ThreadPoolExecutor(max_workers=3))
        self.enterContext(patch("qualification.native_monitor.verify_certified", accept))
        self.enterContext(patch("qualification.finality_observer.verify_certified", accept))

    def open(self, height=0, tip="genesis"):
        return open_journal(self.root, Tip(), height, tip)

    def poll(self, journal, values):
        return journal.poll(tuple(values), lambda name, path: values[name], self.pool)

    def test_replay_pins_and_rejected_observations(self):
        with self.open() as journal:
            self.assertEqual(self.poll(journal, {"a": {}, "b": None})["verified_height"], 0)
            event = self.poll(journal, {"a": {"parent": "genesis", "tip": "one"}, "b": {}, "c": None})
            self.assertEqual(event["rejected"], ["b"])
            self.assertEqual(event["no_certificate_observed"], ["c"])
        with self.open(1, "one") as recovered:
            self.assertEqual(recovered.ledger.tip, "one")
        for floor in [(1, "other"), (2, "two"), (0, "wrong")]:
            with self.assertRaisesRegex(ValueError, "independent checkpoint"), self.open(*floor):
                pass
        with self.assertRaisesRegex(ValueError, "different chain"), open_journal(
                self.root, Tip(chain_id="different"), 0, "genesis"):
            pass

    def test_atomic_quarantine_reopens_without_progress_or_polling(self):
        with self.open() as journal:
            event = self.poll(journal, {"a": {"parent": "genesis", "tip": "a"},
                                        "b": {"parent": "genesis", "tip": "b"}})
            self.assertTrue(event["quarantined"])
            self.assertEqual(event["verified_height"], 0)
        with self.open() as recovered:
            self.assertTrue(recovered.quarantined)
            self.assertEqual(recovered.db.execute("SELECT count(*) FROM proofs").fetchone(), (2,))
            with self.assertRaisesRegex(ValueError, "quarantined"):
                self.poll(recovered, {})

    def test_only_one_writer_and_reject_modified_persisted_index(self):
        with self.open() as journal:
            with self.assertRaises(BlockingIOError), self.open():
                pass
            self.poll(journal, {"a": {"parent": "genesis", "tip": "one"}})
        with sqlite3.connect(self.root / "certificates.sqlite3") as db:
            db.execute("UPDATE proofs SET tip='other'")
        with self.assertRaisesRegex(ValueError, "differs from its index"), self.open():
            pass

    def test_bootstrap_is_atomic_and_cannot_replace_a_retained_prefix(self):
        archive = self.root.parent / "public"
        write_json(archive / "seal-001.json", {"parent": "genesis", "tip": "one"})
        write_json(archive / "seal-002.json", {"parent": "one", "tip": "two"})
        with self.assertRaisesRegex(ValueError, "bootstrap history"), open_journal(
                self.root, Tip(), 2, "wrong", bootstrap=archive):
            pass
        with self.open() as recovered:
            self.assertEqual(recovered.ledger.height, 0)
        with open_journal(self.root, Tip(), 2, "two", bootstrap=archive) as recovered:
            self.assertEqual(recovered.ledger.height, 2)
        with self.assertRaisesRegex(ValueError, "independent checkpoint"), open_journal(
                self.root, Tip(), 1, "alternative", bootstrap=archive):
            pass

    def test_exported_quarantine_survives_restoration_and_restart(self):
        for parent_height in (0, 1):
            with self.subTest(parent_height=parent_height):
                directory = self.root.parent / f"source-{parent_height}"
                backup = self.root.parent / f"backup-{parent_height}"
                restored = self.root.parent / f"restore-{parent_height}"
                with open_journal(directory, Tip(), 0, "genesis") as journal:
                    if parent_height:
                        self.poll(journal, {"a": {"parent": "genesis", "tip": "one", "native_block": {}}})
                    parent_tip = journal.ledger.tip
                    self.poll(journal, {"a": {"parent": parent_tip, "tip": "left"},
                                        "b": {"parent": parent_tip, "tip": "right"}})
                    with patch("qualification.finality_observer.write_archive"):
                        export(journal, {}, backup)
                # The externally retained pin may precede the last uncontested parent.
                with open_journal(restored, Tip(), 0, "genesis", bootstrap=backup) as journal:
                    self.assertTrue(journal.quarantined)
                    self.assertEqual(journal.ledger.tip, parent_tip)
                with open_journal(restored, Tip(), parent_height, parent_tip) as journal:
                    self.assertTrue(journal.quarantined)
                    tips = journal.db.execute("SELECT tip FROM proofs WHERE height=? ORDER BY tip", (parent_height + 1,))
                    self.assertEqual(list(tips), [("left",), ("right",)])
                # Loss of a proof rolls back both the prefix and any previously imported fork.
                (backup / "conflict-2.json").unlink()
                incomplete = self.root.parent / f"incomplete-{parent_height}"
                with self.assertRaises(ValueError), open_journal(incomplete, Tip(), 0, "genesis", bootstrap=backup):
                    pass
                with open_journal(incomplete, Tip(), 0, "genesis") as journal:
                    self.assertEqual(journal.db.execute("SELECT count(*) FROM proofs").fetchone(), (0,))
                receipt = read_json(backup / "observer-receipt.json")
                write_json(backup / "observer-receipt.json", receipt | {"quarantined": False, "conflicts": []},
                           replace=True)
                with self.assertRaisesRegex(ValueError, "unlisted conflict"), open_journal(
                        incomplete, Tip(), 0, "genesis", bootstrap=backup):
                    pass

    def test_killed_sqlite_transaction_cannot_advance_verified_cursor(self):
        with self.open() as journal:
            self.poll(journal, {"a": {"parent": "genesis", "tip": "one"}})
        process = subprocess.run([sys.executable, "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
db.execute("INSERT INTO proofs VALUES (2, 'two', ?)", (b'{"parent":"one","tip":"two"}',))
os._exit(82)
""", str(self.root / "certificates.sqlite3")], check=False)
        self.assertEqual(process.returncode, 82)
        with self.open(1, "one") as recovered:
            self.assertEqual(recovered.ledger.height, 1)
            self.assertEqual(self.poll(recovered, {"b": {"parent": "one", "tip": "two"}})["verified_height"], 2)
