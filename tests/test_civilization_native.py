import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import codec, ledger, monetary_constitution
from qualification import civilization_assurance as roles
from qualification import civilization_assurance_admission as admission
from qualification import civilization_native as native
from qualification.civilization_assurance_reader import clock_record
from qualification.civilization_native_commerce import read_external
from sovereign_compute import frontier_capture as capture


class ReviewerIntakeTests(unittest.TestCase):
    def test_authenticated_timeout_deposits_only_a_negative_review(self):
        packet = Path(__file__).resolve().parents[1] / "evidence/civilization-genesis/receivers/h29.zip"
        stage = "FC-C"
        with tempfile.TemporaryDirectory() as root, ZipFile(packet) as archive:
            paths = [
                "anchors/evaluation-contract.json", "anchors/funded.json", "native/charter.json",
                f"native/claims/{stage}.json", f"native/review-intents/{stage}.json",
            ]
            folder = Path(root)
            assessment = folder / "science/stages" / stage
            paths.extend(f"science/stages/{stage}/{name}" for name in
                         (f"{stage}.json", "technical-report.json", "submitted-solver.py", "delivery.json"))
            for name in paths:
                archive.extract(name, folder)

            campaign, anchors, custody = (folder / part for part in ("native", "anchors", "custody"))
            receipt_path = assessment / f"{stage}.json"
            report_path = assessment / "technical-report.json"
            delivery_path = assessment / "delivery.json"
            claim_path = campaign / "claims" / f"{stage}.json"
            intent_path = campaign / "review-intents" / f"{stage}.json"
            receipt = admission.read(receipt_path)
            report = admission.read(report_path)
            claim = admission.read(claim_path)
            charter = admission.read(campaign / "charter.json")
            contract = json.loads((anchors / "evaluation-contract.json").read_bytes())
            order = next(item for item in charter["mission"]["terms"]["entitlements"] if item["stage"] == stage)
            agreement = charter["agreements"][order["label"]]
            actor = receipt["reviewer_address"]
            job = capture.job_id(agreement)
            spec = capture.agreement_id(agreement)
            terms = {key: agreement[key] for key in ("sponsor", "worker", "reviewer", "arbiter", "amount", "expires")}
            terms.update(spec=spec, local_verdict_class=roles.STAGES[stage])
            (custody / actor).mkdir(parents=True)
            roles.install_scope(
                custody, actor, chain_id=agreement["chain_id"], jobs={job: terms}, asset_contract=1,
                customer_id=1, maximum_purchase_units=0, maximum_successor_units=0, maximum_fee=1,
                contract_sha256=receipt["contract_sha256"], population_commitment=receipt["population_commitment"],
                stage_populations=contract["stage_population_sha256"],
            )

            def receive():
                return admission.receive(
                    campaign=campaign, custody=custody, anchors=anchors, receipt_path=receipt_path,
                    expected_receipt=admission.hashfile(receipt_path), report_path=report_path,
                    expected_stage=stage, expected_funding=admission.hashfile(anchors / "funded.json"),
                )

            self.assertEqual(receive()["decision"], "GO")
            case = report["results"][0]["case_id"]
            report["results"] = [{"case_id": case, "accepted": False, "error": "candidate failed: timed out"}]
            delivery_path.write_bytes(roles.portable(
                {"stage": stage, "case_outputs": [{"case": case, "accepted": False, "output_sha256": None}]},
            ))
            receipt["delivery_sha256"] = admission.hashfile(delivery_path)

            def submit(decision, eligible):
                report["all_cases_passed"] = eligible
                report_path.write_bytes(roles.portable(report))
                receipt.update(decision=decision, eligible=eligible, evaluation_sha256=admission.hashfile(report_path))
                receipt_path.write_bytes(roles.portable(receipt))
                digest = admission.hashfile(receipt_path)
                bound = codec.digest("civilization-native-technical-receipt-v1", digest)
                claim["technical_receipt_sha256"] = digest
                claim["evidence"]["measurements"] = bound
                evidence = capture.evidence_id(agreement, claim["evidence"], claim["salt"])
                claim["verdict"].update(evidence=evidence, review=bound, approve=eligible)
                claim_path.write_bytes(roles.portable(claim))
                native_input = {"job": job, "spec": spec, "evidence": evidence, "approve": eligible,
                                "verdict": capture.verdict_id(agreement, evidence, claim["verdict"])}
                intent_path.write_bytes(roles.portable({"binding": receipt, "native_input": native_input}))
                return custody / actor / "approved" / f"review-{roles.fingerprint(native_input)}.json"

            negative_review = submit("NO-GO", False)
            outcome = receive()
            self.assertEqual(outcome["decision"], "NO-GO")
            self.assertFalse(outcome["eligible"])
            self.assertFalse(outcome["native_signature_issued_by_intake"])
            self.assertFalse(admission.read(negative_review)["native_input"]["approve"])
            false_go = submit("GO", True)
            with self.assertRaisesRegex(ValueError, "do not support this positive verdict"):
                receive()
            self.assertFalse(false_go.exists())


