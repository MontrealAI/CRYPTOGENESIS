"""Exact unsigned private candidate. Never admit an operator from document bytes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind32 import need
from bind34 import inspect_review
import bind37
import bind35

PIN = "47258a2fc2182faea07820570e8f67e20b2a2d982a6f2f91009ec9a59d5a9ede"
PDF = "560d5cf4db4d82282d17a7d842015eef0a0fa4c44523e4799fee195b174fbdaa"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.8 commitment")
    pins = inspect_review(package, expected, True, matrix, r38=True)
    need(pins["pdf"] == PDF and pins["predecessor"] == bind37.PIN, "lineage")
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        old = Path(tmp) / "prior.zip"
        old.write_bytes(archive.read("R3.7-original-review.zip"))
        bind37.qualify(old, bind37.PIN)
        for digest in (PIN, bind37.PIN):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.7 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    bind35.link(matrix)
    return pins


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
