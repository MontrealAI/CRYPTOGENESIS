import json
from ctypes.util import find_library
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import unittest

from qualification import monetary_proofs as proof


class MonetaryArithmeticTest(unittest.TestCase):
    def test_all_queries_and_positive_controls_are_required(self):
        for name, (_, queries) in proof.MODELS.items():
            answers = [value for _, value in queries]
            self.assertEqual(len(proof.query_vector(name,'\n'.join(answers))),7)
            for altered in (answers[:-1],answers + ['unsat'],['unsat'] * len(answers),['unknown'] + answers[1:]):
                with self.subTest(name=name, altered=altered):
                    with self.assertRaises(ValueError):
                        proof.query_vector(name,'\n'.join(altered))

    @unittest.skipUnless(which('z3') or find_library('z3'), 'Z3 solver required')
    def test_real_solver_and_cold_replay_reject_altered_archive(self):
        with TemporaryDirectory() as work:
            path = Path(work)/'result.json'
            original = proof.execute('auto')
            path.write_text(json.dumps(original),encoding='utf-8')
            self.assertEqual(proof.cold_verify(path,'auto')['models'],original['models'])
            original['models']['conservation.smt2']['checks'][4]['result'] = 'unsat'
            path.write_text(json.dumps(original),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'freshly solved'):
                proof.cold_verify(path,'auto')


if __name__ == '__main__':
    unittest.main()
