"""Exact unsigned private candidate. Never admit an operator from document bytes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind32 import need
from bind34 import inspect_review
import bind36
import bind35

PIN = "b27cdab64ff8ee8fddd1c7387659eb80f2bd2a157453365e4407a5e7d24a0b4b"
PDF = "c8cde2b115227b143dc1ac2951873186bbc034942638b5e5b07b559fda58ee4c"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.7 commitment")
    pins = inspect_review(package, expected, True, matrix, r37=True)
    need(pins["pdf"] == PDF and pins["predecessor"] == bind36.PIN, "lineage")
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        old = Path(tmp) / "prior.zip"
        old.write_bytes(archive.read("R3.6-original-review.zip"))
        bind36.qualify(old, bind36.PIN)
        for digest in (PIN, bind36.PIN):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.6 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    bind35.link(matrix)
    return pins


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
