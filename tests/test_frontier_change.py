"""Public-body retention, discrimination and restart across a source publication change."""

from pathlib import Path
import tempfile
import unittest

from cryptogenesis import continuum, source_monitor
from cryptogenesis.frontier_change import project
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import retained, sha256


class RetainedPublicBodies(unittest.TestCase):
    def test_archived_bodies_recompute_content_and_resume_after_a_missing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            obs, out = Path(temp) / "observer", Path(temp) / "research"
            url = PUBLIC_SOURCES["nist_pq_signatures_round_3"]

            def poll(payload):
                def fetch(target):
                    if target != url:
                        return {"status": "unavailable", "error": "controlled unavailable"}
                    return {"status": "observed", "sha256": sha256(payload), "bytes": len(payload), "_payload": payload}
                return source_monitor.poll(obs, fetch=fetch)

            old = b"<p>Signature parameters</p>"
            new = b"<p>Signature parameters and verification</p>"
            poll(old)
            continuum.advance(obs, out)
            poll(new)
            old_path = obs / "source-bodies" / (sha256(old) + ".bin")
            old_path.unlink()
            with self.assertRaisesRegex(ValueError, "retained public source body is missing"):
                continuum.advance(obs, out)
            old_path.write_bytes(b"x" * len(old))
            with self.assertRaisesRegex(ValueError, "differs"):
                continuum.advance(obs, out)
            old_path.write_bytes(old)
            run = continuum.advance(obs, out)
            cycle = continuum.show_cycle(out, run["new_cycle"])
            source = cycle["source_experiment"]["sources"]["nist_pq_signatures_round_3"]
            self.assertEqual(source["changed_term_counts"], {"verification": [0, 1]})
            self.assertTrue(source["lexical_sequence_changed"])
            self.assertEqual(source["binding_decisions"], ["consistent", "consistent", "inconsistent", "inconsistent"])
            self.assertEqual(retained(out / "source-programs", source["binding_program"])["method"], "exact")
            self.assertEqual(continuum.advance(obs, out)["status"], "idle")

    def test_change_in_link_only_is_outside_the_word_projection(self):
        a = b'<a href="x">ML-DSA</a><script>parameters</script>'
        b = b'<a href="y">ML-DSA</a><style>irrelevant</style>'
        self.assertEqual(project(a, "nist_fips_204"), project(b, "nist_fips_204"))
        self.assertNotEqual(sha256(a), sha256(b))

    def test_invalid_payload_leaves_cursor_unadvanced(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            with self.assertRaisesRegex(ValueError, "declared size or digest"):
                source_monitor.poll(state, fetch=lambda _: {"status": "observed", "bytes": 1,
                                                            "sha256": "0" * 64, "_payload": b"a"})
            self.assertFalse((state / "cursor.json").exists())
