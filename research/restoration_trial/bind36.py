"""Exact unsigned private candidate. Never admit an operator from document bytes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind32 import need
from bind34 import inspect_review
import bind35

PIN = "d6811f11d0223de027d334e880073aeec055229336c788696eca1322848ad069"
PDF = "ba3442355b925cfced18e39ee3b7067f88a5bdb0fbe1526cbe4f7a4a0e33cb25"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.6 commitment")
    pins = inspect_review(package, expected, True, matrix, r36=True)
    need(pins["pdf"] == PDF and pins["predecessor"] == bind35.PIN, "lineage")
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        old = Path(tmp) / "prior.zip"
        old.write_bytes(archive.read("R3.5-original-review.zip"))
        bind35.qualify(old, bind35.PIN)
        for digest in (PIN, bind35.PIN):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.5 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    bind35.link(matrix)
    return pins


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
