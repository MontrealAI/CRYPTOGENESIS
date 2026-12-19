"""Private fixture only. No service, wallet, keys or network."""
import asyncio
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import live
import isolated_gap


class Startup(unittest.IsolatedAsyncioTestCase):
    harness = live

    async def exercise(self, failure, stuck=False):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            with patch.object(self.harness, 'prepare'), patch.object(self.harness.subprocess, 'Popen') as launch, \
                 patch.object(self.harness.asyncio, 'sleep', side_effect=failure), patch.object(sys, 'path', sys.path[:]):
                child = launch.return_value
                child.poll.side_effect = [None, None if stuck else 0]
                child.wait.return_value = 0
                if stuck:
                    child.wait.side_effect = [subprocess.TimeoutExpired('lab', 180),
                                              subprocess.TimeoutExpired('lab', 15), 0]
                with self.assertRaises(subprocess.TimeoutExpired if stuck else type(failure)):
                    await self.harness.main(run, run, run, run, sustained=True)
                self.assertTrue((run/'stop').is_file())
                if stuck:
                    child.terminate.assert_called_once_with()
                    child.kill.assert_called_once_with()
                    self.assertEqual(child.wait.call_count, 3)
                else:
                    child.wait.assert_called_once_with(timeout=180)
                    child.terminate.assert_not_called()

    async def test_timeout(self):
        await self.exercise(TimeoutError())

    async def test_cancel(self):
        await self.exercise(asyncio.CancelledError())

    async def test_stalled_child(self):
        await self.exercise(TimeoutError(), stuck=True)


class GapStartup(Startup):
    harness = isolated_gap


if __name__ == '__main__':
    unittest.main()
