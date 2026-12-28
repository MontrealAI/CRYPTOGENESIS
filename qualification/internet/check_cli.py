"""Offline CLI regression. Signed loopback contacts cannot leave the lab."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from qualification.wallet_journey import JourneyNetwork
from .routes import announce, require
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import time


def run():
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        root = Path(tmp)
        network = JourneyNetwork(root, stack, in_process=True)
        pin = profile_pin(network.profile)
        seeds = [announce(Ed25519PrivateKey.generate(), pin, addr, 443, b"lab", "directory", int(time.time()))
                 for addr in ("127.0.0.1", "::1")]
        raw = canonical(dict(profile=network.profile, pin=pin, seeds=seeds))
        settings = root / "config.json"
        settings.write_bytes(raw)
        home = root / "home"
        for _ in range(2):
            result = subprocess.run([sys.executable, "-m", "qualification.internet.observer", settings,
                                     sha256(raw).hexdigest(), home], capture_output=True, check=False)
            require(result.returncode == 1 and not result.stderr, "expected controlled HOLD")
            report = loads(result.stdout)
            require(report == loads((home / "health.json").read_bytes()) and report["status"] == "hold"
                    and report["requests"] == 0 and not report["signing"], "route scope")
            require(canonical(report).hex() in (home / "index.html").read_text(), "report")
        print("PASS · private home, repeat launch, scope refusal and offline HOLD")


if __name__ == "__main__":
    run()