class NativeProcurementInputTests(unittest.TestCase):
    def test_finite_offchain_quotes_and_rejection_of_ambiguous_amounts(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "offer.json"
            path.write_text('{"usd":24.03,"test":12000}')
            self.assertEqual(read_external(path), {"usd": 24.03, "test": 12000})
            for example in ('{"fee":1,"fee":2}', '{"usd":NaN}', '{"usd":1e999}'):
                path.write_text(example)
                with self.subTest(example=example), self.assertRaises(ValueError):
                    read_external(path)

    def test_nonoverlapping_custody_and_immutable_public_pins(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            target = folder / "head.json"
            native.publish(target, {"height": 1})
            native.publish(target, {"height": 1})
            with self.assertRaisesRegex(ValueError, "differs"):
                native.publish(target, {"height": 2})
            with self.assertRaisesRegex(ValueError, "outside"):
                with native.campaign_lock(folder, folder / "custody"):
                    pass

    def test_per_invocation_history_budget_and_missing_positions(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "seals").mkdir()
            (folder / "genesis.json").write_text(
                json.dumps({"native_asset": {"symbol": "TEST"}})
            )
            for height in range(1, 258):
                (folder / "seals" / f"{height:08d}.json").touch()
            with (
                patch.object(native, "StandardNativeLedger"),
                patch.object(native, "StandardCrypto"),
                patch.object(native, "NativeHistory") as reader,
            ):
                with self.assertRaisesRegex(ValueError, "budget"):
                    native.replay(folder, max_blocks=256)
                reader.assert_not_called()
                (folder / "seals/00000256.json").unlink()
                with self.assertRaisesRegex(ValueError, "Incomplete"):
                    native.replay(folder, max_blocks=257)
                reader.assert_not_called()

    def test_clock_receipt_requires_its_own_quorum_and_conserves_escrow(self):
        profile = monetary_constitution.FIELD
        seats = [f"clock-{i}" for i in range(4)]
        accounts = {seat: {"balance": 0, "policy": seat} for seat in seats}
        previous = SimpleNamespace(
            genesis={profile: {"time_attestors": seats}},
            tip="parent", crypto=object(),
            state={profile: {"utc": 100}, "accounts": accounts},
        )
        advanced = SimpleNamespace(state={profile: {"utc": 101}, "accounts": accounts})
        body = {"kind": monetary_constitution.CLOCK, "actor": seats[0], "nonce": 0,
                "payload": {"parent": previous.tip, "utc": 101}}
        packet = {"body": body, "signatures": {"family": "actor"},
                  "proof": {seats[1]: {"family": "first"}, seats[2]: {"family": "second"}}}
        assignment = {"evidence_sha256": None}
        reader = "qualification.civilization_assurance_reader"
        with patch(f"{reader}.sdk.native_supply", return_value={"job_escrow": "3200"}):
            with patch(f"{reader}.role_signature") as verify:
                record = clock_record(previous, advanced, packet, assignment)
                self.assertEqual(record["clock_attestors"], seats[:3])
                self.assertEqual(record["observed_utc"], 101)
                self.assertEqual(verify.call_count, 3)
                self.assertEqual(verify.call_args_list[0].args[-1], ledger.tx_message(body))
                self.assertEqual(verify.call_args_list[1].args[-1], monetary_constitution.time_message(body, seats[1]))
            with self.assertRaisesRegex(ValueError, "monetary authority"):
                clock_record(previous, advanced, {**packet, "proof": {seats[1]: {}}}, assignment)
            with self.assertRaisesRegex(ValueError, "monetary authority"):
                clock_record(previous, advanced, packet, {"evidence_sha256": "economic"})
            changed_accounts = {**accounts, seats[0]: {"balance": 1, "policy": seats[0]}}
            changed = SimpleNamespace(state={**advanced.state, "accounts": changed_accounts})
            with self.assertRaisesRegex(ValueError, "economic custody"):
                clock_record(previous, changed, packet, assignment)


if __name__ == "__main__":
    unittest.main()
