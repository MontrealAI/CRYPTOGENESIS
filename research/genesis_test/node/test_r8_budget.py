"""Offline sizing regressions. Does not start any service."""
import argparse
import unittest
from r8_budget import estimate


class Sizing(unittest.TestCase):
    def size(self, **changes):
        args = dict(readers=2, same_ip=1, retries=1, returns=1, scan=71762325,
                    peak=141, sync=1000, extra_a=100, extra_b=200, backup=300,
                    other=400, free_a=574102700, free_b=1148201400,
                    free_total=1259205638, no_paid_overflow=True, measured=True)
        return estimate(argparse.Namespace(**{**args, **changes}))

    def test_exact_fit_is_not_field_acceptance(self):
        result = self.size()
        self.assertTrue(result['arithmetic_fits'])
        self.assertFalse(result['field_pass'])
        self.assertEqual(result['body_after_loss'], 1148197200)
        self.assertEqual(result['sync_bytes'], 4000)
        self.assertEqual(result['required_a'], 574102700)
        self.assertEqual(result['required_b_after_loss'], 1148201400)
        self.assertEqual(result['aggregate_lower_bound'], 1259205638)
        self.assertEqual(self.size(retries=0)['body_after_loss'], 574098600)

    def test_one_byte_short(self):
        for changes in (dict(free_total=1259205637), dict(free_a=574102699),
                        dict(free_b=1148201399), dict(scan=71762326)):
            self.assertFalse(self.size(**changes)['arithmetic_fits'])

    def test_two_joins_can_exhaust_either_route_with_spare_pooled_bytes(self):
        case = dict(readers=1, returns=0, retries=0, scan=1000, sync=1000000, extra_b=100)
        for limit, route in ((dict(free_b=2100), 'B after A loss'), (dict(free_a=1100), 'A')):
            result = self.size(**case, **limit)
            self.assertFalse(result['arithmetic_fits'])
            self.assertEqual(result['over_budget'], [route])
        result = self.size(**case, free_a=2001100, free_b=2002100)
        self.assertTrue(result['arithmetic_fits'])
        self.assertEqual(result['sync_bytes'], 2000000)
        self.assertEqual(result['aggregate_lower_bound'], 57504619)

    def test_incomplete(self):
        for field in ('sync','backup','other','extra_a','extra_b','free_a','free_b',
                      'free_total','measured','no_paid_overflow'):
            self.assertIn(field, self.size(**{field:None})['missing'])

    def test_bursts(self):
        self.assertIn('shared IP requests/60s', self.size(same_ip=2)['over_budget'])
        self.assertIn('edge requests/60s', self.size(readers=4)['over_budget'])


if __name__ == '__main__':
    unittest.main()
