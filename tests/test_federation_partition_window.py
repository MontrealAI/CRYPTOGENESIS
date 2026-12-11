from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification.federation_partition_window import PartitionWindow


class FederationPartitionWindowTests(TestCase):
    def setUp(self):
        self.cut = {
            "checkpoints": [{"height": 2}, {"height": 2}],
            "conservation": {"in_transit": 17, "application_escrow": 0,
                             "entitlements": {"pending": 1, "claimed": 0, "cancelled": 0,
                                              "settled": 0, "refunded": 0}},
        }
        self.observation = {"start_ns": 1, "end_ns": 20, "retained_ns": [[5, 10], [9, 12]]}

    def test_every_domain_must_fit_the_same_window(self):
        outside = deepcopy(self.observation)
        outside["retained_ns"][1][1] = 20
        with self.assertRaisesRegex(ValueError, "common partition window"):
            PartitionWindow(outside, self.cut, 2)
        incomplete = deepcopy(self.observation)
        incomplete["retained_ns"][1].pop()
        with self.assertRaisesRegex(ValueError, "common partition window"):
            PartitionWindow(incomplete, self.cut, 2)

    def test_enrollment_alone_never_counts_as_a_duty(self):
        audit = PartitionWindow(self.observation, self.cut, 2)
        policy = {"keys": dict.fromkeys(PQ_ONLY_ALGORITHMS, "YQ==")}
        bundle = dict.fromkeys(PQ_ONLY_ALGORITHMS, "test")
        for slot in range(2):
            parent = SimpleNamespace(height=0, chain_id=str(slot), tip="genesis",
                                     _state={"validators": {"seat-a": policy, "seat-b": policy}, "epoch": 0})
            for height, intent in enumerate([{"kind": "transfer"},
                                             {"kind": "compute", "payload": {"action": "job_settle"}}]):
                parent.height = height
                seal = {"native_block": {"certificate": {"seat-a": bundle},
                                         "body": {"transactions": [{"body": intent}]}}}
                audit.observe(slot, parent, seal, "test-block")
        result = audit.report()
        self.assertEqual(result["distinct_duty_performers"], 2)
        self.assertFalse(result["all_rostered_performed"])
        self.assertEqual([len(row["eligible"]) for row in result["domains"]], [2, 2])
