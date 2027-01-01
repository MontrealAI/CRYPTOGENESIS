"""Install into a new owner-only directory. This script does not retrieve any dependencies."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys


def install(destination):
    if os.name != "posix" or sys.version_info < (3, 12):
        raise ValueError("use Python 3.12+ on a supported POSIX host")
    source = Path(__file__).resolve().parent
    manifest = source / "NATIVE-TEST.json"
    raw = manifest.read_bytes()
    record = json.loads(raw)
    if record["schema"] != "omega.native.installation.v1":
        raise ValueError("wrong manifest")
    target = destination.absolute()
    os.umask(0o077)
    target.mkdir(mode=0o700)
    try:
        for name, expected in record["files"].items():
            path = source / name
            if path.is_symlink() or path.resolve() != path or not path.resolve().is_relative_to(source):
                raise ValueError("invalid input path")
            blob = path.read_bytes()
            if sha256(blob).hexdigest() != expected:
                raise ValueError("source digest mismatch")
            output = target / path.relative_to(source)
            output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with output.open("xb") as f:
                f.write(blob)
        (target / "NATIVE-TEST.json").write_bytes(raw)
        launcher = target / "omega-follow"
        command = [sys.executable, "-IB", str(target / "launch.py")]
        launcher.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n', encoding="utf-8")
        launcher.chmod(0o700)
        result = subprocess.run([str(launcher), "doctor"], stdout=subprocess.PIPE, check=True)
        print(result.stdout.decode("ascii").strip())
    except BaseException:
        shutil.rmtree(target)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    try:
        install(parser.parse_args().destination)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Installation stopped ({type(exc).__name__}). Check the package, host and new destination.\n")
