"""Stage only public CometBFT qualification proofs and locked provenance."""

from __future__ import annotations

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import stat

SHA = re.compile(r"[0-9a-f]{40}\Z")
PUBLIC_FILES = (
    "admission.json", "ledger.jsonl", "orderer-genesis.json",
    "progress.json", "rejections.json", "report.json",
)
MAX_PUBLIC_FILE = 8 * 1024 * 1024


def _public_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_PUBLIC_FILE:
        raise ValueError(f"expected bounded regular public evidence file: {path}")
    return path


def _copy(source, target):
    restricted = _public_file(source)
    shutil.copyfile(restricted, target)


def stage(run, build, output, *, validators, commit, system_packages, source_root):
    if not SHA.fullmatch(commit) or validators not in (4, 7):
        raise ValueError("invalid exact-head commit or validator cohort")
    public = run / "public"
    proofs = public / "proofs"
    for directory in (public, proofs):
        if not stat.S_ISDIR(directory.lstat().st_mode):
            raise ValueError("only real public evidence directories may be staged")
    report = json.loads(_public_file(public / "report.json").read_bytes())
    checks = report.get("checks", [])
    if (report.get("schema") != "cryptogenesis.comet-orderer-qualification.v1"
            or report.get("status") != "passed" or report.get("orderer_validator_count") != validators
            or report.get("native_validator_count") != validators or report.get("native_height") != 3
            or len(checks) < 13 or any(item.get("passed") is not True for item in checks)):
        raise ValueError("positive CometBFT qualification report is missing")
    height = report.get("orderer_third_envelope_height")
    if type(height) is not int or not 1 <= height <= 1000:
        raise ValueError("invalid proof archive range")
    expected = {f"{index:08d}.json" for index in range(1, height + 1)}
    if {item.name for item in proofs.iterdir()} != expected:
        raise ValueError("the public proof directory is not the complete ordered evidence range")

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in PUBLIC_FILES:
        _copy(public / name, output / name)
    (output / "proofs").mkdir(mode=0o700)
    for name in sorted(expected):
        _copy(proofs / name, output / "proofs" / name)
    (output / "build").mkdir(mode=0o700)
    for name in ("provenance.txt", "SHA256SUMS"):
        _copy(build / name, output / "build" / name)
    for name in ("go.mod", "go.sum"):
        _copy(source_root / "qualification" / "comet-orderer" / name, output / "build" / name)
    _copy(system_packages, output / "build" / "system-packages.txt")
    (output / "exact-head.txt").write_text(commit + "\n", encoding="ascii")

    checksum = []
    for file in sorted(output.rglob("*")):
        if file.is_file():
            with file.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            checksum.append(f"{digest}  {file.relative_to(output).as_posix()}\n")
    (output / "ARTIFACT-SHA256SUMS").write_text("".join(checksum), encoding="ascii")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--validators", type=int, choices=(4, 7), required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--system-packages", type=Path, required=True)
    args = parser.parse_args(argv)
    stage(args.run, args.build, args.output, validators=args.validators, commit=args.commit,
          system_packages=args.system_packages, source_root=Path(__file__).resolve().parents[1])


if __name__ == "__main__":
    main()
