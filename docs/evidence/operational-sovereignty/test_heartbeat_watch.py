"""Check stale, cross-boot and terminal-replay watchdog dispositions."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from heartbeat_watch import observe


class Watch(TestCase):
    def test_fresh_and_stale_polling_have_distinct_dispositions(self):
        with TemporaryDirectory() as cell:
            path = Path(cell) / "HEALTH.json"
            now = 700 * 10**9
            path.write_text(json.dumps({"status": "PREWARMING_VALIDATORS", "monotonic_ns": 200 * 10**9}))
            self.assertEqual(observe(path, "boot", now, "boot"), ("FRESH_PREWARMING_VALIDATORS", 500))
            path.write_text(json.dumps({"status": "WAITING_ORIGINAL_DEADLINE", "monotonic_ns": 200 * 10**9}))
            self.assertEqual(observe(path, "boot", now, "boot"), ("HEARTBEAT_STALE", 500))

    def test_wrong_boot_missing_heartbeat_and_replay_are_distinct(self):
        with TemporaryDirectory() as cell:
            path = Path(cell) / "HEALTH.json"
            now = 7 * 10**9
            self.assertEqual(observe(path, "original", now, "new"), ("ORIGINAL_BOOT_UNAVAILABLE", None))
            self.assertEqual(observe(path, "original", now, "original"), ("HEARTBEAT_UNAVAILABLE", None))
            path.write_text(json.dumps({"status": "CERTIFICATE_RETAINED_REPLAY_REQUIRED", "monotonic_ns": 6 * 10**9}))
            self.assertEqual(observe(path, "original", now, "original"),
                             ("CERTIFICATE_REPORTED_AWAITING_KEYLESS_REPLAY", 1))


if __name__ == "__main__":
    main()
