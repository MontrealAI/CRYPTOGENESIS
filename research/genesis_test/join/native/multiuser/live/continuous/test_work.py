"""Admission boundaries for the opt-in private continuity exercise."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'restart'))
from room_trial import validate_parent
from work_trial import ROLES,JOB


class TrialBoundary(unittest.TestCase):
    def setUp(self):
        self.job={r:'guest-'+r for r in ROLES}
        self.job.update(status='open',escrow=40)
        self.saved=dict(root='A',states=[dict(stages=['compute'])])
        self.chain=NS(height=6,state={'compute':{'jobs':{JOB:self.job}}})

    def test_only_correct_parent(self):
        self.assertEqual(validate_parent(self.saved,'A',self.chain),self.job)
        for wrong in [None,'','B']:
            with self.assertRaises(ValueError):
                validate_parent(self.saved,wrong,self.chain)

    def test_only_open_escrow(self):
        for delta in [dict(status='settled'),dict(escrow=0),dict(worker='alice')]:
            with self.subTest(delta=delta):
                self.chain.state['compute']['jobs'][JOB]=dict(self.job,**delta)
                with self.assertRaises(ValueError):
                    validate_parent(self.saved,'A',self.chain)

    def test_no_second_admission(self):
        self.saved['states'][-1]['stages'].append('commerce')
        with self.assertRaises(ValueError):
            validate_parent(self.saved,'A',self.chain)
