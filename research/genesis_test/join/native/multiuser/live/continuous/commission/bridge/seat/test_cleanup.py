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
                child.poll.return_value=None
                child.wait.return_value=0
                with self.assertRaises(TimeoutError):
                    await live.main(path,path,path,path,sustained=True)
                self.assertTrue((path/'stop').is_file())
                child.wait.assert_called_once_with(timeout=180)

if __name__=='__main__':
    unittest.main()
