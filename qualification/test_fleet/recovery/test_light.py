"""Isolated Linux tests for the LIGHT host controller. All Docker operations are stand-ins."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import light as cli


class Lifecycle(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
        self.addCleanup(os.close, self.fd)
        self.enterContext(patch.multiple(cli, HOME=root, STOP=root/"STOP", RECORD=root/"public.json"))
        self.enterContext(patch.dict(os.environ, {"DOCKER_HOST": "unix:///test-only", "DOCKER_CONTEXT": ""}))
        self.stage = self.enterContext(patch.object(cli, "stage", side_effect=lambda *a: ["compose"]))
        self.docker = self.enterContext(patch.object(cli, "docker", side_effect=self.engine))
        self.before = None
        self.actions = []
        self.proofs = []

    def engine(self, *args, data=b"", **kwargs):
        if args[0] == "ps":
            self.assertIn("label=com.docker.compose.project="+cli.PROJECT, args)
            self.assertIn("label=com.docker.compose.service=drill", args)
            return b""
        if args[0] == "image":
            return b"sha256:fixture"
        self.assertEqual(args[0], "compose")
        tag = json.loads(Path(args[2]).read_bytes())["services"]["drill"]["image"]
        self.assertRegex(tag, cli.PROJECT+"-drill(:[a-f0-9]{32})?$")
        action = "build" if "build" in args else args[-1]
        self.actions.append((action, tag))
        if self.before:
            self.before(action)
        if action == "build":
            return
        if action == "status":
            return sha256(data).hexdigest().encode()+b"\n"
        if action == "recover":
            self.assertEqual(data, self.proofs[-1])
        proof = json.dumps({"fixture": len(self.proofs)}).encode()
        self.proofs.append(proof)
        return proof+b"\n"

    def operate(self, action="launch"):
        return cli.operate(action, "c"*40, "b"*40, self.fd)

    def test_failed_build_or_worker_retains_stop_image_and_transcript(self):
        initial = self.operate()
        retained = cli.RECORD.read_bytes()
        cli.STOP.touch()  # Legacy marker.
        for when in ("build", "launch", "status"):
            def fail(action):
                if when == action:
                    raise subprocess.CalledProcessError(1, action)
            self.before = fail
            with self.subTest(when=when), self.assertRaises(subprocess.CalledProcessError):
                self.operate()
            self.assertEqual(cli.stop_token(), b"")
            self.assertEqual(cli.RECORD.read_bytes(), retained)
            self.assertNotEqual(self.actions[-1][1], initial["tag"])
        self.before = None
        self.assertEqual(self.operate("status"), initial)
        with self.assertRaisesRegex(ValueError, "STOP"):
            self.operate("recover")
        self.operate()
        self.assertFalse(cli.STOP.exists())
        self.assertEqual(self.operate("recover")["previous"], sha256(self.proofs[-2]).hexdigest())

    def test_new_stop_during_rearm_is_never_erased(self):
        for when in ("build", "launch", "status"):
            cli.STOP.write_bytes(b"prior")
            def intervene(action):
                if action == when:
                    with cli.control():
                        cli.write(cli.STOP, b"current", self.fd)
            self.before = intervene
            with self.subTest(when=when), self.assertRaisesRegex(ValueError, "STOP"):
                self.operate()
            self.assertEqual(cli.stop_token(), b"current")
            self.assertFalse(cli.RECORD.exists())

    def test_stop_durable_even_if_docker_unavailable(self):
        with patch.object(cli, "local_engine", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                cli.stop(self.fd)
        self.assertIsNotNone(cli.stop_token())
        with self.assertRaisesRegex(ValueError, "STOP"):
            self.operate("recover")
        self.docker.assert_not_called()

    def test_disappearing_or_surviving_worker(self):
        for survivor in ([], [b"worker"]):
            with self.subTest(survivor=survivor), patch.object(cli, "containers",
                    side_effect=[[b"worker"], survivor, []]):
                self.docker.side_effect = subprocess.CalledProcessError(1, "rm")
                if survivor:
                    with self.assertRaises(subprocess.CalledProcessError):
                        cli.stop(self.fd)
                else:
                    cli.stop(self.fd)
                self.assertEqual(self.docker.call_args.args, ("rm", "-f", b"worker"))
                self.assertIsNotNone(cli.stop_token())

    def test_existing_worker_and_invalid_new_proof_are_refused(self):
        with patch.object(cli, "containers", return_value=[b"worker"]):
            with self.assertRaisesRegex(ValueError, "worker present"):
                self.operate()
            self.stage.assert_not_called()
        def bad_checksum(*args, **opts):
            return b"wrong" if args[-1] == "status" else self.engine(*args, **opts)
        self.docker.side_effect = bad_checksum
        with self.assertRaisesRegex(ValueError, "transcript"):
            self.operate()
        self.assertFalse(cli.RECORD.exists())

    def test_recovery_rejects_dangling_stop_and_changed_image(self):
        self.operate()
        cli.STOP.symlink_to("gone")
        with self.assertRaisesRegex(ValueError, "STOP"):
            self.operate("recover")
        self.assertTrue(cli.STOP.is_symlink())
        cli.STOP.unlink()
        record = json.loads(cli.RECORD.read_bytes())
        record["image"] = "old"
        cli.RECORD.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "image changed"):
            self.operate("recover")


if __name__ == "__main__":
    unittest.main()
