"""Include the POSIX Community owner regression in standard test discovery."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "research" / "genesis_test" / "browser_visitor_service"


@unittest.skipUnless(os.name == "posix", "Owner claims require private POSIX files and O_NOFOLLOW")
class CommunityCheckpointClock(unittest.TestCase):
    def check_service(self, script):
        # Keep flat service imports and disposable signing fixtures out of the
        # other tests' interpreter. Use this checkout for the ordinary suite.
        env = os.environ.copy()
        roots = (str(ROOT), str(SERVICE.parent / "browser_visitor_field"), env.get("PYTHONPATH"))
        env["PYTHONPATH"] = os.pathsep.join(filter(None, roots))
        subprocess.run([sys.executable, "-B", str(SERVICE / script)],
                       cwd=ROOT, env=env, check=True, timeout=180)

    def test_adjacent_native_checkpoints(self):
        self.check_service("check_checkpoint_clock.py")

    def test_confirmation_publication_and_replay(self):
        self.check_service("check_checkpoint_replay.py")
