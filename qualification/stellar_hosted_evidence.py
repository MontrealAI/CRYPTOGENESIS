"""Retain a canonical STELLAR workflow's attested register and its seven narrow public receipts."""

from argparse import ArgumentParser
from base64 import b64decode
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import re
import stat
import subprocess

from . import stellar_release_gate as gate
from .hosted_archive import copy_checked
from .testnet_prerelease import REPO, api

WORKFLOW = ".github/workflows/stellar-scale.yml"
MAX_BYTES = 8 * 1024 * 1024


def _files(source):
    gate.require(isinstance(source, str) and gate.SHA.fullmatch(source), "expected a trusted full source SHA")
    return {**{f"stellar-scale-{case}-{source}": f"receipts/{case}.json" for case in gate.CASES},
            f"stellar-qualified-register-{source}": "stellar-register.json",
            f"stellar-qualified-attestation-{source}": "stellar-register.sigstore.json"}


def _run(source, run_id):
    gate.require(type(run_id) is int and run_id > 0, "expected a positive GitHub run ID")
    run = api(f"actions/runs/{run_id}")
    gate.require((run["id"], run["head_sha"], run["head_branch"], run["status"], run["conclusion"], run["path"]) ==
                 (run_id, source, "main", "completed", "success", WORKFLOW) and
                 run["event"] in ("push", "workflow_dispatch") and
                 all(run[field]["full_name"] == REPO for field in ("repository", "head_repository")),
                 "run lacks successful canonical qualification for this exact source")
    return run


def _jobs(source, run_id):
    prefix = f"https://github.com/{REPO}/actions/runs/{run_id}/job/"
    pages = api(f"actions/runs/{run_id}/jobs?filter=latest&per_page=100", pages=True)
    jobs = [job for page in pages for job in page["jobs"]]
    expected = sorted([*(f"Valueless successor {case}" for case in gate.CASES), "register", "attest"])
    gate.require(sorted(job["name"] for job in jobs) == expected and len({job["id"] for job in jobs}) == len(jobs),
                 "required hosted campaign jobs or attestation are missing")
    for job in jobs:
        gate.require((job["run_id"], job["head_sha"], job["status"], job["conclusion"]) ==
                     (run_id, source, "completed", "success") and type(job["id"]) is int and job["id"] > 0
                     and job["html_url"] == prefix + str(job["id"]), "qualified job differs from exact run or source")
    return sorted([{key: job[key] for key in ("id", "name", "run_attempt", "html_url")} for job in jobs],
                  key=lambda item: item["name"])


def _extract(archive, target):
    with ZipFile(archive) as zipped:
        rows = zipped.infolist()
        gate.require(len(rows) == 1 and rows[0].filename == target.name and 0 < rows[0].file_size <= MAX_BYTES
                     and not rows[0].flag_bits & 1 and stat.S_IFMT(rows[0].external_attr >> 16) in (0, stat.S_IFREG),
                     "expected one regular bounded public artifact member")
        with target.open("xb") as stream:
            stream.write(zipped.read(rows[0]))


def _authenticated_run(bundle, run_id):
    # gh has already verified this DSSE statement and its SHA-256 subject.
    signed = json.loads(b64decode(gate.read(bundle)["dsseEnvelope"]["payload"], validate=True))
    gate.require(signed["predicateType"] == "https://slsa.dev/provenance/v1", "unexpected signature predicate")
    invocation = signed["predicate"]["runDetails"]["metadata"]["invocationId"]
    match = re.fullmatch(r"https://github\.com/" + re.escape(REPO) + r"/actions/runs/([1-9]\d*)/attempts/([1-9]\d*)",
                         invocation)
    gate.require(match and int(match[1]) == run_id, "attested register belongs to a different workflow run")
    return int(match[2])


