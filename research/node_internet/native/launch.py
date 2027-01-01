"""Local integrity readback before importing the pinned project modules."""
from hashlib import sha256
import json
import os
from pathlib import Path
import ssl
import sys


def integrity(root):
    manifest = root / "NATIVE-TEST.json"
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("missing manifest")
    inventory = json.loads(manifest.read_bytes())
    if inventory["schema"] != "omega.native.installation.v1":
        raise ValueError("wrong package")
    for name, expected in inventory["files"].items():
        path = root / name
        if (path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root)
                or sha256(path.read_bytes()).hexdigest() != expected):
            raise ValueError("file mismatch")
    for path in (root / "app").rglob("*"):
        if path.is_symlink() or (path.is_file() and path.relative_to(root).as_posix() not in inventory["files"]):
            raise ValueError("untracked runtime content")
    return inventory


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("use the installed launcher or python3 -IB launch.py")
    root = Path(__file__).resolve().parent
    integrity(root)
    for key in ("CRYPTOGENESIS_BUNDLED_LIBCRYPTO", "CRYPTOGENESIS_LIBCRYPTO"):
        os.environ.pop(key, None)
    lib = Path("/usr/lib/x86_64-linux-gnu/libcrypto.so.3")
    if (lib.is_file() and ssl.OPENSSL_VERSION_INFO >= (3, 5) and not lib.stat().st_mode & 0o022
            and (lib.stat().st_uid == 0 or not os.access(lib, os.W_OK))):
        os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(lib)
    sys.path.insert(0, str(root / "app"))
    from follower import main as run
    return run()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ImportError, ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps(dict(status="hold", signing=False, failures=[type(exc).__name__])))
        raise SystemExit(2)
