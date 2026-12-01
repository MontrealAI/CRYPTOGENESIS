"""Exercise exact enrollment, disclosed claims, and the local-only acceptance boundary."""

from copy import deepcopy
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.verification_lab import aggregate, constructor, disclosure, group, jobs


class AggregateVerificationTests(unittest.TestCase):
    def setUp(self):
        stamp = aggregate.digest("original source")
        self.scope = {"source_sha256": stamp, "program_sha256": stamp, "domain": "test"}
        self.values = [4, -9, 2, 3, 7, -4]
        self.blindings = [17, 5, 11, 3, 1, 29]
        self.instrument = aggregate.Instrument(self.scope, self.values, self.blindings)

    def test_detached_modes_agree_on_signed_total_empty_and_last_row(self):
        anchor = aggregate.independently_enroll(self.scope, self.values, self.blindings)
        self.assertEqual(anchor, self.instrument.anchor)
        request = [[0, 6], [4, 4], [2, 4], [5, 6]]
        for mode in ("paths", "shared", "table"):
            with self.subTest(mode=mode):
                raw = gzip.compress(canonical(self.instrument.issue(request, mode)), mtime=0)
                packet = aggregate.read_wire(raw, compressed=True)
                self.assertEqual(aggregate.verify(anchor, request, packet), [3, 0, 5, -4])

    def test_unapproved_anchor_or_claim_cannot_pass(self):
        request = [[2, 5]]
        packet = self.instrument.issue(request)
        anchor = deepcopy(self.instrument.anchor)
        anchor["scope"]["domain"] = "wrong"
        with self.assertRaises(ValueError):
            aggregate.verify(anchor, request, packet)
        anchor = self.instrument.anchor
        with self.assertRaises(ValueError):
            aggregate.verify(anchor, [[1, 5]], packet)
        packet["claims"][0][0] += 1
        with self.assertRaisesRegex(ValueError, "opening"):
            aggregate.verify(anchor, request, packet)

    def test_complete_table_checks_recurrence_and_canonical_compression(self):
        request = [[0, 6]]
        packet = self.instrument.issue(request, "table")
        anchor = deepcopy(self.instrument.anchor)
        anchor["prefixes"]["root"] = "0" * 64
        packet["anchor_sha256"] = aggregate.digest(anchor)
        with self.assertRaisesRegex(ValueError, "recurrence"):
            aggregate.verify(anchor, request, packet)
        raw = gzip.compress(canonical(packet), mtime=0)
        for bad in (raw + raw, raw + b"trailing", raw[:-1],
                    gzip.compress(b"x" * (2 * 1024**2 + 1), mtime=0)):
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                aggregate.read_wire(bad, compressed=True)

    def test_noncanonical_scalar_and_malformed_point_are_refused(self):
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            group.scalar(group.encode_scalar(group.ORDER).hex())
        with self.assertRaises(ValueError):
            group.point("ff" * 32)

    def test_disclosure_refuses_cumulative_individual_row_recovery(self):
        anchor = self.instrument.anchor
        selected = disclosure.enroll(anchor, [[0, 6], [2, 4]])
        disclosure.authorize(anchor, selected, [[2, 4]])
        with self.assertRaisesRegex(ValueError, "outside"):
            disclosure.authorize(anchor, selected, [[1, 3]])
        for slate in ([[1, 2]], [[0, 6], [1, 6]],
                      [[0, 6], [0, 3], [2, 6]]):
            with self.subTest(slate=slate), self.assertRaisesRegex(ValueError, "differencing"):
                disclosure.enroll(anchor, slate)


class ConstructorTests(unittest.TestCase):
    def test_constructs_a_measurement_and_rejects_unknown_operator(self):
        task = {"features": {"new": "int", "old": "int", "other": "int"}, "choices": [],
                "examples": [[{"new": 5, "old": 1, "other": 0}, 4], [{"new": 1, "old": 5, "other": 0}, 4],
                             [{"new": 2, "old": 1, "other": 0}, 1], [{"new": 5, "old": 4, "other": 0}, 1]]}
        policy = {"shapes": [], "contrast": False}
        result = constructor.construct(task, policy, exact=True)
        expr = result["program"]
        self.assertEqual(constructor.validate(expr, task["features"], []), 4)
        self.assertEqual(constructor.evaluate(expr, {"new": 2, "old": 4, "other": 991}), 2)
        self.assertIn("absolute(subtract(read,read))",
                      constructor.propose(policy, [expr])["proposals"][1]["shapes"])
        with self.assertRaisesRegex(ValueError, "operator"):
            constructor.validate(["execute", "anything"], task["features"], [])


class JobsReviewTests(unittest.TestCase):
    def test_requires_both_ephemeral_roles_and_exact_external_digests(self):
        stamp = aggregate.digest("fixture")
        scope = {"source_sha256": stamp, "program_sha256": stamp, "domain": "jobs-fixture"}
        instrument = aggregate.Instrument(scope, [3, 4], [19, 7])
        anchor = instrument.anchor
        queries = [[0, 2]]
        backend = OpenSSLCrypto()
        keys = {role: backend.generate("ed25519") for role in jobs.ROLES}
        policy = {"schema": jobs.POLICY, "reviewers": {role: key.public_key for role, key in keys.items()},
                  "disclosure": disclosure.enroll(anchor, queries)}
        job = jobs.define("valueless-fixture", anchor, policy, queries)
        packet = instrument.issue(queries)
        pins = {"anchor_sha": aggregate.digest(anchor), "policy_sha": aggregate.digest(policy),
                "job_sha": aggregate.digest(job)}
        docket = {"schema": jobs.DOCKET, "job": job, "packet": packet, "reviews": []}
        for role, key in keys.items():
            body = jobs.review_body(job, packet, role, [7])
            docket["reviews"].append({"body": body, "signature": backend.sign(key, jobs.signing_bytes(body))})
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, data in (("anchor.json", anchor), ("review-policy.json", policy), ("job-docket.json", docket)):
                (root / name).write_bytes(canonical(data))
            self.assertEqual(jobs.replay(root, **pins)["authority"], "none")
            with self.assertRaises(ValueError):
                jobs.replay(root, **{**pins, "policy_sha": "0" * 64})
        conflicted = deepcopy(docket)
        conflicted["reviews"][1] = conflicted["reviews"][0]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            jobs.verify_docket(anchor, policy, conflicted, **pins)
