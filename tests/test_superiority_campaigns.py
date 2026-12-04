from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import sha256
from qualification.superiority import campaigns


class CampaignJournalTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name) / "queue"
        self.payloads = (b"{}",) * len(campaigns.INPUTS)
        self.raw = canonical({"schema": campaigns.SCHEMA, "evaluator": campaigns.identity(),
                              "receipts": dict.fromkeys(campaigns.INPUTS, sha256(b"{}"))})
        self.pin = sha256(self.raw)

    def initialize_and_submit(self):
        with closing(campaigns.database(self.state, initialize=True)) as db:
            self.assertEqual(campaigns.submit(db, self.pin, self.raw, self.payloads)["status"], "queued")

    def test_pin_mutation_and_changed_evaluator_leave_no_record(self):
        with closing(campaigns.database(self.state, initialize=True)) as db:
            with self.assertRaisesRegex(ValueError, "externally retained"):
                campaigns.submit(db, sha256(b"wrong"), self.raw, self.payloads)
            with self.assertRaisesRegex(ValueError, "differs from its registered digest"):
                campaigns.submit(db, self.pin, self.raw, (b"[]", *self.payloads[1:]))
            changed = self.raw.replace(campaigns.identity()["readiness"].encode(), b"0" * 64)
            with self.assertRaisesRegex(ValueError, "installed sources"):
                campaigns.submit(db, sha256(changed), changed, self.payloads)
            self.assertIsNone(campaigns.work(db))

    def test_concurrent_workers_publish_one_terminal_assessment(self):
        self.initialize_and_submit()

        def claim():
            with closing(campaigns.database(self.state)) as db:
                return campaigns.work(db)

        with ThreadPoolExecutor(max_workers=4) as pool:
            completed = [result for result in pool.map(lambda _: claim(), range(4)) if result is not None]
        self.assertEqual(len(completed), 1)
        assessed, = completed
        self.assertEqual(assessed["status"], "refused")
        self.assertEqual(assessed["operational_promotion"], "ABSTAIN")
        with closing(campaigns.database(self.state, initialize=True)) as db:
            self.assertEqual(campaigns.submit(db, self.pin, self.raw, self.payloads)["status"], "refused")
            self.assertEqual(campaigns.inspect(db, self.pin, verify=True), assessed)
            with db:
                db.execute("UPDATE campaigns SET result=? WHERE pin=?", (b"{}", self.pin))
            with self.assertRaisesRegex(ValueError, "differs from replay"):
                campaigns.inspect(db, self.pin, verify=True)

    def test_interrupted_transaction_resumes_and_pause_survives_reopen(self):
        self.initialize_and_submit()
        script = """
from pathlib import Path
import os
import sys
from qualification.superiority.campaigns import database
db = database(Path(sys.argv[1]))
db.execute('BEGIN IMMEDIATE')
db.execute("UPDATE campaigns SET state='cancelled'")
os._exit(9)
"""
        child = subprocess.run([sys.executable, "-c", script, str(self.state)], check=False, timeout=10)
        self.assertEqual(child.returncode, 9)
        with closing(campaigns.database(self.state)) as db:
            self.assertEqual(campaigns.inspect(db, self.pin)["status"], "queued")
            with db:
                db.execute("UPDATE settings SET paused=1")
        with closing(campaigns.database(self.state)) as db:
            self.assertIsNone(campaigns.work(db))
            with db:
                db.execute("UPDATE settings SET paused=0")
            self.assertEqual(campaigns.work(db)["status"], "refused")

    def test_cancelled_job_survives_restart_without_requeue(self):
        self.initialize_and_submit()
        command = [sys.executable, "-m", "qualification.superiority.campaigns", "--state", str(self.state),
                   "cancel", self.pin]
        self.assertIn('"cancelled"', subprocess.check_output(command, text=True, timeout=10))
        with closing(campaigns.database(self.state)) as db:
            self.assertEqual(campaigns.submit(db, self.pin, self.raw, self.payloads)["status"], "cancelled")
            self.assertIsNone(campaigns.work(db))
