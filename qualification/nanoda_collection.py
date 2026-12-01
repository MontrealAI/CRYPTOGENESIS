"""Collect exact-generation public workflow artifacts and independently evaluate the gate."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from qualification.nanoda_aggregate import PARTS, decide, file_hash
from qualification.nanoda_receipt_audit import extract_public

REPOSITORY = "MontrealAI/CRYPTOGENESIS"
POLL_SECONDS = 45
LIMIT_SECONDS = 10_800


def api(path):
    response = subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/actions/{path}"], timeout=45)
    return json.loads(response)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def overview(harness, run, attempt):
    records = api(f"runs/{run}/attempts/{attempt}/jobs?per_page=100")["jobs"]
    return {row["name"]: row["conclusion"] for row in records if row.get("head_sha") == harness}


def collect(out, lattice, consensus, *, limit=LIMIT_SECONDS):
    out.mkdir(parents=True, exist_ok=False)
    generations = {part: consensus if part == "consensus" else lattice for part in PARTS}
    previous = None
    deadline = monotonic() + limit
    while True:
        try:
            batches = {identity: overview(*identity) for identity in set(generations.values())}
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Evidence service unavailable: {type(error).__name__}", flush=True)
        else:
            statuses = {part: batches[identity].get(f"replay ({part})") for part, identity in generations.items()}
            if statuses != previous:
                write(out / "job-status.json", statuses)
                print(json.dumps(statuses, sort_keys=True), flush=True)
                previous = statuses
            if any(status not in (None, "success") for status in statuses.values()):
                raise ValueError("a required exact-generation job concluded unsuccessfully")
            if all(value == "success" for value in statuses.values()):
                break
        if monotonic() >= deadline:
            raise TimeoutError("required exact-generation jobs did not complete within the wait budget")
        sleep(POLL_SECONDS)

    artifacts = {}
    with TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for part, (_, run, attempt) in generations.items():
            name = f"nanoda-requalification-{part}-{run}-{attempt}"
            rows = api(f"runs/{run}/artifacts?name={name}&per_page=20")["artifacts"]
            matching = [row for row in rows if row["name"] == name and not row["expired"]]
            if len(matching) != 1:
                raise ValueError(f"missing unique original artifact: {part}")
            row, = matching
            digest = row["digest"]
            if not digest.startswith("sha256:") or not 0 < row["size_in_bytes"] < 24 * 1024 * 1024:
                raise ValueError(f"unexpected artifact commitment: {part}")
            archive = stage / f"{part}.zip"
            with archive.open("wb") as sink:
                subprocess.run(["gh", "api", f"repos/{REPOSITORY}/actions/artifacts/{row['id']}/zip"],
                               stdout=sink, timeout=120, check=True)
            if archive.stat().st_size != row["size_in_bytes"] or file_hash(archive) != digest.removeprefix("sha256:"):
                raise ValueError(f"original artifact failed digest and length verification: {part}")
            artifacts[part] = {"id": row["id"], "bytes": row["size_in_bytes"], "sha256": digest.removeprefix("sha256:")}
            member_directory = stage / part
            member_directory.mkdir()
            extract_public(archive, member_directory)
            summary = stage / part / "requalification.json"
            if summary.exists():
                (out / f"{part}.json").write_bytes(summary.read_bytes())
        write(out / "artifacts.json", artifacts)
        verdict = decide(stage, *lattice, consensus_generation=consensus)
    verdict["original_artifacts"] = artifacts
    write(out / "qualification.json", verdict)
    print(json.dumps(verdict, sort_keys=True), flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    for prefix in ("lattice", "consensus"):
        parser.add_argument(f"--{prefix}-head", required=True)
        parser.add_argument(f"--{prefix}-run", type=int, required=True)
        parser.add_argument(f"--{prefix}-attempt", type=int, default=1)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    collect(args.out, (args.lattice_head, args.lattice_run, args.lattice_attempt),
            (args.consensus_head, args.consensus_run, args.consensus_attempt))


if __name__ == "__main__":
    main()
