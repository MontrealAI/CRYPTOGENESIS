from copy import deepcopy
from unittest import TestCase
from qualification import storage_bounds
from sovereign_compute import cyclic_storage


class CyclicStorageTests(TestCase):
    def test_wrap_empty_and_distinct_infeasibility(self):
        cases=storage_bounds.certify()['cases']
        self.assertEqual([r['status'] for r in cases],['feasible','feasible','insufficient-discharge-power','insufficient-cyclic-energy'])
        self.assertEqual(cases[0]['capacity_deci_watt_minutes'],9600)

    def test_rejects_altered_balance_fractional_or_absent_endpoints(self):
        readings=[150]*8+[70]*80+[150]*8;limits=(6,2,4);result=cyclic_storage.size(readings,*limits)
        for field,value in [('state_deci_watt_minutes',-1),('grid_charge_ninth_watt_minutes',0.5),('load_discharge_watt_minutes',False)]:
            altered=deepcopy(result);altered[field][0]=value
            with self.subTest(field=field), self.assertRaises(ValueError): cyclic_storage.verify_dispatch(readings,limits,altered)
        with self.assertRaises(ValueError): cyclic_storage.size(readings[:-1],*limits)
