"""Build a deterministic, offline, unsigned Linux TEST application from pinned inputs."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PAIR = "3cc5bd8cf766c579e244fdd6c60e4834eb8af89750e58a7c7e50a6a31517b875"
KUBO = "94b3199660350530438be8bebf51e1e995d0bfae57184294c2f35b9a128378ca"
WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"


def build(pair, kubo, output):
    if sha256(pair.read_bytes()).hexdigest() != PAIR or sha256(kubo.read_bytes()).hexdigest() != KUBO:
        raise ValueError("unrecognized build input")
    parts = {"__main__.py": (HERE / "install.py").read_bytes(), "kubo.tar.gz": kubo.read_bytes()}
    with ZipFile(pair) as z:
        for name in [WHEEL, "wallet.html", "relay.html", "WALLET-LICENCE.md", "SOURCE", "TREE"]:
            parts[name] = z.read("SOVEREIGN-TEST-RC7-Pair/" + name)
    for name in ["node.py", "rehearsal.py", "interrupt.py", "wallet_roundtrip.py", "README.md"]:
        parts[name] = (HERE/name).read_bytes()
    helpers = HERE.parent / "constitutional_testnet"
    for name in ["authority_drill.py", "constitution-parity-register.json", "native_ipfs.py", "qualify_ipfs.py",
                 "liability_history.py", "liability_drill.py", "liability_check.py", "liability_regression.py",
                 "evolution_drill.py", "replay_fixture.py"]:
        parts[name] = (helpers/name).read_bytes()
    parts["inputs.json"] = json.dumps({n: sha256(b).hexdigest() for n,b in parts.items()},
                                      sort_keys=True, indent=2).encode()
    with ZipFile(output, "x") as z:
        for n,b in sorted(parts.items()):
            info = ZipInfo(n)
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            z.writestr(info, b)
    print(sha256(output.read_bytes()).hexdigest(), output.name)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
