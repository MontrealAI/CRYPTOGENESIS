"""Rotate disposable RC7 TEST workers over all three voter pairs, preserving a single held journal."""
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
