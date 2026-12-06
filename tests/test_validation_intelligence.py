import concurrent.futures
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase, mock

from cryptogenesis.codec import CodecError, digest
from qualification.validation_intelligence import engine, queue


def case(name="reconcile", funded="100000000000000000003"):
    mission = {"version": 1, "id": name, "purpose": "Check a TEST work order.",
               "claim": {"kind": "escrow-reconciliation", "funded": funded, "phase": "closed"}}
    evidence = {"effects": [{"id": "payment", "kind": "payment", "amount": funded}], "outstanding": "0"}
    return mission, evidence


class CheckTests(TestCase):
    def test_exact_evidence_is_bound_to_the_receipt(self):
        mission, evidence = case(funded="9" * 78)
        good = engine.evaluate(mission, evidence)
        self.assertEqual(good["status"], "PASS")
        self.assertEqual(good["observation"]["accounted"], "9" * 78)
        self.assertEqual(good["authority"], "verification-only")
        self.assertEqual(good["receipt"], digest("validation-intelligence-receipt-v1",
                                                {k: v for k, v in good.items() if k != "receipt"}))
        evidence["effects"][0]["amount"] = "1"
        failure = engine.evaluate(mission, evidence)
        self.assertEqual((failure["status"], failure["reason"]), ("FAIL", "ESCROW_MISMATCH"))
        self.assertNotEqual(failure["evidence"], good["evidence"])

    def test_duplicate_and_wrong_lifecycle_are_rejected(self):
        mission, evidence = case(funded="2")
        evidence["effects"][0]["amount"] = "1"
        evidence["effects"].append(deepcopy(evidence["effects"][0]))
        self.assertEqual(engine.evaluate(mission, evidence)["reason"], "DUPLICATE_EFFECT")
        evidence["effects"].pop()
        evidence["outstanding"] = "1"
        self.assertEqual(engine.evaluate(mission, evidence)["reason"], "PHASE_MISMATCH")
        mission["claim"]["phase"] = "open"
        self.assertEqual(engine.evaluate(mission, evidence)["status"], "PASS")

    def test_unknown_and_incomplete_results_abstain(self):
        mission, evidence = case()
        self.assertEqual(engine.evaluate(mission)["reason"], "MISSING_EVIDENCE")
        mission["claim"] = {"kind": "unavailable-specialist"}
        self.assertEqual(engine.evaluate(mission, evidence)["reason"], "UNSUPPORTED_CLAIM")
        with self.assertRaises(engine.ContractError):
            engine.evaluate({**mission, "authority": "release-funds"}, evidence)

    def test_invalid_numeric_and_duplicate_json_are_refused(self):
        mission, evidence = case()
        for bad in (0, True, "01", "-1", "1e2", "9" * 79):
            evidence["outstanding"] = bad
            self.assertEqual(engine.evaluate(mission, evidence)["reason"], "MALFORMED_EVIDENCE")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.json"
            path.write_bytes(b'{"outstanding":"0","outstanding":"1"}')
            with self.assertRaises(CodecError):
                engine.read_document(path)

    def test_artifact_verdict_is_based_on_measured_bytes(self):
        data = b"published-file\n"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact"
            path.write_bytes(data)
            mission = {"version": 1, "id": "file", "purpose": "Verify downloaded bytes.",
                       "claim": {"kind": "artifact-sha256", "bytes": len(data), "sha256": sha256(data).hexdigest()}}
            self.assertEqual(engine.evaluate(mission, engine.measure_artifact(path))["status"], "PASS")
            path.write_bytes(b"changed!-file\n")
            self.assertEqual(engine.evaluate(mission, engine.measure_artifact(path))["reason"], "ARTIFACT_MISMATCH")


class QueueTests(TestCase):
    def test_repeatable_admission_restart_and_transactional_collision(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.sqlite3"
            job = case()
            with closing(queue.open_queue(path)) as db:
                self.assertEqual(queue.enqueue(db, [job, job]), 1)
                with self.assertRaises(queue.ContractError):
                    queue.enqueue(db, [case("rolled-back"), case(funded="9")])
                self.assertIsNone(queue.result(db, "reconcile"))
            with closing(queue.open_queue(path)) as db:
                with self.assertRaises(queue.ContractError):
                    queue.result(db, "rolled-back")
                with mock.patch.object(queue, "evaluate", side_effect=InterruptedError):
                    with self.assertRaises(InterruptedError):
                        queue.run_batch(db)
                self.assertIsNone(queue.result(db, "reconcile"))
            with closing(queue.open_queue(path)) as db:
                self.assertEqual(queue.run_batch(db), 1)
                self.assertEqual(queue.run_batch(db), 0)
                self.assertEqual(queue.result(db, "reconcile"), engine.evaluate(*job))

    def test_concurrent_workers_commit_one_outcome(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.sqlite3"
            job = case()
            with closing(queue.open_queue(path)) as db:
                queue.enqueue(db, [job])
            rendezvous = Barrier(2, timeout=4)

            def check(mission, evidence):
                rendezvous.wait()
                return engine.evaluate(mission, evidence)

            def work():
                with closing(queue.open_queue(path)) as db:
                    return queue.run_batch(db)

            with mock.patch.object(queue, "evaluate", check), concurrent.futures.ThreadPoolExecutor(2) as pool:
                workers = [pool.submit(work) for _ in range(2)]
                self.assertEqual(sorted(worker.result() for worker in workers), [0, 1])
            with closing(queue.open_queue(path)) as db:
                self.assertEqual(queue.result(db, "reconcile"), engine.evaluate(*job))
