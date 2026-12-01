"""Inspect an independently pinned public consensus comparison archive."""

from argparse import ArgumentParser
import gzip
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from qualification.nanoda_aggregate import BASELINE, CANDIDATE, LEAN, commitments, verify_manifest

CONSENSUS_EXPORT = "e8a266e520e86425886ec81c0b838b3a9ec0159b83001d787007460ee94ba1dc"
WRONG_TERM = "87b83ba56f5a23aad623e24dbe0afc73fe77d4cb5b5c98e4dbf6c738661ea541"


def extract_public(archive_path, destination):
    with ZipFile(archive_path) as archive:
        members = archive.infolist()
        if len(members) > 128 or sum(item.file_size for item in members) > 24 * 1024 * 1024:
            raise ValueError("consensus archive exceeds its review envelope")
        seen = set()
        for member in members:
            relative = PurePosixPath(member.filename)
            if (relative.is_absolute() or ".." in relative.parts or member.filename in seen
                    or relative.as_posix() != member.filename.rstrip("/")
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("unexpected path in consensus archive")
            seen.add(member.filename)
            if member.is_dir():
                continue
            path = destination / member.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(archive.read(member))


def audit(archive_path):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        extract_public(archive_path, root)
        manifest = verify_manifest(root)
        hashes = commitments(root / "tool-commitments.txt")
        receipt = json.loads((root / "requalification.json").read_bytes())
        historical = json.loads((Path(__file__).resolve().parents[1] /
                                 "evidence/evolution-cross-round-kernels.json").read_bytes())
        with gzip.open(root / "consensus/export.ndjson.gz", "rb") as proof:
            raw = proof.read(8 * 1024 * 1024 + 1)
        if (len(raw) != historical["export_bytes"]
                or not sha256(raw).hexdigest() == CONSENSUS_EXPORT == historical["export_sha256"] == receipt["input_sha256"]
                or receipt["verdict"] != "pass" or receipt["theorems"] != historical["targets"]
                or receipt["declarations"] != historical["declarations_checked"]):
            raise ValueError("consensus statements or export differ from the historical commitment")
        for key, cases in receipt["checkers"].items():
            for case, row in cases.items():
                if row["expected_observed"] is not True:
                    raise ValueError(f"archive contains a failed control: {key} {case}")
                expected_input = WRONG_TERM if case == "wrong-term" else CONSENSUS_EXPORT
                if row["input_sha256"] != expected_input:
                    raise ValueError("comparison does not bind the historical control")
                for suffix in ("stdout", "stderr"):
                    raw_log = (root / f"{key}-{case}.{suffix}").read_bytes()
                    if sha256(raw_log).hexdigest() != row[f"{suffix}_sha256"]:
                        raise ValueError("checker transcript differs from comparison receipt")
        diagnostics = {}
        for checker in hashes:
            lines = (root / f"{checker}-wrong-term.stderr").read_text().splitlines()
            diagnostics[checker] = [line for line in lines if "panicked at" in line or "assertion failed" in line]
        assertion = "assertion failed: self.def_eq(u, v)"
        if any(lines.count(assertion) != 1 for lines in diagnostics.values()):
            raise ValueError("wrong-term diagnoses disagree")
        resource_files = sorted(root.glob("*.resources"))
        resources = {item.stem: [line.strip() for line in item.read_text().splitlines()
                                if re.match(r"\s*(User time|System time|Elapsed|Maximum resident set size)", line)]
                     for item in resource_files}
        raw_tools = (root / "tool-commitments.txt").read_text().splitlines()
        cargo_locks = {revision: next(line.split()[0] for line in raw_tools if f"/nanoda-{revision}/Cargo.lock" in line)
                       for revision in (BASELINE, CANDIDATE)}
        return {
            "schema": "cryptogenesis.nanoda-consensus-audit.v1",
            "verdict": "pass",
            "run_identity": json.loads((root / "job.json").read_text()),
            "manifest_sha256": manifest,
            "source_revisions": {"baseline": BASELINE, "candidate": CANDIDATE},
            "tool_sha256": {"lean": LEAN, **hashes},
            "cargo_lock_sha256": cargo_locks, "comparison": receipt,
            "diagnostics": diagnostics, "resources": resources, "production_authority": False,
        }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    options = parser.parse_args()
    print(json.dumps(audit(options.archive), sort_keys=True))


if __name__ == "__main__":
    main()
