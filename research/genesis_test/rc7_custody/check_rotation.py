"""Rotate disposable RC7 TEST workers over all three voter pairs, preserving a single held journal."""
from itertools import permutations
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as lab


class Rotation(unittest.TestCase):
    # Share fixture startup and cleanup, without scheduling the original nine checks twice.
    setUp = lab.Fixture.setUp
    reap = staticmethod(lab.Fixture.reap)
    spawn = lab.Fixture.spawn
    start = lab.Fixture.start
    race = lab.Fixture.race

    def test_overlapping_replacements(self):
        c, q, s = lab.c, lab.q, lab.s
        tip, prior, owner = self.initial, self.root, "source"
        pairs = ((0, 1), (1, 2), (2, 0))
        for i, choices in enumerate(permutations(pairs, 2), 1):
            names = [f"replacement-{2 * i - 1}", f"replacement-{2 * i}"]
            targets = [self.home / name for name in names]
            contenders = [
                (s.replace, ([self.seats[k] for k in order], target, self.key, tip, name))
                for order, target, name in zip(choices, targets, names, strict=True)
            ]
            results = self.race(*contenders)
            self.assertEqual(results.count("HELD"), 1, choices)
            # Discard both replies for discovery, including after a full restart.
            if i % 3 == 0:
                self.start(0, 1, 2)
            image = self.voters.call("read")
            active = image["pointer"]["anchor"]["active"]
            winner = names.index(active)
            self.assertEqual(q.head(image), results[winner])
            self.assertEqual(q.packet(targets[winner]), image)
            self.assertEqual(self.voters.rejoin(), q.head(image))
            for a, b in pairs:
                voters = q.Quorum([self.seats[a], self.seats[b]])
                self.assertEqual(voters.call("read"), image)
            with patch.object(c.history, "_sign", wraps=c.history._sign) as signed:
                self.assertRaises(q.Hold, s.renew, self.seats, prior, self.key, tip, owner)
                self.assertEqual(signed.call_count, 0)
            prior, tip, owner = targets[winner], q.head(image), active
            self.assertEqual(c.observe(prior, self.key, owner)["journal"], {"2": c.REQUEST})

        with patch.object(c.history, "_sign", wraps=c.history._sign) as signed:
            tip = s.renew(self.seats, prior, self.key, tip, owner)
            self.assertEqual(signed.call_count, 2)
            self.assertEqual(q.head(self.voters.call("read")), tip)
            self.voters.call("stop")
            self.start(0, 1, 2)
            for a, b in pairs:
                voters = q.Quorum([self.seats[a], self.seats[b]])
                self.assertRaises(q.Hold, voters.call, "read")
        print("PASS 12 candidates, six races with one winner each, 18 matching reads, "
              "two current approvals and STOP on all three voter pairs")

    def test_rotation(self):
        c, q, s = lab.c, lab.q, lab.s
        history = []
        previous, current, expected = "source", self.root, self.initial
        pairs = ((0, 1), (1, 2), (2, 0))
        for number in range(1, 17):
            target = self.home / f"worker-{number}"
            successor = f"replacement-{number}"
            history.append((current, previous, expected))
            voters = [self.seats[i] for i in pairs[(number - 1) % 3]]
            moved, = self.race((s.replace, (voters, target, self.key, expected, successor)))
            self.assertNotEqual(moved, "HELD")
            self.assertEqual(moved, q.head(q.packet(target)))
            if number % 4 == 0:
                self.start(0, 1, 2)
            self.assertEqual(self.voters.rejoin(), moved)
            self.assertEqual(q.head(self.voters.call("read")), moved)
            self.assertEqual(c.observe(target, self.key, successor)["journal"], {"2": c.REQUEST})
            previous, current, expected = successor, target, moved

        with patch.object(c.history, "_sign", wraps=c.history._sign) as signed:
            for old, retired, stale in history:
                for pointer in (stale, expected):
                    self.assertRaises(q.Hold, s.renew, self.seats, old, self.key, pointer, retired)
            self.assertEqual(signed.call_count, 0)
            tip = s.renew(self.seats, current, self.key, expected, previous)
            self.assertEqual(signed.call_count, 2)
            self.assertEqual(q.head(self.voters.call("read")), tip)
            view = c.observe(current, self.key, previous)
            self.assertEqual(view["journal"], {"2": c.REQUEST})
            self.assertEqual(len(view["checkpoint"]["approvals"]), 2)
            self.voters.call("stop")
            self.start(0, 1, 2)
            self.assertRaises(q.Hold, s.renew, self.seats, current, self.key, tip, previous)
            self.assertEqual(signed.call_count, 2)
        print("PASS 16 replacements, three rotating voter pairs, 32 retired requests held, "
              "two current approvals, preserved journal and STOP after restart")


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
