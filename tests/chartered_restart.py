"""Process interruption and replay checks for the installed chartered TEST controller."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import subprocess
import sys

from cryptogenesis import codec, ledger
from qualification.chartered_controller import Controller, HEAD, anchor
from tests import test_chartered_procedure as cases


# The separate process receives public blocks, the origin and the retained
# checkpoint only. Terminate without cleanup or any transaction acknowledgment.
CRASH = """
import os, sys
from pathlib import Path
from tempfile import TemporaryDirectory
from qualification.chartered_controller import Controller
from cryptogenesis.codec import loads
from cryptogenesis.crypto import OpenSSLCrypto
def refuse(*args):
    raise AssertionError("signing in observer")
OpenSSLCrypto.sign = refuse
db, origin, checkpoint, proposal = map(Path, sys.argv[1:])
observer = Controller(db, loads(origin.read_bytes()), loads(checkpoint.read_bytes()))
observer.record(loads(proposal.read_bytes()))
if observer._pending['body']['height'] == 24:
    observer.apply()
os._exit(73)
"""


class RestartChecks:

    class trial_type(cases.SignedEvidence.trial_type):
        controller = None

        def seal(self, intent, *, commit=True):
            if not self.controller or not commit:
                return super().seal(intent, commit=commit)
            block = super().seal(intent, commit=False)
            height = block["body"]["height"]
            if height == 24:
                self.interrupt(block)
            else:
                self.controller.record(block)
                self.controller.apply()
            self.f.chain = self.controller.ledger
            self.f.blocks.append(block)
            return block


    def recover_activation(self, intent):
        t, f = self.trial, self.f
        candidate = t.seal(intent, commit=False)
        message = f.chain.finality_message(candidate["body"])
        minority = {n: candidate["certificate"][n] for n in f.validators[:2]}
        incoming, = f.chain.state["validators"].keys() - set(f.validators)
        retired = f.validators[-1]
        with self.assertRaisesRegex(ledger.LedgerError, "distinct validator"):
            self.controller.record(dict(candidate, certificate=minority))
        with self.assertRaisesRegex(ledger.LedgerError, "unknown validator"):
            self.controller.record(dict(candidate, certificate={**minority, retired: f.sign(retired, message)}))
        block = dict(candidate, certificate={**minority, incoming: f.sign(incoming, message)})
        self.interrupt(block)
        f.chain = self.controller.ledger
        f.blocks.append(block)
        with self.assertRaises(ledger.LedgerError):
            f.chain.commit(block)

    def interrupt(self, block):
        t = self.trial
        h = block["body"]["height"]
        expected = self.f.chain.fork()
        expected.commit(block)
        self.controller.close()
        path = self.root / "public-block"
        path.write_bytes(codec.canonical(block))
        args = [str(self.db), str(self.root/"genesis"), str(self.root/"checkpoint")]
        crash = subprocess.run([sys.executable, "-B", "-c", CRASH, *args, str(path)], timeout=180)
        self.assertEqual(crash.returncode, 73)
        path.unlink()
        with closing(sqlite3.connect(self.db/"ledger.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT max(height) FROM blocks").fetchone()[0], 17 if h == 18 else 24)
            self.assertEqual(codec.loads(db.execute("SELECT value FROM metadata WHERE key=?", (HEAD,)).fetchone()[0]), block)
        # No recovery flag, candidate selector, proposal, signing key or override.
        restarted = subprocess.check_output([sys.executable, "-B", "-m", "qualification.chartered_controller",
                                             *args], timeout=180)
        receipt = codec.loads(restarted)
        self.restart_receipts[h] = receipt
        self.assertEqual(receipt, dict(**anchor(expected), state_root=expected.state_commitment(),
                                       revision=2 if h == 18 else 3,
                                       verifier=codec.digest("certified-verifier", self.expected_verifier)))
        self.controller = t.controller = Controller(self.db, self.f.genesis, self.minimum)
        retry = self.controller.submit(self.queued)
        self.assertEqual(self.ticket["id"], retry["id"])
        self.assertEqual(self.ticket["transaction_id"], retry["transaction_id"])
        if h == 18:
            self.assertEqual((retry["status"], retry["duplicate"]), ("pending", True))
        else:
            self.payment_receipt = retry
            self.assertEqual(retry["status"], "certified")
            self.assertEqual((retry["height"], retry["offset"], retry["block_id"]), (24, 0, expected.tip))
            self.assertEqual(self.controller.submit(self.queued), retry)
            self.assertEqual(anchor(self.controller.ledger), anchor(expected))

    def pending(self, journal):
        return self.controller.pending()

    def enqueue(self, journal, payment):
        self.restart_receipts = {}
        self.queued = payment
        t, f = self.trial, self.f
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.db = self.root / "controller"
        self.minimum = {field: self.old[field] for field in ("chain_id", "height", "block_id")}
        self.assertEqual(anchor(f.chain), self.minimum)
        (self.root/"checkpoint").write_bytes(codec.canonical(self.minimum))
        (self.root/"genesis").write_bytes(codec.canonical(f.genesis))
        self.controller = t.controller = Controller.create(self.db, f.genesis)
        self.addCleanup(lambda: self.controller.close())
        for block in f.blocks:
            self.controller.record(block)
            self.controller.apply()
        self.assertEqual(anchor(self.controller.ledger), self.minimum)
        self.ticket = self.controller.submit(self.queued)
        self.assertEqual((self.ticket["accepted"], self.ticket["duplicate"]), (True, False))
        t.interrupt = self.interrupt
