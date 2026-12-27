"""A durable STOP must never race a redundant signal into a peer closing its journals."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import node


class ClosingPeer:
    def __init__(self, root, code):
        self.root, self.code, self.returncode = root, code, None

    def poll(self):
        return self.returncode

    def wait(self, timeout):
        assert (self.root / "STOP").is_file() and timeout == 30
        self.returncode = self.code

    def terminate(self):
        raise AssertionError("supervisor signalled a peer already draining")

    def __enter__(self):
        (self.root / "STOP").touch()
        return self

    def __exit__(self, *_):
        pass


for code in (0, -15, 1):
    with TemporaryDirectory() as temp:
        home = Path(temp)
        fake = SimpleNamespace(private_lock=lambda _: nullcontext())
        with patch.dict(sys.modules, {"cryptogenesis": SimpleNamespace(wallet_storage=fake),
                                      "cryptogenesis.wallet_storage": fake}), \
             patch.object(node, "profile", return_value=({"expiry": int(time.time())+30},)), \
             patch("subprocess.Popen", return_value=ClosingPeer(home, code)):
            supervisor = node.Supervisor(home, "fixture")
            try:
                supervisor.run()
            except ValueError as error:
                assert code != 0 and "unclean supervisor stop" in str(error)
            else:
                assert code == 0
            assert supervisor.restarts == 0
print("PASS STOP drains once, terminated and failed peers remain on hold")
