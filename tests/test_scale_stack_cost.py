from unittest import TestCase

from scripts.scale_test.stack_cost import split


class CostTests(TestCase):
    def setUp(self):
        self.live = [{"height": 8, "runtimes": {"seat": {"pid": 5}}}]
        self.window = dict(start_utc_ms=1, end_utc_ms=4, start_after_height=7, end_height=8,
                           common_synchronized=["seat"])
        self.frames = [dict(observed_at_ms=i, loopback=dict(rx_bytes=7*i), processes=[
            dict(pid=pid, pss_kib=pss, disk_io=dict(write_bytes=i*pid), cpu_seconds_to_date=i,
                 start_ticks=pid) for pid, pss in zip((5, 7), rss)])
            for i, rss in enumerate([(12, 3), (6, 8), (10, 5)], 1)]

    def test_coincident_peak_and_counters(self):
        result = split(self.frames, self.live, self.window)
        self.assertEqual(result["operators"]["pss_kib_at_combined_peak"], 12)
        self.assertEqual(result["driver_and_launcher"]["pss_kib_at_combined_peak"], 3)
        self.assertEqual(result["operators"]["sampled_write_bytes"], 10)
        self.assertEqual(result["loopback_rx_bytes"], 14)

    def test_process_reuse(self):
        self.frames[-1]["processes"][0]["start_ticks"] += 1
        with self.assertRaises(ValueError):
            split(self.frames, self.live, self.window)

    def test_incomplete(self):
        self.frames[1]["processes"].pop()
        with self.assertRaises(ValueError):
            split(self.frames, self.live, self.window)
