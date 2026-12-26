"""Refusals use fresh disposable state. No external inputs or private test data."""
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidTag

import exercise
import seat


class Witness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.d = exercise.Deployment(cls.root)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()/"w1"
        shutil.copytree(self.root/"w1", self.folder)
        self.scope = self.d.scope("w1")

    def start(self, enroll=False):
        return seat.Seat(self.folder, self.scope, enroll=enroll)

    def test_bound_identity(self):
        self.start(True)
        self.scope["stop"] += 1
        with self.assertRaises(ValueError):
            self.start()

    def test_missing_journal_not_initialized(self):
        self.start(True)
        (self.folder/"journal.json").unlink()
        for initial in (True,False):
            with self.assertRaises((ValueError, OSError)):
                self.start(initial)
        self.assertFalse((self.folder/"journal.json").exists())

    def test_wrong_store(self):
        self.start(True)
        shutil.copyfile(self.root/"w2"/"sealed.json", self.folder/"sealed.json")
        with self.assertRaises(InvalidTag):
            self.start()

    def test_fixed_command(self):
        w = self.start(True)
        old = w.journal.read_bytes()
        for command in ({"op":"grant"}, {"op":"renew","issued":True},
                        {"op":"renew","issued":int(time.time())+100},
                        {"op":"renew","issued":int(time.time())-50},
                        {"op":"renew","issued":int(time.time()),"height":2},
                        {"op":"stop"},{"op":"promote"}):
            with self.subTest(op=command), self.assertRaises(ValueError):
                w.dispatch("primary", command)
        self.assertEqual(w.journal.read_bytes(), old)

    def test_crash_after_claim(self):
        w = self.start(True)
        command = {"op":"renew","issued":int(time.time())}
        with patch.object(seat.history, "_sign", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                w.dispatch("primary", command)
        with self.assertRaises(ValueError):
            w.dispatch("primary", command)
        with self.assertRaises(ValueError):
            self.start()

    def test_deadline_and_backward_clock(self):
        w = self.start(True)
        for now in (w.start-1, w.stop, w.stop+5):
            with patch.object(seat.time, "time", return_value=now), self.assertRaises(ValueError):
                w.dispatch("control", {"op":"promote"})
        with patch.object(seat.time, "monotonic", return_value=w.clock+301), self.assertRaises(ValueError):
            w.dispatch("control", {"op":"promote"})

    def test_corrupt_native_archive(self):
        self.start(True)
        path = self.folder/"public.jsonl"
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises((ValueError, RuntimeError)):
            self.start()

    def test_promote_restart_and_stop(self):
        w = self.start(True)
        w.dispatch("control", {"op":"promote"})
        w = self.start()
        with self.assertRaises(ValueError):
            w.dispatch("primary", {"op":"renew", "issued":int(time.time())})
        self.assertEqual(w.current["controller"], "standby")
        for _ in range(2):
            self.assertTrue(w.dispatch("control", {"op":"stop"})["stopped"])
        with self.assertRaises(ValueError):
            self.start()

    def test_issued_at_dispatch(self):
        class Record:
            def send(self, result):
                self.reply = result
        recorder = Record()
        with patch.object(exercise.time, "time", return_value=101), patch.object(
                exercise.transport, "request", return_value=seat.REFUSED) as request:
            exercise._call(None, {"w1":("pin",1)}, {"op":"renew"}, recorder)
        command, rows = recorder.reply
        self.assertEqual(command, {"op":"renew","issued":101})
        request.assert_called_once_with(None, "pin", 1, command)
        self.assertEqual(rows, {"w1":seat.REFUSED})

    def test_uncertain_is_not_denial(self):
        for rows in ({}, {"w1":{"error":"HOLD"}}, {"w1":seat.REFUSED, "w2":{"error":"HOLD"}}):
            with self.assertRaises(ValueError):
                exercise.refused(rows)
        exercise.refused({"w1":seat.REFUSED,"w2":seat.REFUSED})

    def test_exclusive(self):
        with seat.exclusive(self.folder):
            with self.assertRaises(BlockingIOError), seat.exclusive(self.folder):
                self.fail("second process lock admitted")


if __name__ == "__main__":
    unittest.main()
