"""Retain an archive instrument, exit, and qualify a successor in a new process."""

import argparse
import json
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "checkpoint", "state", "frontier-source"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    command = [sys.executable, "-m", "cryptogenesis.sovereign_research"]
    for name, value in vars(args).items():
        command.extend(["--" + name.replace("_", "-"), value])
    retained = json.loads(subprocess.check_output([*command, "--phase", "retain"], text=True))
    subprocess.run([*command, "--phase", "compare", "--receipt", retained["seed_receipt"],
                    "--setup-receipt", retained["setup_receipt"]], check=True)


if __name__ == "__main__":
    main()
