"""Check that a recorded candidate refusal survives cold scientific replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from qualification.civilization_evaluation import assess, replay
from qualification.civilization_evaluation.common import canonical, data, digest, file_hash, save


class AdverseReadbackTests(unittest.TestCase):
    def test_nonminimal_delivery_is_rejected_with_measured_work_retained(self):
        with TemporaryDirectory() as working:
            root = Path(working)
            stage = "FC-D"
            salt = b"synthetic-nonminimal-wire-regression"
            cases = {stage: digest(salt)}
            terms = {"population_commitment": "test", "stage_population_sha256": cases,
                     "stages": {stage: {"positive": 1, "negative": 0, "role": "reviewer-0"}}}
            case = {"case_id": "test-case", "budget_bytes": 100}
            optimum_plan = {"status": "complete", "requests": ["minimal"]}
            candidate_plan = {"status": "complete", "requests": ["nonminimal"]}
            pin = {"height": 4}
            source = SimpleNamespace(setup_ns=0, native={}, populated={})
            args = SimpleNamespace(
                stage=stage, solver=root / "solver.py", manifest=root / "manifest.json", pin=root / "pin.json",
                funding=root / "funding.json", mission=root / "mission.json", salt=root / "salt",
                output=root / stage, registration_sha256=None, evaluator_source="test", domain=None,
                populated=None, cost_sha256=None, parent_sha256=None,
            )
            args.solver.write_text("", encoding="utf-8")
            args.salt.write_bytes(salt)
            save(args.manifest, {})
            save(args.pin, pin)
            save(args.funding, {"head": pin, "total_initial_escrow": 5_500})
            save(args.mission, {"evaluation": {"contract_sha256": assess.CONTRACT_SHA, "populations": cases}})
            args.solver_sha256 = file_hash(args.solver)
            args.manifest_sha256 = file_hash(args.manifest)
            args.pin_sha256 = file_hash(args.pin)

            def create_case(_sources, _stage, _index, _salt, destination):
                destination.mkdir()
                save(destination / "lineage.json", {})
                return case, {}

            def fetch(_case, plan, *_):
                spent = 25 if plan == optimum_plan else 40
                return {"classification": "verified-complete", "billed_bytes": spent, "body_bytes": spent,
                        "output_bytes": 120, "delivery_sha256": digest(b"recovered"), "ranges": plan["requests"]}

            with patch.multiple(assess, contract=lambda: terms, Sources=lambda *_: source, create_case=create_case,
                                optimum=lambda _: 25, conventional=lambda _: optimum_plan,
                                run=lambda *_: (candidate_plan, {"cpu_ns": 3, "exit_code": 0}), fetch=fetch):
                assess.execute(args)
            receipt = data(args.output / f"{stage}.json")
            report = data(args.output / "technical-report.json")
            observation, = report["results"]
            self.assertEqual(receipt["decision"], "NO-GO")
            self.assertFalse(receipt["eligible"])
            self.assertFalse(observation["accepted"])
            self.assertFalse(observation["agrees_with_exact_wire"])
            self.assertEqual(report["complete_resource_usage"]["case_cold_wire_bytes"], 40)
            self.assertEqual(observation["physical"]["output_bytes"], 120)
            with patch.multiple(replay, contract=lambda: terms, create_case=create_case, optimum=lambda _: 25, fetch=fetch):
                result = replay.verify_stage(args.output, source)
            self.assertEqual(result["decision"], "NO-GO")
            self.assertEqual(result["qualifying_positive"], 0)
            self.assertEqual(result["wire"], 40)
            self.assertEqual(result["results"][0]["wire"], 40)
            self.assertEqual(result["results"][0]["error"], observation["error"])

    def test_recovers_expected_refusal_and_rejects_inconsistent_record(self):
        with TemporaryDirectory() as working:
            folder = Path(working) / 'FC-D'
            case = {'case_id': 'test-case', 'receivers': [{'id': 'site', 'have': [], 'want': ['evidence']}]}
            stored = folder / 'cases' / case['case_id']
            stored.mkdir(parents=True)
            save(stored / 'origin.json', {})
            save(stored / 'case.json', case)
            save(stored / 'conventional-plan.json', {'status': 'complete'})
            save(stored / 'candidate-plan.json', {'status': 'infeasible'})
            save(folder / 'funded-head.json', {})
            save(folder / 'delivery.json', {
                'stage': 'FC-D', 'case_outputs': [
                    {'case': case['case_id'], 'accepted': False, 'output_sha256': None},
                ],
            })
            save(folder / 'constructor-manifest.json', {})
            (folder / 'submitted-solver.py').write_text('', encoding='utf-8')
            salt = b'synthetic-refusal-regression'
            terms = {'population_commitment': 'test', 'stage_population_sha256': {'FC-D': digest(salt)},
                     'stages': {'FC-D': {'positive': 1, 'negative': 0}}}
            observed = {'case_id': case['case_id'], 'private_input_sha256': digest(canonical(case)),
                        'minimum_billed_bytes': 25, 'execution': {'exit_code': 0},
                        'accepted': False, 'error': 'feasible service was refused'}
            report = {'stage_reveal_hex': salt.hex(), 'all_cases_passed': False, 'results': [observed],
                      'lock': {'manifest_sha256': file_hash(folder / 'constructor-manifest.json')}}
            receipt = {'stage': 'FC-D', 'contract_sha256': replay.CONTRACT_SHA,
                       'population_commitment': 'test', 'stage_population_sha256': digest(salt),
                       'delivery_sha256': file_hash(folder / 'delivery.json'),
                       'funding_checkpoint_sha256': file_hash(folder / 'funded-head.json'),
                       'instrument_sha256': file_hash(folder / 'submitted-solver.py'),
                       'decision': 'NO-GO', 'eligible': False}

            def record():
                save(stored / 'independent-meter.json', observed)
                save(folder / 'technical-report.json', report)
                receipt['evaluation_sha256'] = file_hash(folder / 'technical-report.json')
                save(folder / 'FC-D.json', receipt)

            def create_case(_sources, _stage, _index, _salt, root):
                root.mkdir()
                save(root / 'lineage.json', {})
                return case, {}

            def fetch(_case, plan, *_):
                if plan['status'] == 'infeasible':
                    raise ValueError('feasible service was refused')
                return {'billed_bytes': 25}

            with patch.multiple(replay, contract=lambda: terms, create_case=create_case,
                                optimum=lambda _: 25, fetch=fetch):
                record()
                result = replay.verify_stage(folder, None)
                self.assertEqual(result['decision'], 'NO-GO')
                self.assertEqual(result['qualifying_positive'], 0)
                self.assertEqual(result['results'][0]['error'], observed['error'])

                observed['error'] = 'different execution result'
                record()
                with self.assertRaisesRegex(ValueError, 'recorded candidate outcome differs'):
                    replay.verify_stage(folder, None)
