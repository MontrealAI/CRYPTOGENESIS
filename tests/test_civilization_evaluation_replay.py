"""Check that a recorded candidate refusal survives cold scientific replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from qualification.civilization_evaluation import replay
from qualification.civilization_evaluation.common import canonical, digest, file_hash, save


class AdverseReadbackTests(unittest.TestCase):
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
