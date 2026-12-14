"""One installed, financially excluded TEST history. No independent operators.

All external findings and clock readings are fixtures. Use the same public
ledger replay for old and new machines. No locally selected evaluation hook.
"""
from base64 import b64encode
from contextlib import closing
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import (chartered_procedure as legacy, chartered_test as ct, codec,
                           continuity_machine as machine, crypto, founder_authority as fa,
                           history, ledger)
from sovereign_compute import isolated_vm, native
from tests import test_chartered_obligations as obligations, test_chartered_procedure as signed
from qualification import chartered_recovery as recovery
from qualification.chartered_controller import Controller, HEAD, anchor as checkpoint_anchor, verify_payment
from tests.chartered_restart import RestartChecks
from tests.test_chartered_span import replace_seat, span_rule

SUPPORTED = sys.platform == "linux" and find_spec("wasmtime") is not None

# The second machine checks joint coverage and requires a contribution from
# each observer. The next machine reads a record of two escrows and their sum.
JOINT = """(i32.and (i64.eq (call $r (i64.const 0)) (i64.const 2))
    (i32.and (i64.eq (i64.or (local.get $a) (local.get $b)) (i64.const 255))
        (i32.and (i64.lt_u (local.get $a) (i64.const 255))
                 (i64.lt_u (local.get $b) (i64.const 255)))))"""
CLAIMS = """(i32.and (i64.eq (call $r (i64.const 0)) (i64.const 3))
    (i32.and (i64.gt_u (local.get $a) (i64.const 0))
        (i32.and (i64.gt_u (local.get $b) (i64.const 0))
                 (i64.eq (i64.add (local.get $a) (local.get $b)) (call $r (i64.const 3))))))"""


def executable(expression, schema, yes, no):
    import wasmtime
    source = f"""(module
        (import "sovereign" "read" (func $r (param i64) (result i64)))
        (func (export "query") (export "execute") (param i64 i64 i64 i64 i64) (result i64)
          (local $a i64) (local $b i64)
          (local.set $a (call $r (i64.const 1)))
          (local.set $b (call $r (i64.const 2)))
          (i64.extend_i32_u {expression})))"""
    code = dict(module=b64encode(wasmtime.wat2wasm(source)).decode("ascii"),
                language=codec.digest("trial-spec", source), input_format=codec.digest("trial-format", schema))
    return dict(vm=machine.ABI, program=code, policy=codec.digest("trial-evidence-policy", [code, schema]),
                accept=yes, refuse=no)


@unittest.skipUnless(SUPPORTED, "isolated Linux Compute required")
class Decisions(unittest.TestCase):
    def test_no_fallback_and_explicit_verdict(self):
        new = executable(JOINT, "two masks", [31, 240], [255, 255])
        self.assertTrue(machine.evaluate(new, new["accept"]))
        self.assertFalse(machine.evaluate(new, new["refuse"]))
        with patch.object(isolated_vm, "execute", side_effect=isolated_vm.WorkerUnavailable):
            with self.assertRaises(isolated_vm.WorkerUnavailable):
                machine.evaluate(new, new["refuse"])
        for expr in ("(i32.const 2)", "(unreachable)"):
            with self.assertRaises(ledger.LedgerError):
                machine.evaluate(executable(expr, "bad", [1], [2]), [1])
        for bad in ([], [True], [-1], [1] * (machine.MAX_WORDS + 1)):
            with self.assertRaises(ledger.LedgerError):
                machine.evaluate(new, bad)
        with self.assertRaisesRegex(ledger.LedgerError, "unknown installed"):
            machine.evaluate(dict(new, vm="uninstalled"), [1])

    def test_reports_beyond_the_predecessor_format(self):
        new = executable(CLAIMS, "two claims and sum", [270, 300, 570], [270, 300, 571])
        self.assertTrue(machine.evaluate(new, new["accept"]))
        self.assertFalse(machine.evaluate(new, new["refuse"]))
        self.assertFalse(machine.evaluate(new, [0, 300, 300]))
        self.assertFalse(machine.evaluate(new, [270, 300, 570, 0]))
        with self.assertRaises(ledger.LedgerError):
            legacy.accepts(signed.BOTH, new["accept"])

    def test_old_enrollment_does_not_acquire_new_powers(self):
        new = executable(JOINT, "two masks", [31, 240], [255, 255])
        with self.assertRaisesRegex(ledger.LedgerError, "unsupported evidence machine"):
            legacy.check(dict(verification=None), dict(verification=new, reports=[1, 2]), signed.ROLES)


