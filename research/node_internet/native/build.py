"""Build a deterministic native TEST package using the #459 runtime files and this directory."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

BASE = "5be394da7b08ed262bf2d381026842e3790b1ccb"
HERE = Path(__file__).resolve().parent


def digest(raw):
    return sha256(raw).hexdigest()


def build(repo, destination):
    modules = json.loads((HERE / "modules.json").read_bytes())
    files = {}
    for target, (source, expected) in modules.items():
        path = repo / source
        if path.is_symlink() or not path.resolve().is_relative_to(repo.resolve()):
            raise ValueError("invalid input")
        raw = path.read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"source mismatch at {source}")
        files["app/" + target] = raw
    for member in ("follower.py", "demo.py", "service.py"):
        files["app/" + member] = (HERE / member).read_bytes()
    for name in ("install.py", "launch.py", "README.md", "modules.json"):
        files[name] = (HERE / name).read_bytes()
    files["app/qualification/__init__.py"] = b'"""Private namespace for the installed TEST observer."""\n'
    record = dict(schema="omega.native.installation.v1", source=BASE,
                  upstream="https://github.com/MontrealAI/CRYPTOGENESIS", signed=False, financial_authority=False,
                  dependencies=["Python >=3.12", "OpenSSL >=3.5", "libsodium", "cryptography >=42", "SQLite"],
                  files={name: digest(data) for name, data in files.items()})
    files["NATIVE-TEST.json"] = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode("utf-8")
    with ZipFile(destination, "x") as z:
        for name, data in sorted(files.items()):
            if not name.isascii() or ".." in Path(name).parts or Path(name).is_absolute():
                raise ValueError("non-portable member")
            entry = ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return dict(sha256=digest(destination.read_bytes()), bytes=destination.stat().st_size, files=len(files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.repo, args.destination), sort_keys=True))
