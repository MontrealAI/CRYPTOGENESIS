"""Replay the downloadable terminal Job evidence with an isolated installation and retained public pins."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

SOURCE = "28ba5691f94398a9b2c7e4df5b09f954b39c2e7f"
PRIOR = "3cd4377bb0c65587df09ceed83e7c65a2759f845"
INPUT_SHA = "4cde53f903a87f9f7180e394025bf49fa887011182b534884fe44e2c0ecf3b44"
AUDIT_SHA = "8f1786eb3b8130d86b7666191f19c01a9248b51edba8f0094d9d14eabf5b0518"
PINNED = {"terminal-cold.json": "e385ac89b40e529d842228aaa6bc2b4ee28c56db314c21bb4346e3ca0de080d7",
          "scale-cold.json": "97b2cbfa0a1bc9c2d5fc4d86b140d45fbfe00958682ab9c0eeffbe577155bcbb",
          "witness-cold.json": "3f131f78d59bb1260c7a5fcc7ecee40de18b033ebb3685b1421d41ecbc9f757d"}


def checksum(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--inputs", required=True, type=Path)
    ap.add_argument("--witness-script", required=True, type=Path)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--libcrypto", required=True, type=Path)
    args = ap.parse_args()
    inputs, witness, work = args.inputs.resolve(), args.witness_script.resolve(), args.work.resolve()
    if checksum(inputs) != INPUT_SHA or checksum(witness) != AUDIT_SHA:
        ap.error("downloaded inputs or supplementary consumer differ from the independently retained SHA-256")
    work.mkdir(mode=0o700)
    with ZipFile(inputs) as archive:
        members = json.loads(archive.read("manifest.json"))["members"]
        if sorted(archive.namelist()) != sorted([*members, "manifest.json"]):
            raise ValueError("unexpected public inputs")
        for key, expected in members.items():
            data = archive.read(key)
            if len(data) != expected["bytes"] or sha256(data).hexdigest() != expected["sha256"]:
                raise ValueError("input member differs from its authenticated manifest")
        archive.extractall(work)
    with ZipFile(work / "prior/issued-history.zip") as archive:
        archive.extractall(work / "prior")
    installed = work / "installed"
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--target", str(installed),
                    str(work / "tools/cryptogenesis_omega-0.1.0-py3-none-any.whl")], cwd=work, check=True)
    env = {**os.environ, "PYTHONPATH": str(installed), "PYTHONNOUSERSITE": "1"}
    jobs = {
        "terminal-cold.json": ["-m", "qualification.ordinary_job_archive", "verify", "terminal", "--pins", "pins/terminal.json", "--source", SOURCE],
        "scale-cold.json": ["-m", "qualification.ordinary_job_archive_scale", "verify", "scale", "--pins", "pins/scale.json", "--source", SOURCE],
        "legacy-cold.json": ["-m", "qualification.sponsor_bound_capacity", "verify", "prior/history", "--jobs", "257", "--head", "pins/prior-head.json", "--archive-head", "pins/prior-archived-head.json", "--source", PRIOR],
        "witness-cold.json": [str(witness), "terminal", "--pins", "pins/terminal.json"],
    }
    for name, command in jobs.items():
        with (work / name).open("wb") as stream:
            subprocess.run([sys.executable, "-P", *command, "--libcrypto", str(args.libcrypto.resolve())],
                           cwd=work, env=env, stdout=stream, check=True)
        if name in PINNED and checksum(work / name) != PINNED[name]:
            raise ValueError("replay produced a different deterministic result for " + name)
    legacy = json.loads((work / "legacy-cold.json").read_bytes())
    if (legacy["head"]["height"], legacy["cohort"], legacy["funded"], legacy["paid"], legacy["refunded"],
        legacy["native_fees"]) != (523, 257, 1090, 4, 1086, 1560):
        raise ValueError("predecessor disagrees with the retained independent economic result")
    result = {"input_sha256": INPUT_SHA, "verified_deterministic_sha256": PINNED,
              "prior_verified_blocks": 523, "prior_observed_receipt_sha256": checksum(work / "legacy-cold.json")}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
