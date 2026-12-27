"""Build a separate offline TEST replay package. Never edits installed code."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = "9b3164d4d53143475bc9e89f955b272fdd82fd51847aad2018764722de8888ab"
LARGE = "1f732142ad457724b68bac8245c5bbbc6016c1eeeb57287b78ca7c2ea7cba9dc"


def build(source, destination):
    """Copy only top-level native Python modules from an authenticated source tree."""
    package = source / "cryptogenesis"
    if package.is_symlink() or not package.is_dir():
        raise ValueError("expected native source package")
    modules = {}
    for path in sorted(package.glob("*.py")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid source module")
        modules[path.name] = path.read_bytes()
    if not {"__init__.py", "archive.py", "history_renewal.py", "ledger.py"} <= modules.keys():
        raise ValueError("missing native modules")
    raw = modules["archive.py"]
    if sha256(raw).hexdigest() != BASE:
        raise ValueError("unexpected archive source")
    expanded = raw.replace(b"64 * 1024 * 1024", b"128 * 1024 * 1024")
    if sha256(expanded).hexdigest() != LARGE:
        raise ValueError("unexpected TEST budget change")
    modules["archive.py"] = expanded
    destination.mkdir(mode=0o700)
    target = destination / "cryptogenesis"
    target.mkdir(mode=0o700)
    for name, body in modules.items():
        with (target / name).open("xb") as output:
            output.write(body)
    if sha256((target / "archive.py").read_bytes()).hexdigest() != LARGE:
        raise ValueError("output mismatch")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: large_replay.py AUTHENTICATED_SOURCE_ROOT NEW_DIRECTORY")
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print("Offline TEST only | 128 MiB archive | no operational authority")
