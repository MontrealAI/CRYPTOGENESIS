"""Exact unsigned R3.11 review and direct R3.10 lineage. Keep the matrix private."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind import sha
from bind32 import need
from bind34 import inspect_review
import bind35
import bind310

PIN = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
PDF = "1a2265faa9061673e3cd28298d7c2f41f55ee2a5b9ccf28218aa663da7a1fc2f"
AURARCHY = "28488963dca44115918950fae09a87fba60e5d431e83129753f828fbba8f5415"
SUPPLIED310 = "864816430b4ab9d85889f3ae7d9387ec409a3f139ba45ba9c3499dfe24855313"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.11 commitment")
    pins = inspect_review(package, expected, True, matrix, r311=True)
    need(pins["pdf"] == PDF and pins["predecessor"] == bind310.PIN, "lineage")
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        need(sha(archive.read("AURARCHY-expanded-user-proposal.txt")) == AURARCHY, "design reference")
        need(sha(archive.read("R3.10-user-supplied.pdf")) == SUPPLIED310, "supplied R3.10 PDF")
        old = Path(tmp) / "prior.zip"
        old.write_bytes(archive.read("R3.10-original-review.zip"))
        bind310.qualify(old, bind310.PIN)
        for digest in (PIN, bind310.PIN):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.10 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    bind35.link(matrix)
    return pins


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
