"""The full predeclared schedule and simultaneous roster must survive replay."""
from copy import deepcopy
from unittest import TestCase

from scripts.scale_test.window_checks import check_schedule


class WindowTests(TestCase):
    def setUp(self):
        roles = ["a", "b"]
        draws = [{"epoch": n, "height": h, "outgoing": old, "incoming": new, "tip": str(h)}
                 for n, h, old, new in [(1, 2, roles, ["a"]), (2, 5, ["a"], ["b"]),
                                        (3, 10, ["b"], ["a"]), (4, 12, ["a"], ["b"])]]
        self.plan = dict(eligible=roles, chain_id="test", missing=[], generated_at_ms=1,
                         last_epoch=4, disjoint=True, disjoint_required=True, rotations=deepcopy(draws))
        self.window = dict(start_after_height=8, end_height=12, start_utc_ms=2, end_utc_ms=12,
                           selection_epoch_limit=4, last_selection_epoch=4, scheduled=roles, performed=roles,
                           common_synchronized=roles)
        self.audit = dict(checkpoint={"height": 15, "chain_id": "test"}, verified_elections=draws,
                          handoff=dict(height=5, disjoint=True), observed_heights=[9, 10, 11, 12],
                          counts=dict(scheduled_duties=4, performed_duties=4), certified_duty_heights=4)
        self.rows = [dict(height=h, tip=str(h), runtimes={
            role: {"pid": i + 1, "active": role == active} for i, role in enumerate(roles)})
                     for h, active in [(9, "b"), (10, "a"), (11, "a"), (12, "b")]]

    def valid(self):
        return check_schedule(self.plan, self.window, self.audit, self.rows, 2, 4)

    def test_complete(self):
        self.assertTrue(self.valid())

    def test_shorter_window_with_full_coverage(self):
        self.window["last_selection_epoch"] = 3
        self.assertFalse(self.valid())

    def test_missing_observation(self):
        self.audit["observed_heights"].pop(1)
        self.assertFalse(self.valid())

    def test_changed_participant(self):
        self.rows[-1]["runtimes"]["a"]["pid"] = 3
        self.assertFalse(self.valid())

    def test_wrong_roster(self):
        self.rows[0]["runtimes"]["a"]["active"] = True
        self.assertFalse(self.valid())

    def test_forecast_divergence(self):
        self.plan["rotations"][2]["tip"] = "other"
        self.assertFalse(self.valid())

    def test_overlap_at_cutover(self):
        self.plan["disjoint"] = self.audit["handoff"]["disjoint"] = False
        self.assertFalse(self.valid())
