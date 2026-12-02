from copy import deepcopy
from hashlib import sha256
import unittest

from cryptogenesis import commission_archive as archive


def key_id(value):
    return sha256(value.encode()).hexdigest()


class ArchiveProofTests(unittest.TestCase):
    def test_membership_absence_shared_content_role_and_identity_survive_eviction(self):
        index = archive.Index()
        root = index.root
        for number in range(130):
            job = f"job-{number}"
            order = {"job": job, "work_id": key_id("subject" + job), "criteria": key_id("criteria"),
                     "amount": 1, "deadline": 10000, "category": "verification", "payee": "x", "beneficiary": "y"}
            payload = index.commission_payload(order)
            self.assertEqual(index.root, root)
            root = archive.insert(root, archive.opening_records(payload), payload["archive_paths"])
            opened = {"body": {"kind": "commission_contribution", "payload": payload}, "approvals": {"g1": {}}}
            index.record(opened, number * 2 + 1)
            payout = {"job": job, "artifact": key_id("a" + job), "evidence": key_id("e" + job)}
            body = {"kind": "reward_contribution", "payload": payout}
            claim = {"body": body, "proof": {"reviewers": {"r1": {}}}}
            after = archive.closed_record(index.orders[job], payout, ["r1"], number * 2 + 2)
            paths = index.reward_proof(body, index.orders[job], ["r1"], number * 2 + 2)
            root = archive.insert(root, archive.closed_records(job, after), paths)
            index.record(claim, number * 2 + 2)
            self.assertEqual(index.root, root)
        rec = index.receipt("job-0")
        self.assertEqual(archive.verify_receipt("job-0", rec["record"], rec["path"], root)["amount"], 1)
        for label, identity in (("job","job-0"), ("work",key_id("subjectjob-0")),
                                ("content",key_id("ajob-0")), ("content",key_id("ejob-0"))):
            path = index.path(archive.key(label, identity))
            with self.subTest(label=label), self.assertRaises(ValueError):
                archive.insert(root, [(label, identity, "new")], [path])
        for invalid in ([], rec["path"] + rec["path"], [[256, "a"*64]],
                        [[0, archive.EMPTY[0].hex()]], [[True, "1"*64]]):
            with self.assertRaises(ValueError):
                archive.verify_receipt("job-0", rec["record"], invalid, root)
        wrong = deepcopy(rec["record"])
        wrong["amount"] += 1
        with self.assertRaises(ValueError):
            archive.verify_receipt("job-0", wrong, rec["path"], root)
