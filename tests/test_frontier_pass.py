"""Exercise portable observer-to-worker isolation and idempotent backlog recovery."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis import continuum, source_monitor
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import sha256
from qualification.frontier_pass import run


class PortablePass(unittest.TestCase):
    def test_invalid_port_or_absent_history(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "previously observed"):
                run(Path(folder), worker_only=True)
            for port in (0, 65536, True):
                with self.assertRaisesRegex(ValueError, "CONNECT"):
                    run(Path(folder), port)

    def test_pass_drains_restored_observations_through_worker_role(self):
        def worker(role, app, journal, port):
            self.assertEqual(role, "worker")
            self.assertIsNone(port)
            self.assertTrue((app / "run-continuum.py").is_file())
            return {"result": continuum.advance(journal / "observer", journal / "worker")}

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            def poll(payload):
                def fetch(url):
                    if url != PUBLIC_SOURCES["nist_pq_signatures_round_3"]:
                        return {"status": "unavailable", "error": "controlled unavailability"}
                    return {"status": "observed", "sha256": sha256(payload), "bytes": len(payload), "_payload": payload}
                return source_monitor.poll(state / "observer", fetch=fetch)
            poll(b"parameter one")
            final = poll(b"parameter two")
            cursor = (state / "observer" / "cursor.json").read_bytes()
            with patch("qualification.frontier_pass.isolated", side_effect=worker):
                result = run(state, worker_only=True)
                idle = run(state, worker_only=True)
            self.assertIsNone(result["observer"])
            step, = result["worker"]
            self.assertEqual(step["result"]["status"], "dispatched")
            self.assertEqual(step["result"]["completed_observation"], final["observation"])
            self.assertEqual(cursor, (state / "observer" / "cursor.json").read_bytes())
            self.assertEqual(idle["worker"][0]["result"]["status"], "idle")
