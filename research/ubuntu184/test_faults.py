import unittest
from faults import audit


def fixture():
    window = dict(from_ns=10,to_ns=30,eligible=dict.fromkeys('abcdefg',1),offline=list('abc'),threshold=5)
    return dict(mode='below',begin_ns=10,restore_ns=30,ready_ns=32,end_ns=100,power=[window],
                verified_finalities=[dict(id='old',offered_ns=2,final_ns=11),
                                     dict(id='new',offered_ns=34,final_ns=44)])


class Faults(unittest.TestCase):
    def test_new_outcome(self):
        self.assertEqual(audit(fixture())['first_new_final_ns'],14)
        self.assertEqual(audit(fixture())['missing_power'],['3/7'])

    def test_unsafe_progress(self):
        x=fixture()
        x['verified_finalities'][0]['offered_ns']=10
        with self.assertRaisesRegex(ValueError,'unsafe'):
            audit(x)

    def test_power_is_not_identity_count(self):
        x=fixture()
        x['power'][0].update(eligible=dict(a=4,b=1,c=1,d=1), offline=['a'])
        self.assertEqual(audit(x)['missing_power'],['4/7'])
        x['power'][0].update(offline=['c','d'])
        with self.assertRaisesRegex(ValueError,'quorum'):
            audit(x)

    def test_incomplete_or_old_work(self):
        for update in (dict(power=[]),dict(verified_finalities=fixture()['verified_finalities'][:1]),
                       dict(ready_ns=29)):
            with self.assertRaises(ValueError):
                audit(dict(fixture(),**update))

    def test_degraded_must_progress(self):
        x=fixture()
        x.update(mode='degraded')
        x['power'][0].update(offline=['a'])
        with self.assertRaisesRegex(ValueError,'degraded'):
            audit(x)
        x['verified_finalities'][0]['offered_ns']=10
        self.assertEqual(audit(x)['new_work_finalized_during_fault'],1)