@unittest.skipUnless(SUPPORTED, "isolated Linux Compute required")
class MachineHandoff(RestartChecks, obligations.CharteredObligations):

    def configure_origin(self, genesis):
        signed.SignedEvidence.configure_origin(self, genesis)
        genesis[ct.FIELD][machine.FIELD] = machine.ABI

    def checkpoint(self, path, policy, keys):
        bundle = super().checkpoint(path, policy, keys)
        if path.name == "early":
            self.policy, self.witness_keys, self.initial = policy, keys, bundle
            self.old, _ = history.authenticate(policy, history.policy_digest(policy), bundle, at_unix=self.trial.now)
        return bundle

    def recover_activation(self, intent):
        super().recover_activation(intent)
        # Continue from a fresh directory with neither of the original databases.
        # Both Jobs and the payment remain open at the certified cut.
        f, t = self.f, self.trial
        backup = self.root / "backup"
        destination = self.root / "restored"
        witness = self.checkpoint(self.root / "witness", self.policy, self.witness_keys)
        policy_pin = history.policy_digest(self.policy)
        with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("restore signed")):
            pin = recovery.export(self.controller, backup)
            self.controller.close()
            original = self.db.rename(self.root / "offline")

            def restore(*, previous=self.old, decision=witness, expected=pin, when=t.now):
                return recovery.restore(backup, destination, expected, self.policy, policy_pin,
                                        decision, retained=previous, clock=lambda: when)

            with self.assertRaisesRegex(ledger.LedgerError, "wrong recovery inventory"):
                restore(expected=policy_pin)
            with self.assertRaisesRegex(history.HistoryError, "expired"):
                restore(when=t.now + 60)
            with self.assertRaises(history.HistoryError):
                restore(decision=dict(witness, approvals={}))
            with self.assertRaisesRegex(ledger.LedgerError, "retained wallet"):
                restore(previous=None)
            payment = backup / "payment-0.json"
            raw = payment.read_bytes()
            payment.unlink()
            with self.assertRaisesRegex(ledger.LedgerError, "incomplete"):
                restore()
            payment.write_bytes(codec.canonical({}))
            with self.assertRaisesRegex(ledger.LedgerError, "payment differs"):
                restore()
            payment.write_bytes(raw)
            with self.assertRaisesRegex(history.HistoryError, "witnessed commitment"):
                restore(previous=dict(self.old, state_root=codec.digest("wrong", self.old)))
            self.assertFalse(destination.exists())
            self.assertTrue((original / "ledger.sqlite3").is_file())
            # No fixture controller or signing material enters the recovery
            # process. Supply a simulated clock just as in the ledger trial.
            paths = [self.root / name for name in ("policy", "bundle", "wallet-anchor")]
            for path, data in zip(paths, (self.policy, witness, self.old), strict=True):
                path.write_bytes(codec.canonical(data))
            child = """
import sys
from cryptogenesis import crypto
def refuse(*args):
    raise AssertionError("observer attempted to sign")
crypto.OpenSSLCrypto.sign = refuse
now = int(sys.argv.pop(1))
from qualification.chartered_recovery import main
main(clock=lambda: now)
"""
            result = codec.loads(subprocess.check_output([
                sys.executable, "-B", "-c", child, str(t.now), "restore", backup, destination, *paths,
                "--policy-pin", policy_pin, "--recovery-pin", pin]))
            self.assertEqual(codec.loads((destination / "wallet-anchor.json").read_bytes()),
                             history.retained_anchor(witness["statement"]))
            self.assertEqual(result, dict(**checkpoint_anchor(f.chain),
                                         state_root=f.chain.state_commitment(), pending=1))
            with self.assertRaisesRegex(ledger.LedgerError, "fresh recovery"):
                restore()
            self.db = destination
            self.minimum = codec.loads((destination / "checkpoint.json").read_bytes())
            origin = codec.loads((destination / "origin.json").read_bytes())
            self.controller = t.controller = Controller(destination, origin, self.minimum)
            self.assertEqual(self.controller.ledger.state, f.chain.state)
            self.assertEqual(self.controller.pending(), [self.queued])
            self.assertTrue(self.controller.submit(self.queued)["duplicate"])
            self.assertEqual(native.locked_supply(self.controller.ledger.state), 30)
            f.chain = self.controller.ledger

    def change(self, vote, successor, reports, *, turnover=False, counterexample=None):
        t, f = self.trial, self.f
        self.expected_verifier = successor
        old = t.current()
        revision = old["revision"] + 1
        voters = list(t.reviewers[1:] if revision >= 3 else t.reviewers[:3])
        terms = t.terms(vote, delay=7 if turnover else 4)
        terms.update(instrument=codec.digest("reviewed-test-instrument", [old["instrument"], vote, successor]),
                     verification=successor, reports=reports)
        terms.update(machine.bindings(old, vote, successor, signed.ROLES))
        if counterexample:
            self.assertTrue(machine.evaluate(successor, counterexample))
            t.reject(t.amendment("publish", dict(terms, reports=counterexample), voters), "predecessor refused")
        if turnover:
            wrong = dict(terms, migration=f.evidence)
            t.reject(t.amendment("publish", wrong, voters), "migration differs")
            wrong = deepcopy(terms)
            wrong["verification"]["program"]["module"] = "AA=="
            t.reject(t.amendment("publish", wrong, voters), "verifier or migration")
        self.assertFalse(machine.evaluate(successor, reports))
        t.seal(t.amendment("publish", terms, voters))
        key, = t.current()["pending"]
        notice = t.current()["pending"][key]["notice"]
        t.seal(t.payment())
        self.assertEqual(notice, t.current()["pending"][key]["notice"])
        t.now = notice
        ratify = t.amendment("ratify", key, voters)
        t.seal(ratify)
        if turnover:
            replace_seat(t)
            t.seal(t.amendment("ratify", key, voters))
        tx = t.amendment("activate", key, voters)
        before = f.chain.state
        for role in ("operators", "owners"):
            absent = deepcopy(tx)
            absent["proof"][legacy.FIELD][role].popitem()
            t.reject(absent, "missing or unexpected fields")
        if turnover:
            # Worker failure is a local stop. An otherwise valid proposal
            # remains ratified and can be resumed with identical signatures.
            root = f.chain.state_commitment()
            with patch.object(isolated_vm, "execute", side_effect=isolated_vm.WorkerUnavailable):
                with self.assertRaises(isolated_vm.WorkerUnavailable):
                    f.chain.prepare_block([tx], timestamp=t.now)
            self.assertEqual(root, f.chain.state_commitment())
            stale = deepcopy(tx)
            stale["proof"][legacy.FIELD] = ratify["proof"][legacy.FIELD]
            t.reject(stale, "signature")
            # Before certification, a prepared successor has no effect.
            f.chain.prepare_block([tx], timestamp=t.now)
            self.assertEqual(old["verification"], t.current()["verification"])
            self.recover_activation(tx)
        else:
            t.seal(tx)
        self.assertEqual(revision, t.current()["revision"])
        self.assertEqual(successor, t.current()["verification"])
        for field in ("accounts", "compute"):
            self.assertEqual(before[field], f.chain.state[field])

    def transitions(self):
        t = self.trial
        first = dict(vm=legacy.VM, program=signed.BOTH, policy=codec.digest("trial", signed.BOTH),
                     accept=[255, 255], refuse=[31, 240])
        self.change([t.reviewers[0]], first, [31, 240])
        second = executable(JOINT, "two masks", [31, 240], [255, 255])
        self.change(span_rule(t), second, [255, 255], turnover=True, counterexample=[31, 240])
        self.assertFalse(machine.evaluate(first, [31, 240]))
        self.assertTrue(machine.evaluate(second, [31, 240]))
        third = executable(CLAIMS, "earned, unused, total", [17, 13, 30], [17, 13, 29])
        self.change([t.reviewers[1]], third, [31, 240], counterexample=[17, 13, 30])
        state = self.f.chain.state
        self.assertEqual(30, native.locked_supply(state))
        jobs = state["compute"]["jobs"]
        self.claims = [jobs[k]["escrow"] for k in ("earned", "unused")] + [native.locked_supply(state)]
        self.assertEqual(self.claims, [17, 13, 30])

    def test_old_wallet_verifies_escrow_and_two_distinct_closures(self):
        super().test_old_wallet_verifies_escrow_and_two_distinct_closures()
        t, f = self.trial, self.f
        self.assertEqual("ap", f.chain.state[fa.FIELD]["identity"])
        f.founder = "ap"
        # Only the verifier changes here. The succeeding holder uses the
        # previously certified escrow observations after the claims have closed.
        new = executable("(i32.and (i64.eq (call $r (i64.const 0)) (i64.const 2)) "
                         "(i64.eq (local.get $a) (local.get $b)))", "two matching observations", [7, 7], [7, 8])
        self.change(t.current()["procedure"], new, self.claims, counterexample=[7, 7])
        self.assertEqual(self.controller.submit(self.queued), self.payment_receipt)
        self.assertEqual(sorted(self.restart_receipts), [18, 24])
        self.assertEqual((30, 4), (f.chain.height, t.current()["revision"]))
        self.controller.close()
        self.controller = t.controller = Controller(self.db, f.genesis, self.minimum)
        self.assertEqual(self.controller.ledger.tip, f.chain.tip)
        self.assertEqual(self.controller.ledger.state, f.chain.state)
        self.assertEqual(self.controller.submit(self.queued), self.payment_receipt)
        with TemporaryDirectory() as work:
            path = Path(work) / "onward"
            bundle = self.checkpoint(path, self.policy, self.witness_keys)
            with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("replay signed")):
                payment = verify_payment(path, self.policy, history.policy_digest(self.policy), self.initial,
                                         bundle, self.payment_receipt, self.queued, at_unix=t.now, retained=self.old)
                self.assertEqual((payment["amount"], payment["fee"], payment["nonce"]), (7, 9, 2))
                self.assertEqual(payment["nonce"], self.queued["body"]["nonce"] + 1)
                restored, anchor = history.verify_history(path, self.policy, history.policy_digest(self.policy),
                                                          bundle, at_unix=t.now, previous=self.old)
            self.assertEqual((restored.tip, anchor["state_root"]), (f.chain.tip, f.chain.state_commitment()))
            self.assertEqual(restored.state, f.chain.state)


