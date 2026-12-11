import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, main

PATH = Path(__file__).resolve().parents[1] / 'scripts/review_genesis_successor_sources.py'
SPEC = importlib.util.spec_from_file_location('source_review', PATH)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class SourceReviewTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Disposable fixture')
        self.put(M.DOMAIN_WRITER, 'FILES = ("cryptogenesis/ledger.py",)\n')
        self.put(M.STATE_WRITER, 'REVIEWED = ("cryptogenesis/ledger.py",)\n')
        self.put(M.STATE_WAVES, 'class Waves:\n    reviewed = ("qualification/waves.json",)\n')
        pins = 'HISTORICAL_PRODUCER = "historical-commit"\nHISTORICAL_FILES = "historical-pin"\n'
        domain = pins + 'BASE = ("cryptogenesis/extra.py",)\n'
        domain += ''.join(f'{name} = BASE + ()\n' for name in M.DOMAIN_EXTRAS)
        state = pins + ''.join(f'{name} = ("cryptogenesis/extra.py",)\n' for name in M.STATE_EXTRAS)
        self.put(M.DOMAIN_READER, domain)
        self.put(M.STATE_READER, state)
        for p in ('cryptogenesis/ledger.py', 'cryptogenesis/extra.py', 'qualification/waves.json', *M.STATE_CONTINUITY_EXTRAS):
            self.put(p, '# fixture\n')
        self.put('docs/evidence/stellar-state-waves/proofs.zip', 'historical fixture')
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args]).decode().strip()

    def put(self, name, value):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value, encoding='utf-8')

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def test_changed_dependency_and_unlisted_path_are_reported_not_admitted(self):
        self.put('cryptogenesis/ledger.py', 'new bytes\n')
        self.put('qualification/added.py', 'new research\n')
        candidate = self.commit()
        report = M.review(self.repo, self.base, candidate)
        self.assertTrue(report['original_producer_inputs_preserved'])
        self.assertEqual(report['inventory_differences']['domain_producer_selector']['changed_files'], ['cryptogenesis/ledger.py'])
        self.assertIn('qualification/added.py', report['changed_package_paths_outside_declared_inventories'])
        self.assertEqual(report['candidate']['commit'], candidate)
        self.assertNotEqual(report['candidate']['tree'], report['reviewed_base']['tree'])
        self.assertFalse(report['candidate_profile_enrolled'])
        self.assertFalse(report['historical_replay_verified'])
        self.assertFalse(report['independent_review_accepted'])
        self.assertFalse(report['production_authorized'])
        self.assertFalse(report['settlement_authorized'])
        self.assertEqual(report, M.review(self.repo, self.base, candidate))
        self.put('cryptogenesis/ledger.py', 'uncommitted modification\n')
        self.assertEqual(report, M.review(self.repo, self.base, candidate))

    def test_archive_change_is_reported(self):
        self.put('docs/evidence/stellar-state-waves/proofs.zip', 'changed historical fixture')
        report = M.review(self.repo, self.base, self.commit())
        self.assertFalse(report['original_producer_inputs_preserved'])
        self.assertEqual(report['changed_historical_evidence'], ['docs/evidence/stellar-state-waves/proofs.zip'])

    def test_original_pin_change_is_reported(self):
        p = self.repo / M.DOMAIN_READER
        self.put(M.DOMAIN_READER, p.read_text().replace('historical-pin', 'different-pin'))
        self.assertFalse(M.review(self.repo, self.base, self.commit())['original_producer_inputs_preserved'])

    def test_nonliteral_inventory_and_traversal_are_rejected(self):
        for expr in ('("../external",)', '(__import__("os").getcwd(),)', '("qualification//bad.py",)'):
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    M.Declarations(f'FILES = {expr}').paths('FILES')

    def test_missing_dependency_is_rejected(self):
        (self.repo / 'cryptogenesis/extra.py').unlink()
        with self.assertRaisesRegex(ValueError, 'missing or non-regular'):
            M.review(self.repo, self.base, self.commit())

    def test_exact_commit_required(self):
        with self.assertRaisesRegex(ValueError, 'exact full Git commit'):
            M.review(self.repo, self.base, 'HEAD')

    def test_missing_or_duplicate_declarations_are_rejected(self):
        for s in ('X = ()', 'FILES = ()\nFILES = ()', 'FILES = FILES'):
            with self.subTest(s=s), self.assertRaises(ValueError):
                M.Declarations(s).paths('FILES')


if __name__ == '__main__':
    main()
