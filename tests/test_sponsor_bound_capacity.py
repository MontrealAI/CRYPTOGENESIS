from unittest import TestCase

from cryptogenesis import application_storage, state_pages
from cryptogenesis.codec import digest
from qualification import sponsor_bound_capacity as campaign
from qualification.sponsor_bound_capacity_index import distribution
from sovereign_compute import frontier_capture as capture


class SponsorBoundCapacity(TestCase):
    def test_native_sponsors_have_distinct_entitlements_and_a_funded_renewal(self):
        a = campaign.charter(digest("capacity-test", 1), "e"*40, 257)["agreements"]
        self.assertEqual(len({capture.job_id(row) for row in a}), 258)
        self.assertEqual(len({row["milestone"] for row in a[:4]}), 1)
        self.assertEqual(len({capture.entitlement_id(row) for row in a[:4]}), 4)
        self.assertEqual(a[16]["dependencies"], [capture.entitlement_id(a[0])])
        self.assertEqual(capture.job_id({**a[0], "amount": 77}), capture.job_id(a[0]))
        self.assertNotEqual(capture.agreement_id({**a[0], "amount": 77}), capture.agreement_id(a[0]))

    def test_workload_closes_every_principal_and_keeps_ordinary_sponsors_separate(self):
        events = list(campaign.schedule(257))
        for phase, count in (("commission",257), ("settle",2), ("cancel",255), ("grow",2), ("archive",1)):
            self.assertEqual(sum(name==phase for name, _ in events), count)
        self.assertLess(events.index(("archive",None)), events.index(("commission",16)))
        self.assertLess(events.index(("grow",(2,17))), events.index(("commission",16)))

    def test_job_reservation_has_independent_byte_and_page_dimensions(self):
        def fits(jobs, pages, capacity):
            state_pages._usage({"grants": 0, "contracts": 0, "jobs": jobs}, campaign.reservation(pages, capacity))
        fits(16,1,17)
        with self.assertRaisesRegex(ValueError, "signed genesis limits"):
            fits(17,1,17)
        fits(17,2,17)
        with self.assertRaisesRegex(ValueError, "signed genesis limits"):
            fits(18,2,17)
        fits(257,17,257)
        with self.assertRaisesRegex(ValueError, "signed genesis limits"):
            fits(258,17,257)
        with self.assertRaisesRegex(ValueError, "qualification envelope"):
            state_pages.validate_storage(campaign.reservation(application_storage.MAX_PAGES+1, 257))

    def test_fixed_reservation_workload_and_measured_quantiles(self):
        for value in (32, 258, True):
            with self.assertRaises(ValueError):
                list(campaign.schedule(value))
        self.assertEqual(distribution([4, 1, 2, 3]), {"n":4,"min":1,"median":2,"p95":4,"max":4,"sum":10})
