"""Exact unsigned R3.10 review and direct R3.8 lineage. Keep the matrix private."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind import sha
from bind32 import need
from bind34 import inspect_review
import bind35
import bind38

PIN = "80913062a4cea2aababa2c2df90fb09f95d33e56ca534957453d1ddb56978e63"
PDF = "b17efd20499819f70dbb5cd2adf2e69bc09fac417e435386581b7d3f822c8e50"
AURARCHY = "31013c49e980b29e99586d317f2ee9263d7c807fc742047a1118a7a488bb45f9"
SUPPLIED38 = "f704f25e283a71785b2eaaea2ec54bf4dc739bd7c8dc865bcf289f6a260d8a69"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.10 commitment")
    pins = inspect_review(package, expected, True, matrix, r310=True)
    need(pins["pdf"] == PDF and pins["predecessor"] == bind38.PIN, "lineage")
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        need(sha(archive.read("AURARCHY-Omega-EN-reference.pdf")) == AURARCHY, "design reference")
        need(sha(archive.read("R3.8-user-supplied.pdf")) == SUPPLIED38, "supplied R3.8 PDF")
        old = Path(tmp) / "prior.zip"
        old.write_bytes(archive.read("R3.8-original-review.zip"))
        bind38.qualify(old, bind38.PIN)
        for digest in (PIN, bind38.PIN):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.8 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    bind35.link(matrix)
    return pins


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
