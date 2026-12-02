from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cryptogenesis.sovereign_pq import LabError
from qualification import faest_bridge, faest_native_arm
from qualification.detached_bridge import DetachedSignatureBridge, MAX_MESSAGE_BYTES


class FAESTBridgeTests(unittest.TestCase):
    @staticmethod
    def bridge(sandbox):
        return DetachedSignatureBridge(
            sandbox, {}, program=(faest_bridge.SANDBOX_BINARY,),
            key_sizes=(faest_bridge.PUBLIC_KEY_BYTES, faest_bridge.SECRET_KEY_BYTES),
            signature_size=faest_bridge.SIGNATURE_BYTES, name="FAEST",
        )

    def test_malformed_input_never_reaches_the_native_api(self):
        sandbox = Mock()
        bridge = self.bridge(sandbox)
        self.assertFalse(bridge.verify(bytes(31), b"message", bytes(5170)))
        self.assertFalse(bridge.verify(bytes(32), b"message", bytes(5169)))
        self.assertFalse(bridge.verify(bytes(32), b"", bytes(5170)))
        with self.assertRaises(ValueError):
            bridge.sign(bytes(32), bytes(MAX_MESSAGE_BYTES + 1))
        sandbox.run.assert_not_called()

    def test_unknown_verdict_fails_closed_and_discards_the_operation_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            sandbox = Mock(workspace=Path(folder))
            sandbox.run.return_value = "unknown"
            with self.assertRaisesRegex(LabError, "verification decision"):
                self.bridge(sandbox).verify(bytes(32), b"message", bytes(5170))
            self.assertEqual(list(sandbox.workspace.iterdir()), [])

    def test_source_is_pinned_and_qualification_only(self):
        entry = faest_bridge._candidate()
        self.assertEqual(entry["parameter_set"], "FAEST-128f v3.0")
        self.assertEqual(entry["sha256"], "cd3d2228db4244a825e8931daf90c1ca6f795184339358f1b32c4f14fd64bc48")
        with patch.object(faest_bridge, "_open_bridges") as adapter:
            with self.assertRaisesRegex(LabError, "fresh keys"):
                faest_bridge.qualify(Path("unused"), samples=1)
            adapter.assert_not_called()

    @patch.object(faest_native_arm.platform, "system", return_value="Linux")
    @patch.object(faest_native_arm.platform, "machine", return_value="x86_64")
    @patch.object(faest_native_arm, "_fetch_one")
    def test_native_arm_gate_checks_host_before_acquisition(self, download, _machine, _system):
        with self.assertRaisesRegex(LabError, "requires Linux Arm64"):
            faest_native_arm.qualify(Path("faest.zip"), fetch=True)
        download.assert_not_called()
