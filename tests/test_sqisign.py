from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis.sovereign_pq import LabError, extract_pinned_archive
from qualification import sqisign, sqisign_bridge


class SQIsignAdapterTests(unittest.TestCase):
    def test_platform_source_selection_keeps_the_same_vector_pin(self):
        x86 = sqisign.source_lock("broadwell")
        arm = sqisign.source_lock("arm64")
        self.assertEqual(x86["sha256"], arm["sha256"])
        self.assertEqual(x86["kat_sha256"], arm["kat_sha256"])
        self.assertTrue(x86["optimized"].endswith("/broadwell"))
        self.assertTrue(arm["optimized"].endswith("/arm64"))
        with self.assertRaisesRegex(LabError, "unrecognized"):
            sqisign.source_lock("unknown")

    def test_modified_archive_fails_digest_before_any_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "candidate.zip"
            source.write_bytes(b"deliberately mismatched research fixture")
            workspace = root / "workspace"
            workspace.mkdir()
            with self.assertRaisesRegex(LabError, "SHA-256"):
                extract_pinned_archive(source, sqisign.source_lock("broadwell"), workspace)
            self.assertFalse((workspace / "SQIsign").exists())

    def test_altered_cached_archive_never_triggers_download(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(sqisign, "_download") as download:
            source = Path(temporary) / "sqisign.zip"
            source.write_bytes(b"unexpected bytes")
            with self.assertRaisesRegex(LabError, "archive bytes do not match"):
                sqisign.fetch_archive(source)
            download.assert_not_called()

    def test_complete_kat_record_count_alone_cannot_satisfy_vector_pin(self):
        with tempfile.TemporaryDirectory() as temporary:
            vector = Path(temporary) / sqisign.KAT_NAME
            vector.write_bytes(b"".join(f"count = {index}\n".encode() for index in range(100)))
            with self.assertRaisesRegex(LabError, "pinned NIST submission"):
                sqisign._check_kat(vector)

    def test_cross_build_fixture_refuses_a_redirected_sandbox_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "source").mkdir()
            (root / "receiver").mkdir()
            lookalike = root / "spare.pk"
            lookalike.write_bytes(bytes(83))
            (root / "source" / "sample.pk").symlink_to(lookalike)
            with self.assertRaisesRegex(LabError, "redirected"):
                sqisign._transfer_public_transcript(root, "source", "receiver")
            self.assertFalse((root / "receiver" / "peer.pk").exists())

    def test_detached_bridge_rejects_bad_sizes_before_opening_a_process(self):
        bridge = sqisign_bridge.SQIsignBridge(None, {})
        public = bytes(sqisign_bridge.PUBLIC_KEY_BYTES)
        secret = bytes(sqisign_bridge.SECRET_KEY_BYTES)
        signature = bytes(sqisign_bridge.SIGNATURE_BYTES)
        with patch.object(bridge, "_operation") as operation:
            self.assertFalse(bridge.verify(public[1:], b"test", signature))
            self.assertFalse(bridge.verify(public, b"test", signature[1:]))
            self.assertFalse(bridge.verify(public, b"", signature))
            with self.assertRaisesRegex(ValueError, "bounded"):
                bridge.sign(secret, bytes(sqisign_bridge.MAX_MESSAGE_BYTES + 1))
            operation.assert_not_called()
