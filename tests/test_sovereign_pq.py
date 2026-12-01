import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis.crypto import SUPPORTED_ALGORITHMS
from cryptogenesis.sovereign_pq import (
    DockerSandbox, LabError, extract_pinned_archive, lab_output, load_lock, observations,
)


class SovereignPQTests(unittest.TestCase):
    def test_round_three_candidates_are_pinned_and_outside_live_registry(self):
        candidates = load_lock()
        self.assertEqual([candidate["id"] for candidate in candidates], ["faest", "sdith"])
        for candidate in candidates:
            self.assertRegex(candidate["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(candidate["kat_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(candidate["url"].startswith("https://csrc.nist.gov/"))
            self.assertFalse(any(candidate["id"] in name for name in SUPPORTED_ALGORITHMS))

    def test_pinned_archive_and_vector_hashes_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "submission.zip"
            kat = b"count = 0\n"
            with ZipFile(source, "w") as fake_submission:
                fake_submission.writestr("reference/example.c", b"int placeholder;")
                fake_submission.writestr("optimized/example.c", b"int placeholder;")
                fake_submission.writestr("kat.rsp", kat)
            candidate = {"id": "test", "archive": "local.zip", "reference": "reference",
                         "optimized": "optimized", "kat": "kat.rsp", "sha256": "0" * 64,
                         "kat_sha256": hashlib.sha256(kat).hexdigest()}
            workspace = root / "workspace"
            workspace.mkdir()
            with self.assertRaisesRegex(LabError, "does not match the source lock"):
                extract_pinned_archive(source, candidate, workspace)
            self.assertFalse((workspace / "reference").exists())
            candidate["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(extract_pinned_archive(source, candidate, workspace).read_bytes(), kat)

    def test_timings_have_exact_sample_count(self):
        captured = "32 5170 384\n25 100 175\n75 300 225\n"
        record = observations(captured, 2)
        self.assertEqual(record["median_ns"], {"keygen": 50, "sign": 200, "verify": 200})
        with self.assertRaises(LabError):
            observations(captured, 3)

    def test_host_only_accepts_bounded_regular_lab_results(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory).resolve()
            (workspace / "result").write_bytes(b"public vector")
            self.assertEqual(lab_output(workspace, "result").read_bytes(), b"public vector")
            (workspace / "redirected").symlink_to(workspace / "result")
            (workspace / "subdirectory").mkdir()
            with self.assertRaisesRegex(LabError, "redirected"):
                lab_output(workspace, "redirected")
            with self.assertRaisesRegex(LabError, "bounded regular file"):
                lab_output(workspace, "subdirectory")

    @patch("cryptogenesis.sovereign_pq.os.getuid", return_value=1000)
    @patch("cryptogenesis.sovereign_pq.os.getgid", return_value=1001)
    @patch("cryptogenesis.sovereign_pq._capture")
    def test_docker_uses_one_public_mount_and_removes_timed_out_container(self, capture, _gid, _uid):
        image = "sha256:" + "a" * 64
        workspace = Path("/tmp/public-lab-test")
        capture.side_effect = ["container-id", subprocess.TimeoutExpired("probe", 1), "removed"]
        with self.assertRaisesRegex(LabError, "immutable local Docker image ID"):
            DockerSandbox(workspace, "python:latest")
        with self.assertRaises(subprocess.TimeoutExpired):
            DockerSandbox(workspace, image).run("candidate", ["probe"], timeout=1)
        create, start, remove = [call.args[0] for call in capture.call_args_list]
        self.assertEqual(create[:3], ["docker", "create", "--name"])
        for argument in ("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
                         "--user=1000:1001", "--security-opt=no-new-privileges", "--pids-limit=128"):
            self.assertIn(argument, create)
        self.assertEqual(create.count("--mount"), 1)
        self.assertEqual(create[create.index("--mount") + 1],
                         "type=bind,src=/tmp/public-lab-test,dst=/lab,bind-propagation=rprivate")
        self.assertNotIn("seccomp=unconfined", " ".join(create))
        self.assertEqual(create[-4:], [image, "-I", "/opt/sovereign-pq/entry.py", "probe"])
        self.assertEqual(start, ["docker", "start", "--attach", create[3]])
        self.assertEqual(remove, ["docker", "rm", "--force", create[3]])
        self.assertLessEqual(capture.call_args_list[1].kwargs["timeout"], 1)

    @patch("cryptogenesis.sovereign_pq.os.getuid", return_value=0)
    def test_docker_rejects_root_worker(self, _uid):
        with self.assertRaisesRegex(LabError, "nonroot user"):
            DockerSandbox(Path("/tmp/public-lab-test"), "sha256:" + "a" * 64)

    @patch("cryptogenesis.sovereign_pq.os.getuid", return_value=1000)
    @patch("cryptogenesis.sovereign_pq.os.getgid", return_value=1001)
    @patch("cryptogenesis.sovereign_pq._capture", side_effect=["container", "valid", "removed"])
    def test_docker_separates_the_read_only_executable_from_operation_files(self, capture, _gid, _uid):
        sandbox = DockerSandbox(Path("/tmp/reserve-runtime"), "sha256:" + "a" * 64,
                                toolchain_bindings=((Path("/tmp/reserve-build/bridge"), "/bridge"),))
        self.assertEqual(sandbox.run(".", ["/bridge", "verify"]), "valid")
        command = capture.call_args_list[0].args[0]
        self.assertIn("type=bind,src=/tmp/reserve-runtime,dst=/lab,bind-propagation=rprivate", command)
        self.assertIn("type=bind,src=/tmp/reserve-build/bridge,dst=/bridge,readonly,bind-propagation=rprivate", command)