class RecoveryBoundary(signed.SignedEvidence):
    def configure_origin(self, genesis):
        super().configure_origin(genesis)
        genesis[ct.FIELD][machine.FIELD] = machine.ABI

    test_old_wallet_verifies_escrow_and_two_distinct_closures = None

    def test_conflict_or_missing_evidence_halts_recovery(self):
        t, f = self.trial, self.f
        root = Path(self.enterContext(TemporaryDirectory()))
        pin = checkpoint_anchor(f.chain)
        a = t.seal(t.payment(), commit=False)
        other = f.spending_envelope(f.payment(source="founder", amount=2), committee=False)
        b = t.seal(other, commit=False)
        for stage in ("pending", "applied"):
            directory = root / stage
            with closing(Controller.create(directory, f.genesis)) as ctl:
                ctl.record(a)
                if stage == "applied":
                    ctl.apply()
                minority = deepcopy(b)
                minority["certificate"].popitem()
                with self.assertRaises(ledger.LedgerError):
                    ctl.record(minority)
                with self.assertRaisesRegex(ledger.LedgerError, "conflicting certified"):
                    ctl.record(b)
                with self.assertRaises(ledger.LedgerError):
                    ctl.submit(other)
            with self.assertRaisesRegex(ledger.LedgerError, "conflicting certified"):
                Controller(directory, f.genesis, pin)
        path = root / "missing"
        with closing(Controller.create(path, f.genesis)) as ctl:
            ctl.record(a)
        with self.assertRaisesRegex(ledger.LedgerError, "contradictory trusted"):
            Controller(path, f.genesis, dict(pin, height=1, block_id=ledger.block_id(b["body"])))
        with closing(sqlite3.connect(path/"ledger.sqlite3")) as db, db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM blocks").fetchone()[0], 0)
            db.execute("DELETE FROM metadata WHERE key=?", (HEAD,))
        with self.assertRaisesRegex(ledger.LedgerError, "missing durable certificate"):
            Controller(path, f.genesis, pin)
        path = root / "journal"
        with closing(Controller.create(path, f.genesis)) as ctl:
            ctl.submit(other)
        with closing(sqlite3.connect(path/"payments.sqlite")) as db, db:
            db.execute("UPDATE pending SET nonce=nonce+1")
        with self.assertRaisesRegex(ledger.LedgerError, "inconsistent retained payment"):
            Controller(path, f.genesis, pin)
        (path/"payments.sqlite").unlink()
        with self.assertRaisesRegex(ledger.LedgerError, "missing durable payment journal"):
            Controller(path, f.genesis, pin)
