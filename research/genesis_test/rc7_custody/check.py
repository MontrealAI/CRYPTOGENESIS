"""Disposable integration checks against the installed RC7 TEST wheel."""
from hashlib import sha256
from importlib.metadata import version
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import signal
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
CUSTODY = HERE.parents[2] / "qualification/test_fleet/recovery"
if (not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize or
        version("cryptogenesis-omega-constitutional-test") != "8.8.8rc7" or
        sha256((CUSTODY / "custody.py").read_bytes()).hexdigest() !=
        "55184459681acb9241e1f33cb63eecc34a48f4b8ef489226f48639339252b71b"):
    raise SystemExit("Use the verified RC7 sources and installed TEST wheel with python -IB")
sys.path[:0] = [str(HERE), str(CUSTODY)]
import custody as c
import quorum as q
import signer as s

CTX = mp.get_context("spawn")


def attempt(gate, channel, action, args):
    if gate:
        gate.wait(45)
    try:
        result = action(*args)
    except q.Hold:
        result = "HELD"
    channel.send_bytes(c.codec.canonical(result))
    channel.close()


def interrupt(seats, volume, key, expected, mode):
    real = c.history._sign

    def cut(*args):
        approval = real(*args)
        if mode == "crash":
            os.kill(os.getpid(), signal.SIGKILL)
        if mode == "stop":
            q.Quorum(seats).call("stop")
        return approval

    with patch.object(c.history, "_sign", side_effect=cut) as signed:
        try:
            s.renew(seats, volume, key, expected, "source")
        except q.Hold:
            q.need(signed.call_count == 1)
            return
        raise AssertionError("issued after STOP")


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "worker"
        self.root.mkdir(mode=0o700)
        self.key = c.AESGCM.generate_key(bit_length=256)
        c.provision(self.root, self.key)
        c.reserve_once(self.root, self.key, "source")
        image = q.packet(self.root)
        self.initial = q.head(image)
        enrollment = q.enrolled()
        self.storage = [q.provision(self.home / str(i), i, image, enrollment) for i in range(3)]
        self.process = {}
        self.links = [[None] * 3 for _ in range(3)]
        self.seats = self.links[0]
        self.start(0, 1, 2)
        self.assertEqual(self.voters.call("read"), image)

    @staticmethod
    def reap(child):
        if child.is_alive():
            child.kill()
        child.join(10)
        if child.is_alive():
            raise TimeoutError("child did not exit")

    def spawn(self, func, *args):
        child = CTX.Process(target=func, args=args)
        child.start()
        self.addCleanup(self.reap, child)
        return child

    def start(self, *indices):
        events = []
        for i in indices:
            if i in self.process:
                self.reap(self.process[i])
            event = CTX.Event()
            store = self.storage[i]
            channels = []
            for group in self.links:
                incoming, send = CTX.Pipe(duplex=False)
                receive, outgoing = CTX.Pipe(duplex=False)
                channels.append((incoming, outgoing))
                group[i] = q.Link(i, store.scope, send, receive)
                self.addCleanup(send.close)
                self.addCleanup(receive.close)
            self.process[i] = self.spawn(q.serve, store, channels, event)
            for incoming, outgoing in channels:
                incoming.close()
                outgoing.close()
            events.append(event)
        self.assertTrue(all(event.wait(30) for event in events))
        self.voters = q.Quorum(self.seats)

    def race(self, *calls):
        gate = CTX.Barrier(len(calls)) if len(calls) > 1 else None
        runners = []
        for lane, (action, args) in enumerate(calls, 1):
            args = ([self.links[lane][seat.number] for seat in args[0]], *args[1:])
            reader, writer = CTX.Pipe(duplex=False)
            proc = self.spawn(attempt, gate, writer, action, args)
            writer.close()
            self.addCleanup(reader.close)
            runners.append((proc, reader))
        results = []
        for proc, reader in runners:
            proc.join(90)
            self.assertEqual(proc.exitcode, 0)
            self.assertTrue(reader.poll(2))
            results.append(c.codec.loads(reader.recv_bytes()))
        return results

    def test_copied_guard_partition_and_automatic_handover(self):
        clone = self.home / "clone"
        shutil.copytree(self.root, clone)
        # Both volumes contain the guard, active files and the backup. The two
        # reachable pairs overlap at voter 1, without sharing a filesystem lock.
        self.assertEqual(q.packet(self.root), q.packet(clone))
        self.assertFalse(os.path.samefile(self.root / "guard", clone / "guard"))
        pairs = [self.seats[:2], self.seats[1:]]
        paths = [self.root, clone]
        results = self.race(*[(s.renew, (pair, path, self.key, self.initial, "source"))
                              for pair, path in zip(pairs, paths)])
        self.assertEqual(results.count("HELD"), 1)
        lost = results.index("HELD")
        winner = 1 - lost
        tip = results[winner]
        self.assertEqual(q.head(self.voters.call("read")), tip)
        self.assertEqual(q.head(q.packet(paths[lost])), self.initial)
        before = c.observe(paths[winner], self.key, "source")
        self.assertEqual(before["generation"], 2)
        shutil.rmtree(paths[winner])
        self.start(0, 1, 2)
        self.assertEqual(self.voters.rejoin(), tip)
        # Both pairs must now agree. The next command deliberately uses the
        # other pair, excluding the previously winning outside voter.
        for pair in (self.seats[:2], self.seats[1:]):
            self.assertEqual(q.head(q.Quorum(pair).call("read")), tip)
        successor = self.home / "successor"
        moved, = self.race((s.replace, (self.seats[lost:lost + 2], successor, self.key, tip, "replacement-1")))
        self.assertNotEqual(moved, "HELD")
        self.assertEqual(c.observe(successor, self.key, "replacement-1"), before)
        self.assertEqual(self.voters.rejoin(), moved)
        with self.assertRaises(q.Hold):
            s.renew(self.seats, paths[lost], self.key, self.initial, "source")
        final, = self.race((s.automatic, (self.seats, successor, self.key, moved, "replacement-1", 2)))
        self.assertEqual(q.head(self.voters.call("read")), final)
        after = c.observe(successor, self.key, "replacement-1")
        self.assertEqual(after["generation"], 4)
        self.assertEqual(before["journal"], after["journal"])
        self.assertEqual(after["journal"], {"2": c.REQUEST})
        self.assertLess(after["checkpoint"]["statement"]["issued_at"],
                        before["checkpoint"]["statement"]["valid_until"])
        self.assertEqual(len(after["checkpoint"]["approvals"]), 2)
        self.assertTrue(all(len(row) == 2 for row in after["checkpoint"]["approvals"].values()))
        self.voters.call("stop")
        self.start(0, 1, 2)
        self.assertRaises(q.Hold, s.renew, self.seats, successor, self.key, final, "replacement-1")

    def test_racing_replacements_and_lost_return(self):
        targets = [self.home / "a", self.home / "b"]
        results = self.race(*[(s.replace, (self.seats, target, self.key, self.initial,
                                           "replacement-" + str(i + 1)))
                              for i, target in enumerate(targets)])
        self.assertEqual(results.count("HELD"), 1)
        # Rediscover the winner from the voters alone, as if both replies were lost.
        self.start(0, 1, 2)
        committed = self.voters.call("read")
        name = committed["pointer"]["anchor"]["active"]
        self.assertEqual(name, "replacement-" + str(2 - results.index("HELD")))
        self.assertRaises(q.Hold, s.replace, self.seats, self.home / "stale",
                          self.key, self.initial, "replacement-3")
        self.assertRaises(q.Hold, s.replace, self.seats, self.home / "reuse",
                          self.key, q.head(committed), name)
        self.assertRaises(q.Hold, s.renew, self.seats, self.root, self.key, q.head(committed), "source")
        self.assertEqual(q.head(self.voters.call("read")), q.head(committed))

    def test_crash_after_first_approval_and_restart(self):
        clone = self.home / "pre-crash"
        shutil.copytree(self.root, clone)
        child = self.spawn(interrupt, self.links[1], self.root, self.key, self.initial, "crash")
        child.join(60)
        self.assertEqual(child.exitcode, -signal.SIGKILL)
        self.assertEqual(c.read(self.root / "guard/anchor.json")["anchor"]["phase"], "claimed")
        self.start(0, 1, 2)
        self.assertRaises(q.Hold, s.renew, self.seats, clone, self.key, self.initial, "source")
        self.assertRaises(q.Hold, s.replace, self.seats, self.home / "retry",
                          self.key, self.initial, "replacement-1")
        self.voters.call("stop")
        self.start(0, 1, 2)
        self.assertRaises(q.Hold, self.voters.call, "read")

    def test_stop_after_first_approval(self):
        child = self.spawn(interrupt, self.links[1], self.root, self.key, self.initial, "stop")
        child.join(60)
        self.assertEqual(child.exitcode, 0)
        self.assertTrue(all((self.home / str(i) / "STOP").is_file() for i in range(3)))
        self.assertEqual(c.read(self.root / "guard/anchor.json")["anchor"]["phase"], "claimed")

    def test_no_quorum_and_rejoin_after_stop(self):
        self.reap(self.process[1])
        self.reap(self.process[2])
        with patch.object(c.history, "_sign", side_effect=AssertionError("minority signing")):
            self.assertRaises(q.Hold, s.renew, self.seats, self.root, self.key, self.initial, "source")
        self.assertRaises(q.Hold, self.voters.call, "stop")
        self.start(1)
        self.voters.call("stop")
        self.start(0, 1, 2)
        self.assertRaises(q.Hold, self.voters.call, "read")
        self.assertRaises(q.Hold, s.replace, self.seats, self.home / "post-stop",
                          self.key, self.initial, "replacement-1")

    def test_late_rejoin_cannot_undo_claim_or_roll_back(self):
        old = self.voters.call("history")
        moved = s.replace(self.seats, self.home / "moved", self.key, self.initial, "replacement-1")
        current = self.voters.call("history")
        self.assertEqual(q.head(current["committed"]["image"]), moved)
        duplicate = [current["proofs"][0]] * 2
        self.assertRaises(q.Hold, self.voters.call, "advance", committed=current["committed"],
                          proofs=duplicate)
        self.assertRaises(q.Hold, self.voters.call, "advance", committed=current["committed"],
                          proofs=old["proofs"])
        self.assertRaises(q.Hold, self.voters.call, "advance", **old)
        self.voters.claim(current["committed"]["image"])
        self.assertRaises(q.Hold, self.voters.call, "advance", **current)
        self.assertRaises(q.Hold, self.voters.rejoin)
        self.assertRaises(q.Hold, self.voters.call, "read")

    def test_silent_process_cannot_stall_stop(self):
        child = self.process[0]
        os.kill(child.pid, signal.SIGSTOP)
        try:
            self.voters.call("stop")
            self.assertTrue(self.seats[0].receive.closed)
            self.assertRaises(q.Hold, self.voters.call, "read")
        finally:
            self.reap(child)
        self.start(0, 1, 2)
        self.assertRaises(q.Hold, self.voters.call, "read")

    def test_timer_expiry_prevents_claim(self):
        before = q.packet(self.root)
        expiry = before["pointer"]["anchor"]["scope"]["stop"]
        with patch.object(c.time, "time", return_value=expiry), patch.object(c.history, "_sign") as sign:
            self.assertRaises(ValueError, s.renew, self.seats, self.root, self.key, self.initial, "source")
            sign.assert_not_called()
        self.assertEqual(q.packet(self.root), before)
        self.assertEqual(self.voters.call("read"), before)

    def test_identity_replay_and_corrupt_copy(self):
        self.assertRaises(q.Hold, q.Quorum, [self.seats[0], self.seats[0]])
        other = self.home / "different-test"
        other.mkdir(mode=0o700)
        second = c.AESGCM.generate_key(bit_length=256)
        c.provision(other, second)
        c.reserve_once(other, second, "source")
        foreign = q.provision(self.home / "other-voter", 2, q.packet(other), q.enrolled())
        self.assertRaises(q.Hold, q.Quorum, self.seats[:2] + [foreign])
        self.assertRaises(q.Hold, s.renew, self.seats, other, second, self.initial, "source")
        from cryptography.exceptions import InvalidSignature
        self.assertRaises(InvalidSignature, s.replace, self.seats, self.home / "wrong",
                          second, self.initial, "replacement-1")
        self.assertEqual(q.head(self.voters.call("read")), self.initial)
        digest = q.packet(self.root)["pointer"]["anchor"]["digest"]
        record = self.root / "backup" / (digest + ".json")
        record.write_bytes(b'{}')
        self.assertRaises(q.Hold, s.renew, self.seats, self.root, self.key, self.initial, "source")
        self.assertEqual(q.head(self.voters.call("read")), self.initial)


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
