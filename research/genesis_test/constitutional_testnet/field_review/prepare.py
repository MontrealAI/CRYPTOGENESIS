"""Stage the reviewed TEST checks outside both source trees and installed wheels."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys

HERE = Path(__file__).resolve().parent
FIELD = Path("qualification/v888_evidence")
CUSTODY = Path("qualification/test_fleet/recovery/custody.py")


def checked(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing regular file " + path.name)
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("source mismatch " + path.name)
    return data


def stage(rc, light, output):
    pins = json.loads((HERE / "pins.json").read_text(encoding="utf8"))
    sources = {name: checked(rc / FIELD / name, digest)
               for name, digest in pins["before"].items()}
    patch = checked(HERE / "field.patch", pins["patch"])
    cold = {name: checked(HERE / name, digest) for name, digest in pins["cold"].items()}
    cold["lab_custody.py"] = checked(light / CUSTODY, pins["custody"])
    for parent in (rc, light):
        if output.resolve().is_relative_to(parent.resolve()):
            raise ValueError("choose a new directory outside both checkouts")
    output.mkdir(mode=0o700)
    field = output / "field"
    field.mkdir(mode=0o700)
    for name, data in sources.items():
        (field / name).write_bytes(data)
    run(["git", "apply", "--no-index", "-p1", "--whitespace=error-all", "-"],
        input=patch, cwd=field, check=True)
    for name, digest in pins["after"].items():
        checked(field / name, digest)
    recovery = output / "recovery"
    recovery.mkdir(mode=0o700)
    for name, data in cold.items():
        (recovery / name).write_bytes(data)
    print("Staged isolated checks | live qualification HOLD | authorization NONE")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: prepare.py RC3_CHECKOUT LIGHT_CHECKOUT NEW_DIRECTORY")
    stage(*map(Path, sys.argv[1:]))