def verify(directory, source, run_id, *, trusted_root=None):
    expected_files = _files(source)
    gate.require(type(run_id) is int and run_id > 0, "expected a positive GitHub run ID")
    for relative in expected_files.values():
        path = directory / relative
        gate.require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_BYTES,
                     "missing or invalid retained evidence member")
    register, bundle = (directory / name for name in ("stellar-register.json", "stellar-register.sigstore.json"))
    args = ["gh", "attestation", "verify", str(register), "--bundle", str(bundle), "--repo", REPO,
            "--signer-workflow", REPO + "/" + WORKFLOW, "--source-digest", source, "--source-ref", "refs/heads/main"]
    if trusted_root:
        args.extend(["--custom-trusted-root", str(trusted_root)])
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)
    attempt = _authenticated_run(bundle, run_id)
    with TemporaryDirectory() as work:
        rebuilt = Path(work) / "reconstructed.json"
        gate.register(directory / "receipts", source, rebuilt)
        gate.require(rebuilt.read_bytes() == register.read_bytes(), "receipts differ from the signed register")
    return {"source": source, "run": run_id, "attested_attempt": attempt, "receipts": len(gate.CASES),
            "register_sha256": gate.checksum(register)}


def collect(directory, source, run_id, *, trusted_root=None):
    files = _files(source)
    run = _run(source, run_id)
    jobs = _jobs(source, run_id)
    pages = api(f"actions/runs/{run_id}/artifacts?per_page=100", pages=True)
    gate.require(not directory.exists() and not directory.is_symlink(), "choose a new evidence directory")
    with TemporaryDirectory(dir=directory.parent) as work:
        stage = Path(work) / "snapshot"
        (stage / "receipts").mkdir(parents=True)
        origins = []
        for name, relative in files.items():
            matches = [r for page in pages for r in page["artifacts"] if r["name"] == name and not r["expired"]]
            gate.require(matches, "missing or expired certified artifact: " + name)
            # A rerun may retain multiple prior attempts. Select the latest transport
            # object. The signed register and attested run attempt authenticate content.
            row = max(matches, key=lambda entry: (entry["created_at"], entry["id"]))
            ident = row["id"]
            gate.require(type(ident) is int and ident > 0 and
                         (row["workflow_run"]["id"], row["workflow_run"]["head_sha"]) == (run_id, source)
                         and type(row["size_in_bytes"]) is int and 0 < row["size_in_bytes"] <= MAX_BYTES
                         and re.fullmatch("sha256:[0-9a-f]{64}", row["digest"]),
                         "artifact metadata differs from the trusted repository run")
            archive = Path(work) / f"{ident}.zip"
            cmd = ["gh", "api", f"repos/{REPO}/actions/artifacts/{ident}/zip"]
            with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process, process.stdout as stream, archive.open("xb") as out:
                copy_checked(stream, out, {"id": ident, "bytes": row["size_in_bytes"], "sha256": row["digest"][7:]})
                if process.wait() != 0:
                    raise subprocess.CalledProcessError(process.returncode, cmd)
            _extract(archive, stage / relative)
            origins.append({key: row[key] for key in ("id", "name", "digest", "size_in_bytes", "expires_at")})
        result = verify(stage, source, run_id, trusted_root=trusted_root)
        gate.require(result["attested_attempt"] == run["run_attempt"], "attestation is from another run attempt")
        gate.dump(stage / "transport.json", {"workflow": WORKFLOW, "repository": REPO,
                                            "run_url": f"https://github.com/{REPO}/actions/runs/{run_id}",
                                            "event": run["event"], "jobs": jobs, "artifacts": origins, **result})
        stage.rename(directory)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("collect", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source", required=True, help="full commit obtained through a trusted channel")
    parser.add_argument("--run", required=True, type=int, help="canonical Actions run ID")
    parser.add_argument("--trusted-root", type=Path, help="separately retained gh trusted_root.jsonl for offline verification")
    args = parser.parse_args()
    method = collect if args.action == "collect" else verify
    print(json.dumps(method(args.directory, args.source, args.run, trusted_root=args.trusted_root), sort_keys=True))


if __name__ == "__main__":
    main()
