"""Exact unsigned review only. Private matrix stays alongside the private receipt."""
import json
from pathlib import Path
import sys
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bind32 import need
from bind34 import inspect_review, qualify as predecessor

PIN = "df9db39a1a4041a0dca8c3ae2a74529099ee1e6a24cb81676bbf8f5be9f80ad1"


def qualify(package, expected, matrix=None):
    need(expected == PIN, "wrong R3.5 commitment")
    pins = inspect_review(package, expected, True, matrix)
    with TemporaryDirectory() as tmp, ZipFile(package) as z:
        old = Path(tmp) / "prior.zip"
        old.write_bytes(z.read("R3.4-original-review.zip"))
        predecessor(old, pins["predecessor"])
        for digest in (expected, pins["predecessor"]):
            try:
                qualify(old, digest)
            except ValueError as exc:
                print("R3.4 refused", exc, file=sys.stderr)
            else:
                raise ValueError("predecessor accepted")
    link(matrix)
    return pins


def link(matrix):
    if matrix is not None:
        ids = {r["case_id"] for r in matrix["cases"]}
        for row in matrix["clauses"]:
            links = []
            for item in re.split("[,;]", row["case_links"]):
                if item == "R3.1/F01–F11 (see case references)":
                    links.extend(f"R3.1/F{i:02}" for i in range(1, 12))
                else:
                    links.append(item)
            need(set(links) <= ids, "unresolved case")
            row["resolved_cases"] = list(dict.fromkeys(links))
        for row in matrix["cases"]:
            row["linked_clauses"] = [c["clause"] for c in matrix["clauses"]
                                     if row["case_id"] in c["resolved_cases"]]


if __name__ == "__main__":
    matrix = {}
    pins = qualify(Path(sys.argv[1]), sys.argv[2], matrix)
    Path(sys.argv[3]).write_text(json.dumps(dict(matrix, pins=pins), indent=2))
    print(json.dumps(pins, sort_keys=True, indent=2))
