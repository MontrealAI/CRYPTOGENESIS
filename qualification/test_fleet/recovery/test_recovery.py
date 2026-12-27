"""No cloud, imported keys, financial ledger, simulator clock or external process credentials."""
import multiprocessing
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import custody as c


def contender(root):
    try:
        with c.fence(root/"guard"):
            pass
    except BlockingIOError:
        raise SystemExit(27)


def interrupt(root, key):
    def crash(*args):
        os._exit(29)
    with patch.object(c.history, "_sign", crash):
        c.tick(root, key, "source")


def run_child(target, *args):
    child = multiprocessing.get_context("spawn").Process(target=target, args=args)
    child.start()
    child.join(90)
    if child.is_alive():
        child.terminate()
        child.join()
        raise TimeoutError("disposable process exceeded test budget")
    return child.exitcode


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.key = AESGCM.generate_key(bit_length=256)
        self.initial = c.provision(self.root, self.key)

    def test_process_restart_and_owner_loss(self):
        r, key = self.root, self.key
        c.reserve_once(r, key, "source")
        self.assertEqual(run_child(c.supervise, r, key, "source", 1), 0)
        before = c.observe(r, key, "source")
        self.assertEqual(before["journal"], {"2": c.REQUEST})
        shutil.rmtree(r/"source")  # Test-owned temporary directory only.
        self.assertEqual(c.recover(r, key, "replacement-1"), 2)
        self.assertEqual(c.observe(r, key, "replacement-1"), before)
        self.assertRaises(ValueError, c.reserve_once, r, key, "replacement-1")
        self.assertEqual(run_child(c.supervise, r, key, "replacement-1", 1), 0)
        after = c.observe(r, key, "replacement-1")
        self.assertEqual(after["generation"], 3)
        for field in ("journal", "chain", "policy"):
            self.assertEqual(before[field], after[field])
        first = before["checkpoint"]["statement"]
        second = after["checkpoint"]["statement"]
        self.assertGreater(second["issued_at"], first["issued_at"])
        for field in ("height", "block_id", "state_root"):
            self.assertEqual(first[field], second[field])
        self.assertEqual(len(after["checkpoint"]["approvals"]), 2)
        self.assertTrue(all(len(v) == 2 for v in after["checkpoint"]["approvals"].values()))

    def test_process_lock_and_superseded_copy(self):
        r, key = self.root, self.key
        with c.fence(r/"guard"):
            self.assertEqual(run_child(contender, r), 27)
            self.assertRaises(BlockingIOError, c.recover, r, key, "replacement-1")
        self.assertEqual(run_child(contender, r), 0)
        c.recover(r, key, "replacement-1")
        self.assertRaises(ValueError, c.tick, r, key, "source")
        self.assertRaises(ValueError, c.tick, r, key, "backup")
        # A second request for the same predecessor cannot bump its successor.
        self.assertRaises(ValueError, c.recover, r, key, "replacement-2")
        self.assertFalse((r/"replacement-2").exists())
        c.reserve_once(r, key, "replacement-1")
        self.assertEqual(c.recover(r, key, "replacement-2", previous="replacement-1"), 1)
        shutil.rmtree(r/"replacement-1")  # Loss of the retired disposable volume.
        retained = (r/"guard"/"anchor.json").read_bytes()
        for target in ("replacement-1", "replacement-2", "replacement-03", "replacement-0"):
            with self.subTest(target=target):
                self.assertRaises(ValueError, c.recover, r, key, target, previous="replacement-2")
        self.assertFalse((r/"replacement-1").exists())
        self.assertEqual((r/"guard"/"anchor.json").read_bytes(), retained)
        self.assertTrue(c.tick(r, key, "replacement-2"))
        # Leave an interrupted copy untouched and move to a fresh number.
        (r/"replacement-3").mkdir(mode=0o700)
        self.assertRaises(FileExistsError, c.recover, r, key, "replacement-3", previous="replacement-2")
        self.assertEqual(c.recover(r, key, "replacement-4", previous="replacement-2"), 2)
        self.assertFalse(any((r/"replacement-3").iterdir()))
        self.assertRaises(ValueError, c.tick, r, key, "replacement-2")
        self.assertEqual(c.observe(r, key, "replacement-4")["journal"], {"2": c.REQUEST})

    def test_interruption_leaves_spent_claim(self):
        r, key = self.root, self.key
        self.assertEqual(run_child(interrupt, r, key), 29)
        self.assertEqual(c.read(r/"guard"/"anchor.json")["anchor"]["phase"], "claimed")
        self.assertRaises(ValueError, c.tick, r, key, "source")
        self.assertRaises(ValueError, c.recover, r, key, "replacement-1")

    def test_stop_during_first_approval(self):
        r, key = self.root, self.key
        sign = c.history._sign

        def stop_after_one(*args):
            result = sign(*args)
            (r/"guard"/"STOP").touch(mode=0o600)
            return result

        with patch.object(c.history, "_sign", side_effect=stop_after_one) as issue:
            self.assertRaises(ValueError, c.tick, r, key, "source")
            self.assertEqual(issue.call_count, 1)
        held = c.read(r/"guard"/"anchor.json")["anchor"]
        self.assertEqual(held["phase"], "claimed")
        self.assertEqual(held["digest"], self.initial["digest"])
        self.assertTrue((r/"guard"/"STOP").is_file())

    def test_stop_between_backup_and_activation(self):
        r, key = self.root, self.key
        sync = c.wallet.sync_directory
        def stop_after_backup(path):
            sync(path)
            if path == r/"backup":
                (r/"guard"/"STOP").touch(mode=0o600)
        with patch.object(c.wallet, "sync_directory", side_effect=stop_after_backup):
            self.assertRaises(ValueError, c.tick, r, key, "source")
        held = c.read(r/"guard"/"anchor.json")["anchor"]
        self.assertEqual(held["phase"], "claimed")
        self.assertEqual(held["digest"], self.initial["digest"])
        self.assertEqual(len(list((r/"backup").glob("*.json"))), 2)

    def test_stale_corrupt_and_wrong_context(self):
        r, key = self.root, self.key
        old = r/"backup"/(self.initial["digest"]+".json")
        c.reserve_once(r, key, "source")
        current = r/"backup"/(c.read(r/"guard"/"anchor.json")["anchor"]["digest"]+".json")
        self.assertNotIn(b"private_pem", current.read_bytes())
        self.assertNotIn(b"unknown", current.read_bytes())
        self.assertRaises(InvalidSignature, c.recover, r, os.urandom(32), "replacement-1")
        self.assertRaises(InvalidTag, c.unpack, c.read(current), key, dict(self.initial["scope"], run="other"))
        altered = c.b64decode(c.read(current)["sealed"])
        changed = c.b64encode(altered[:-1] + bytes([altered[-1] ^ 1])).decode("ascii")
        self.assertRaises(InvalidTag, c.unpack, {"sealed": changed}, key, self.initial["scope"])
        old_data = current.read_bytes()
        current.write_bytes(old.read_bytes())
        self.assertRaises(ValueError, c.recover, r, key, "replacement-1")
        current.write_bytes(old_data[:len(old_data)//2])
        self.assertRaises(ValueError, c.recover, r, key, "replacement-1")
        self.assertFalse((r/"replacement-1").exists())

    def test_stop_signal_and_substituted_anchor(self):
        r, key = self.root, self.key
        marker = r/"guard"/"STOP"
        marker.symlink_to("missing")
        self.assertRaises(ValueError, c.tick, r, key, "source")
        self.assertRaises(ValueError, c.recover, r, key, "replacement-1")
        self.assertTrue(marker.is_symlink())
        a = r/"guard"/"anchor.json"
        changed = c.read(a)
        changed["anchor"]["scope"]["stop"] += 1
        c.wallet.write_json(a, changed, replace=True)
        self.assertRaises(InvalidSignature, c.observe, r, key, "source")


if __name__ == "__main__":
    unittest.main()
