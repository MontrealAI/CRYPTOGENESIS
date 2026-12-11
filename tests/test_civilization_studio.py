"""Exercise the installed Studio boundaries without funds or external messages."""

from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from unittest import mock

from qualification import civilization_origin as origin
from qualification.civilization_journal import ACTS, DECISIONS, Journal
from qualification.civilization_studio import Server, Studio, audit_case, plan, quality_gate


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = Studio(self.root)
        self.journal = self.app.journal

    def command(self, action, **args):
        status = self.journal.state()
        return {k: status[k] for k in ("profile", "case", "revision")} | {
            "id": "step-" + str(status["revision"]), "action": action, "args": args}

    def test_single_writer_and_lost_response(self):
        request = self.command("arrival")
        def submit(i):
            try:
                return self.journal.command({**request, "id": str(i)})
            except ValueError:
                return None
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(submit, range(4)))
        self.assertEqual(sum(x is not None for x in results), 1)
        i = next(i for i, item in enumerate(results) if item)
        self.assertEqual(submit(i), results[i])
        with self.assertRaises(ValueError):
            self.journal.command({**request, "id": str(i), "action": "initiation"})
        self.assertEqual(self.journal.audit()["events"], 1)

    def test_native_interruption_recovers_one_origin(self):
        for action in ACTS[:7]:
            if action in DECISIONS:
                self.journal.command(self.command(action, decision="decline"))
                self.assertEqual(self.journal.state()["next"], action)
            self.journal.command(self.command(action, **({"decision": "rehearse"} if action in DECISIONS else {})))
        request = self.command("manifestation")
        real = origin.establish
        written = []
        def interrupted(*args):
            written.append(real(*args))
            raise OSError("interrupted after atomic publish")
        with mock.patch.object(origin, "establish", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.journal.command(request)
        self.journal = Journal(self.root)
        self.assertEqual(self.journal.state()["next"], "manifestation")
        self.assertEqual(self.journal.command(request)["result"]["checkpoint"], written[0])
        with self.assertRaises(ValueError):
            real(self.root, "other-case")
        for action in ACTS[8:]:
            self.journal.command(self.command(action))
        status = self.journal.state()
        self.assertEqual(status["completed"], list(ACTS))
        self.assertFalse(status["services"]["public_opening"])
        self.assertFalse(status["services"]["financial_activation"])
        self.assertTrue(status["services"]["current_local_replay"])
        proof = audit_case(Journal(self.root))["cold_replay"]
        self.assertEqual(proof, written[0])
        self.assertEqual(proof["approvals"], 13)
        self.assertEqual(sum(map(int, proof["balances_atoms"].values())), 10**18)
        self.assertEqual(proof["height"], 1)
        continuity = self.app.continuity({})
        self.assertEqual(continuity["balances_atoms"], proof["balances_atoms"])
        self.assertEqual([c["voters"] for c in continuity["trials"]], [4, 0, 0, 0])
        self.assertEqual([c["hold"] for c in continuity["trials"]], [False, True, True, True])
        self.assertFalse(continuity["signing_authorized"])

    def test_no_shortcuts_or_silent_journal_truncation(self):
        for request in [self.command("manifestation"), self.command("activation_review", decision="rehearse"),
                        self.command("arrival") | {"case": "another"}, self.command("arrival") | {"profile": "other"}]:
            with self.assertRaises(ValueError):
                self.journal.command(request)
        for action in ACTS[:2]:
            self.journal.command(self.command(action))
        with sqlite3.connect(self.journal.db) as db:
            db.execute("DELETE FROM commands WHERE revision=1")
        with self.assertRaises(ValueError):
            self.journal.audit()

    def test_all_terms_reviewed(self):
        example = self.app.example({})
        result = plan(example["plan"])
        self.assertEqual(result["maximum_debit"], "720")
        self.assertFalse(plan({**example["plan"], "limit": 650})["within_budget"])
        order = {"plan": example["plan"], "request": example["request"], "plan_id": result["plan_id"]}
        approval = self.app.review(order)
        commit = {"order": order, "order_id": approval["order_id"]}
        order["request"]["rights"]["through"] += 1
        with self.assertRaisesRegex(ValueError, "changed"):
            self.app.invoice(commit)
        order["request"]["rights"]["through"] -= 1
        order["request"]["costs"]["support"] += 31
        with self.assertRaisesRegex(ValueError, "costs exceed"):
            self.app.invoice(commit)
        order["request"]["costs"]["support"] -= 31
        first = self.app.invoice(commit)
        self.assertEqual(first, self.app.invoice(commit))
        self.assertEqual(first["net"], 280)
        self.assertEqual(audit_case(self.journal)["missions"]["height"], 1)

    def test_quality_and_ceiling(self):
        data = dict(invoices=100, correct=98, missed_duplicates=0, charge=59, fee=2, limit=61)
        self.assertEqual(quality_gate(data)["status"], "review-required")
        for change in [dict(correct=97), dict(correct=99, missed_duplicates=1), dict(limit=60)]:
            value = quality_gate(data | change)
            self.assertEqual(value["status"], "hold")
            self.assertFalse(value["payment_authorized"])

    @unittest.skipUnless(shutil.which("node"), "Node is required for the view integration test")
    def test_live_local_api_and_view(self):
        with Server(self.app) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                connection.request("GET", "/")
                page = connection.getresponse().read()
                connection.close()
                self.assertIn(b"/studio.js", page)
                self.assertNotIn(server.token.encode(), page)
                client = Path(__file__).with_name("civilization_studio_ui.cjs")
                p = subprocess.run(["node", str(client)], input=json.dumps([server.origin, server.token]),
                                   text=True, capture_output=True, timeout=90)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(self.app.history({})["height"], 1)
                self.assertEqual(self.journal.state()["next"], "initiation")
            finally:
                server.shutdown()
                thread.join(5)
