"""Index-only regression with synthetic commitments. No TEST keys or native replay."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_growth import check
from receipt_stream import Receipts


def commitment(n):
    return f"{n:096x}:{n+1:096x}"


def envelope(n):
    return sha256(str(n).encode()).hexdigest()


class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        amounts = {"frontier-reserve": 5000, "network-security": 2000, "ecosystem": 1500,
                   "treasury": 978, "founder": 522}
        actors = list(amounts)[:3]
        out = BytesIO()
        index = Receipts(out, deferred=envelope(1280))
        index.start(dict(accounts={k: dict(balance=v*10**14) for k, v in amounts.items()},
                         native_fees=dict(collector="treasury", transfer=9)))
        cls.files = {}
        prior = None
        for n in range(1, 1281):
            if n == 1280:
                sender, payee, amount = "founder", "ecosystem", 7000000001
            else:
                sender, payee, amount = actors[n % 3], actors[(n+1) % 3], 1 + n*1000003 % 1000000007
            tx = dict(kind="transfer", actor=sender, nonce=index.nonce[sender],
                      payload=dict(to=payee, amount=amount, fee=9))
            tip, root = commitment(2*n), commitment(2*n+1)
            index.record(n, tip, root, tx, envelope(n))
            if n in (64, 512, 1280):
                version = (64, 512, 1280).index(n)+1
                pin = dict(height=n, chain=commitment(0), origin=commitment(1), deferred=index.deferred, tip=tip)
                report = dict(snapshot=pin, receipts=n, policy_version=version, retained_records=version,
                              prefix_verified=prior, authorization="NONE", live_qualification="HOLD",
                              first_envelope=index.first, index_sha256=index.rolling.hexdigest(),
                              matched_deferred_at=index.settled or None, balances=index.balance,
                              total_atoms=index.supply, fees=index.fees, transfer_volume=index.transferred,
                              state_root=root)
                cls.files[f"{n}.jsonl"] = out.getvalue()
                cls.files[f"audit-{n}.json"] = json.dumps(report).encode()
                prior = [n, report["index_sha256"]]

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, data in self.files.items():
            (self.root/name).write_bytes(data)

    def change(self, height, n, field, value):
        # Update the current file's reported digest so the inner check must fail.
        name = f"{height}.jsonl"
        rows = self.files[name].splitlines(keepends=True)
        row = json.loads(rows[n-1])
        row[field] = value
        rows[n-1] = json.dumps(row, separators=(",", ":")).encode() + b"\n"
        raw = b"".join(rows)
        (self.root/name).write_bytes(raw)
        audit = f"audit-{height}.json"
        report = json.loads(self.files[audit])
        report["index_sha256"] = sha256(raw).hexdigest()
        (self.root/audit).write_text(json.dumps(report))

    def test_complete_series(self):
        result = check(self.root)
        self.assertEqual((result["unique_payments"], result["deferred_at"], result["fee_atoms"],
                          result["final_atoms"], result["authorization"]), (1280, 1280, 11520, 10**18, "NONE"))

    def test_divergent_prefix_at_each_handover(self):
        for height, n in ((1280, 201), (512, 11)):
            self.change(height, n, 2, commitment(5000))
            with self.subTest(height=height), self.assertRaisesRegex(ValueError, "earlier receipt prefix"):
                check(self.root)

    def test_duplicate_within_or_across_indexes(self):
        for height, n, earlier in ((1280, 513, 512), (512, 65, 24), (64, 25, 24)):
            self.change(height, n, 3, envelope(earlier))
            with self.subTest(height=height), self.assertRaisesRegex(ValueError, "duplicate envelope"):
                check(self.root)

    def test_terminal_commitments(self):
        for field in (1, 2):
            self.change(512, 512, field, commitment(5000))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "terminal"):
                check(self.root)

    def test_malformed_digest_and_height(self):
        self.change(64, 25, 3, envelope(24).upper())
        with self.assertRaisesRegex(ValueError, "invalid envelope digest"):
            check(self.root)
        self.change(64, 1, 0, True)
        with self.assertRaisesRegex(ValueError, "receipt height"):
            check(self.root)

    def test_trailing_and_truncated_index(self):
        path = self.root/"64.jsonl"
        for data in (self.files[path.name] + b"\n", self.files[path.name][:-1]):
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "index"):
                check(self.root)
