"""Build the isolated TEST variant in a temporary archive, never in the historical wheel."""
from hashlib import sha256
from pathlib import Path
import subprocess

BASE = {
    "ledger.py": "6df645bbc16570dc60c320efa62fbf6c5edf3589ba478bf955787059934b1b8b",
    "founder_authority.py": "fdde83817cea16e4c9057f4e6545ee01a1a6f9e64c47fa93895f3b38204d3016",
}
TEST = {
    "ledger.py": "6b16c7c32f227eebb327346e59c3bed0b2742a7b0e695067698b417fa19d5084",
    "founder_authority.py": "e4e6b265c7bb48ab78aa1066c82f23e67b3649574c06cb41338e350e35fed11a",
    "constitutional_test.py": "61f6c2ae15be2c95edfa77d758edb6891eb53cdd5ca607749ffa0cf224b2170d",
}
PATCH = "e07a9a419570b620856da6d4dfdc5aa3578f50457363eb23599f6f751c2274cb"


def checked(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing regular file " + path.name)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("unreviewed source " + path.name)
    return raw


# Keep stock reproduction on the historical pins. The installed successor
# carries the scoped #402 execution selector through both TEST patches.
INSTALLED_BASE = {**BASE, "ledger.py": "7c35c0c634c11ed8b716de8e0a80382775ee9483d8ed52e89df53f6aac088a29"}
INSTALLED_TEST = {**TEST, "ledger.py": "4a6a9a418639e50376a5c0219cce6746cd310977f3d13de03fd638264cff0d2a"}


def build(root, *, installed=False):
    base, output_pins = (INSTALLED_BASE, INSTALLED_TEST) if installed else (BASE, TEST)
    native = Path(__file__).resolve().with_name("native")
    target = root / "cryptogenesis"
    if (root / ".git").exists() or target.is_symlink() or target.resolve() != root.resolve() / "cryptogenesis":
        raise ValueError("expected a disposable source archive")
    for name, digest in base.items():
        checked(target / name, digest)
    patch = checked(native / "authority.patch", PATCH)
    module = checked(native / "constitutional_test.py", TEST["constitutional_test.py"])
    with (target / "constitutional_test.py").open("xb") as output:
        output.write(module)
    subprocess.run(["git", "apply", "--no-index", "-"], input=patch, cwd=root, check=True)
    for name, digest in output_pins.items():
        checked(target / name, digest)
    return dict(output_pins)
