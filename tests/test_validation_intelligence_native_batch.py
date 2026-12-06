from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, mock

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError
from qualification.validation_intelligence import cli, native
from sovereign_compute import native_jobs


def checkpoint_case():
    pin = {key: digest("native-batch-test-pin-v1", key) for key in ("chain_id", "tip", "state_root")}
    pin["height"] = 5
    return {"version": 1, "id": "checkpoint", "purpose": "Read a certified TEST checkpoint.",
            "claim": {"kind": "native-checkpoint", **pin}}


def job_case(checkpoint, name, funded="37"):
    job = {"id": native_jobs.bound_id("payer", digest("native-batch-test-slot-v1", name)[:64]),
           "spec": digest("native-batch-test-spec-v1", name), "evidence": digest("native-batch-test-evidence-v1", name),
           "amount": funded, "status": "settled"}
    return {**checkpoint, "id": name, "claim": {**checkpoint["claim"], "kind": "native-job-settlement", "job": job}}


class BatchTests(TestCase):
    def test_distinct_contract_checks_share_replay_and_preserve_result_order(self):
        checkpoint = checkpoint_case()
        paid = job_case(checkpoint, "paid")
        wrong = deepcopy(paid)
        wrong["id"] = "wrong-amount"
        wrong["claim"]["job"]["amount"] = "38"
        missing = job_case(checkpoint, "unavailable-job")
        record = {k: v for k, v in paid["claim"]["job"].items() if k != "id"}
        record.update(escrow=0, amount=37)
        state = {"compute": {"jobs": {}, "retired_jobs": {paid["claim"]["job"]["id"]: record}}}
        anchor = checkpoint["claim"]
        chain = SimpleNamespace(chain_id=anchor["chain_id"], height=anchor["height"], tip=anchor["tip"], state=state,
                                state_commitment=mock.Mock(return_value=anchor["state_root"]))
        genesis = {"native_asset": {"symbol": "TEST", "decimals": 0}, "native_compute": native.config()}
        history = mock.Mock(ledger=chain)
        with mock.patch.object(native, "read_document", return_value=genesis), mock.patch.object(native, "NativeHistory", return_value=history):
            missions = [checkpoint, paid, wrong, missing, paid]
            results = native.evaluate_native_batch(missions, "/unused")
            history.advance.assert_called_once_with(anchor["height"], anchor["tip"])
            chain.state_commitment.assert_called_once_with()
            self.assertEqual(results, [native.evaluate_native(item, "/unused") for item in missions])
        self.assertEqual([r["reason"] for r in results],
                         ["NATIVE_CHECKPOINT_VERIFIED", "NATIVE_CHECKPOINT_VERIFIED", "JOB_MISMATCH",
                          "JOB_MISSING", "NATIVE_CHECKPOINT_VERIFIED"])
        results[1]["observation"]["job"]["amount"] = "0"
        self.assertEqual(results[4]["observation"]["job"]["amount"], "37")

    def test_mismatched_pins_and_batch_limits_are_refused_before_evidence_is_opened(self):
        checkpoint = checkpoint_case()
        different = deepcopy(checkpoint)
        different["claim"]["tip"] = digest("native-batch-test-pin-v1", "different")
        with mock.patch.object(native, "read_document") as open_evidence:
            for invalid in ([], [checkpoint, different], [checkpoint] * (native.MAX_BATCH + 1), checkpoint):
                with self.assertRaises(native.ContractError):
                    native.evaluate_native_batch(invalid, "/unused")
            open_evidence.assert_not_called()

    def test_missing_evidence_returns_claim_specific_abstentions(self):
        checkpoint = checkpoint_case()
        paid = job_case(checkpoint, "paid")
        with TemporaryDirectory() as empty:
            batch = native.evaluate_native_batch([checkpoint, paid], empty)
            self.assertEqual(batch, [native.evaluate_native(mission, empty) for mission in (checkpoint, paid)])
            self.assertEqual([x["status"] for x in batch], ["ABSTAIN", "ABSTAIN"])
            self.assertNotEqual(batch[0]["receipt"], batch[1]["receipt"])

    def test_a_missing_runtime_abstains_instead_of_rejecting_the_checkpoint(self):
        genesis = {"native_asset": {"symbol": "TEST", "decimals": 0}, "native_compute": native.config()}

        def unavailable(*_args, **_kwargs):
            raise LedgerError("native Compute requires the pinned Wasmtime dependency") from ModuleNotFoundError("wasmtime")

        with mock.patch.object(native, "read_document", return_value=genesis), mock.patch.object(native, "NativeHistory", unavailable):
            checked = native.evaluate_native(checkpoint_case(), "/unused")
        self.assertEqual((checked["status"], checked["reason"]), ("ABSTAIN", "NATIVE_RUNTIME_UNAVAILABLE"))

    def test_cli_preserves_individual_results_and_abstention_exit_code(self):
        checkpoint = checkpoint_case()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "missions.json"
            path.write_text(json.dumps([checkpoint]), encoding="ascii")
            stdout = StringIO()
            with redirect_stdout(stdout):
                exit_code = cli.main([str(path), "--archive", tmp, "--batch"])
            self.assertEqual(exit_code, 3)
            self.assertEqual(json.loads(stdout.getvalue())[0]["reason"], "NATIVE_EVIDENCE_UNAVAILABLE")
