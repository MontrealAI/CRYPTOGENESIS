"""Run the unchanged software-key four-peer desktop wallet fixture on installed RC9."""
import argparse
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rehearse as lab


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--run-software-test", action="store_true", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    lab.require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,
                "use CPython 3.12 -ISB")
    lab.HELPERS["rc7_validator/wallet_roundtrip.py"] = "2cc06b7193f4e7ba1044d54a20f765ca9eb6bbe3c2d41218e797d193e05893c0"
    with TemporaryDirectory(dir="/tmp") as tmp:
        node = lab.install(Path(tmp) / "installed", args.source, args.wheel)
        subprocess.run([sys.executable, "-ISB", node.HERE / "wallet_roundtrip.py"],
                       env={"HOME": tmp, "PATH": os.defpath, "LANG": "C.UTF-8"}, check=True)


if __name__ == "__main__":
    main()
