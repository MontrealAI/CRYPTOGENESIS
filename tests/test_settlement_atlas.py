import json
import unittest

from qualification.superiority import settlement_atlas as atlas


class SettlementAtlasTests(unittest.TestCase):
    def test_three_shared_wire_policies_and_ack_spill(self):
        self.assertEqual(atlas.dispatch(4, 4, 120, 32, 16, "request-first"), (3, 1))
        self.assertEqual(atlas.dispatch(4, 4, 120, 32, 16, "ack-first"), (1, 4))
        self.assertEqual(atlas.dispatch(4, 4, 120, 32, 16, "reserve-ack-third"), (2, 3))
        self.assertEqual(atlas.dispatch(0, 12, 120, 32, 16, "reserve-ack-third"), (0, 7))
        self.assertEqual(atlas.dispatch(8, 0, 120, 32, 16, "reserve-ack-third"), (3, 0))

    def test_two_way_delivery_never_spends_before_its_modelled_phase(self):
        plan = json.loads(atlas.PLAN.read_bytes())
        profile = plan["resource_profiles"]["steady-assumed"]
        reports = [atlas.simulate(1000, 80, 10, profile, ticks, plan["physical_bytes"], "ack-first", 273)
                   for ticks in (1, 2, 3)]
        self.assertGreater(reports[0]["pending"], 0)
        self.assertEqual([x["remote_effects"] > 0 for x in reports], [False, True, True])
        self.assertEqual([x["remote_acknowledged"] > 0 for x in reports], [False, False, True])
        for ticks, row in enumerate(reports, 1):
            atlas.audit(row, 1000, 80, 10, profile, ticks, 273)

    def test_zero_cross_region_closed_form_at_arbitrary_population_precision(self):
        plan = json.loads(atlas.PLAN.read_bytes())
        profile = plan["resource_profiles"]["steady-assumed"] | {"remote_basis_points": 0}
        result = atlas.simulate(10**20, 99, 1000, profile, 3, plan["physical_bytes"], "reserve-ack-third", 273)
        self.assertEqual(result["local_done"], result["offered"])
        self.assertEqual(result["remote_admitted"], 0)
        self.assertEqual(result["connected_wire_budget_bytes"] > 0, True)
        self.assertEqual(result["request_bytes"] + result["ack_bytes"], 0)
