"""Timeout before first feed must still request stop and reap the native fixture."""
from pathlib import Path
import sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import live

class Cleanup(unittest.IsolatedAsyncioTestCase):
    async def test_initial_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            old=sys.path[:]
            self.addCleanup(setattr,sys,'path',old)
            with patch.object(live,'prepare'),patch.object(live.subprocess,'Popen') as launch, \
                 patch.object(live.asyncio,'sleep',side_effect=TimeoutError):
                child=launch.return_value
                child.poll.side_effect=[None,0]
                child.wait.return_value=0
                with self.assertRaises(TimeoutError):
                    await live.main(path,path,path,path,sustained=True)
                self.assertTrue((path/'stop').is_file())
                child.wait.assert_called_once_with(timeout=180)

    async def test_packaged_cancellation(self):
        import asyncio
        import trial
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            (run/'spool').mkdir()
            with patch.object(trial.subprocess,'Popen') as launch, \
                 patch.object(trial.asyncio,'sleep',side_effect=asyncio.CancelledError):
                child=launch.return_value
                child.poll.return_value=None
                child.wait.return_value=0
                with patch.object(trial.subprocess,'run') as command:
                    with self.assertRaises(asyncio.CancelledError):
                        await trial.start(run,run,1)
                    self.assertEqual([c.args[0][-1] for c in command.call_args_list],['wait','sealed'])
                    child.terminate.assert_called_once()
                    child.wait.assert_called_once_with(timeout=360)
                    self.assertTrue((run/'spool/PAUSE').exists())

    async def test_stalled_native_fixture(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            self.addCleanup(setattr,sys,'path',sys.path[:])
            with patch.object(live,'prepare'),patch.object(live.subprocess,'Popen') as launch, \
                 patch.object(live.asyncio,'sleep',side_effect=TimeoutError):
                child=launch.return_value
                child.poll.return_value=None
                child.wait.side_effect=[subprocess.TimeoutExpired('fixture',180),0]
                with self.assertRaises(subprocess.TimeoutExpired):
                    await live.main(path,path,path,path,sustained=True)
                child.terminate.assert_called_once()
                self.assertEqual(child.wait.call_count,2)

if __name__=='__main__':
    unittest.main()
