import json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
import inventory
import test_inventory as fixtures
import verify_reviews as v
import unittest


class Reviews(unittest.TestCase):
    setUp = fixtures.Check.setUp

    def write(self, name, obj):
        raw = json.dumps(obj).encode()
        (self.root / name).write_bytes(raw)
        return fixtures.sha(raw)

    def bundle(self, swap=False, partial=False, shared=False, empty=None, copy_artifact=False):
        keys = {role: Ed25519PrivateKey.generate() for role in ("producer", "reviewer")}
        if shared:
            keys["producer"] = keys["reviewer"]
        policy = dict(start=10, end=100, genesis=self.base["genesis"], build=self.base["build"])
        policy.update({k: key.public_key().public_bytes_raw().hex() for k, key in keys.items()})
        p = self.write("policy", policy)
        records = {}
        for gate in sorted(inventory.REQUIRED):
            def attachment(kind, content):
                name = gate + "." + kind
                if kind == empty:
                    (self.root / name).write_bytes(b"")
                    return fixtures.sha(b"")
                return self.write(name, content)

            row = dict(self.base, gate=gate, environment="live-test", result="pass",
                       artifact=attachment("artifact", ["fixture", gate]))
            env = dict(issued=20, expires=80, report=attachment("report", ["fixture" if copy_artifact else "review", gate]))
            for role, key in keys.items():
                msg = v.message(dict(row, role=role, policy=p, issued=20, expires=80, report=env["report"]))
                env[role] = (keys["producer"] if swap else key).sign(msg).hex()
            row["review"] = self.write(gate + ".review.json", env)
            records[gate] = self.write(gate + ".json", row)
            if partial:
                break
        return self.root, self.write("inventory.json", dict(self.base, records=records)), self.root/"policy", p

    def test_no_activation(self):
        result = v.verify(*self.bundle(), 25)
        self.assertEqual((result["authorization"], result["live_qualification"]), ("NONE","HOLD"))

    def test_signed_empty_attachment(self):
        for kind in ("artifact", "report"):
            args = self.bundle(partial=True, empty=kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                v.progress(*args, 25)

    def test_self_review(self):
        with self.assertRaises(InvalidSignature):
            v.verify(*self.bundle(swap=True), 25)
        with self.assertRaises(ValueError):
            v.verify(*self.bundle(shared=True), 25)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            v.verify(*self.bundle(partial=True), 25)

    def test_progress_authenticates_only_present_cases(self):
        args = self.bundle(partial=True)
        result = v.progress(*args, 25)
        self.assertEqual(result["reviewed_records"], ["constitution.allocation"])
        self.assertEqual(set(result["missing"]), inventory.REQUIRED - {"constitution.allocation"})
        self.assertEqual((result["live_qualification"], result["authorization"]), ("HOLD", "NONE"))
        self.write("constitution.allocation.report", ["changed"])
        with self.assertRaises(ValueError):
            v.progress(*args, 25)
        with self.assertRaises(InvalidSignature):
            v.progress(*self.bundle(partial=True, swap=True), 25)

    def test_time(self):
        b = self.bundle()
        for now in (9, 19, 80, 100):
            with self.assertRaises(ValueError):
                v.verify(*b, now)

    def test_changed_files(self):
        for name in ("policy", "node.archive.artifact", "wallet.english.report",
                     "settlement.native.review.json"):
            b = self.bundle()
            self.write(name, "changed")
            with self.assertRaises(ValueError):
                v.verify(*b, 25)

    def test_independent_report_is_not_the_artifact(self):
        with self.assertRaises(ValueError):
            v.progress(*self.bundle(partial=True, copy_artifact=True), 25)
