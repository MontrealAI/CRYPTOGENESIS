import unittest
from ladder import matrix, duty_counts, outcome_counts, NS


class Controls(unittest.TestCase):
    def setUp(self):
        self.a = [[f'v{i}', f'd{i}'] for i in range(7)]
        self.online = {f'v{i}': [0, 100] for i in range(7)}
        self.o = [['a', 0], ['b', NS], ['c', 2*NS]]
        self.r = [['a', NS//2], ['b', NS+NS//2], ['c', 2*NS+NS//2]]

    def duty(self, p=None, i=None, online=None):
        return duty_counts(7, [10,90], self.a, self.a if p is None else p,
                           self.a if i is None else i, self.online if online is None else online)

    def outcomes(self, r=None):
        return outcome_counts(self.o, self.r if r is None else r, 0, 3*NS, NS, 2*NS, [NS,2*NS,3*NS])

    def test_matrix(self):
        m = matrix()
        self.assertEqual(len(m), 25)
        self.assertEqual(sum(x['mode']=='matched' for x in m),20)
        self.assertTrue(all(x['status']=='HOLD_UNMEASURED' for x in m))
        for x in m:
            self.assertEqual(x['run_order'][0],x['run_order'][2])
            self.assertEqual(x['run_order'][0],x['run_order'][1][::-1])

    def test_full_performance_not_full_inclusion(self):
        x = self.duty(i=self.a[:5])
        self.assertTrue(x['coverage_complete'])
        self.assertEqual((x['performed'],x['included'],x['missed']),(7,5,0))

    def test_registered_only_not_counted(self):
        self.assertFalse(self.duty(p=self.a[:6],i=self.a[:5])['coverage_complete'])

    def test_missing_online(self):
        with self.assertRaises(ValueError):
            self.duty(online={**self.online,'v6':[11,100]})

    def test_duplicate_duty(self):
        with self.assertRaises(ValueError):
            self.duty(p=self.a+self.a[:1])

    def test_unperformed_inclusion(self):
        with self.assertRaises(ValueError):
            self.duty(p=self.a[:6])

    def test_timely(self):
        x = self.outcomes()
        self.assertEqual(x['timely'],3)
        self.assertEqual(x['on_time_per_second'],1)
        self.assertTrue(x['arithmetic_pass'])

    def test_late_drain_not_timely(self):
        x = self.outcomes(self.r[:2]+[['c',4*NS]])
        self.assertEqual((x['timely'],x['late'],x['drained']),(2,1,1))
        self.assertFalse(x['arithmetic_pass'])

    def test_deadline_valid_drain_separate(self):
        x = self.outcomes(self.r[:2]+[['c',3*NS]])
        self.assertEqual(x['timely'],3)
        # A later observation than the window can be timely if deadline allows.
        x = outcome_counts(self.o,self.r[:2]+[['c',3*NS+NS//2]],0,3*NS,2*NS,2*NS,[NS,2*NS,3*NS])
        self.assertEqual((x['timely'],x['timely_in_window'],x['timely_in_drain'],x['late']),(3,2,1,0))

    def test_missing(self):
        self.assertEqual(self.outcomes(self.r[:2])['missing'],1)

    def test_duplicate_payment(self):
        with self.assertRaises(ValueError):
            self.outcomes(self.r+self.r[:1])

    def test_unknown_payment(self):
        with self.assertRaises(ValueError):
            self.outcomes(self.r+[['z',NS]])

    def test_premature_payment(self):
        with self.assertRaises(ValueError):
            self.outcomes(self.r[:2]+[['c',NS]])

if __name__ == '__main__':
    unittest.main()
