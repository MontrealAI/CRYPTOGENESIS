"""Coordinate two disposable LIGHT qualification jobs through same-run artifacts."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import ZipFile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def boot():
    return sha256(Path("/proc/sys/kernel/random/boot_id").read_bytes()).hexdigest()


def run():
    return [os.environ[k] for k in ("GITHUB_REPOSITORY", "GITHUB_SHA",
                                     "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")]


def api(path):
    return subprocess.check_output(["gh", "api", "--method", "GET", path], timeout=20)


def fetch(label, filename, limit):
    repo, _, rid, attempt = run()
    require(repo == "MontrealAI/CRYPTOGENESIS" and rid.isdecimal() and attempt.isdecimal(), "run context")
    name = label + "-" + attempt
    deadline = time.monotonic() + 540
    while time.monotonic() < deadline:
        try:
            data = json.loads(api(f"repos/{repo}/actions/runs/{rid}/artifacts?name={name}"))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            time.sleep(5)
            continue
        rows = data["artifacts"]
        if not rows:
            time.sleep(5)
            continue
        require(len(rows) == data["total_count"] == 1, "ambiguous artifact")
        row, = rows
        aid = row["id"]
        require(type(aid) is int and aid > 0 and row["name"] == name and row["expired"] is False
                and row["workflow_run"]["id"] == int(rid)
                and 0 < row["size_in_bytes"] < limit + 4096, "artifact metadata")
        try:
            raw = api(f"repos/{repo}/actions/artifacts/{aid}/zip")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            time.sleep(5)
            continue
        require(time.monotonic() < deadline, "artifact wait expired")
        require(len(raw) == row["size_in_bytes"] and
                row["digest"] == "sha256:" + sha256(raw).hexdigest(), "archive digest")
        with ZipFile(BytesIO(raw)) as archive:
            item, = archive.infolist()
            require(item.filename == filename and 0 < item.file_size < limit, "archive member")
            return raw, archive.read(item), aid
    raise TimeoutError("same-run handoff unavailable")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["ready", "await-ready", "observe"])
    cli.add_argument("label")
    cli.add_argument("path", type=Path)
    cli.add_argument("--member")
    cli.add_argument("--limit", type=int, choices=[16, 32])
    cli.add_argument("--zip", action="store_true")
    args = cli.parse_args()
    require(re.fullmatch("[a-z][a-z0-9-]{1,48}", args.label), "artifact label")
    os.umask(0o077)
    if args.action == "ready":
        with args.path.open("xb") as out:
            out.write(json.dumps({"run": run(), "boot": boot()}, sort_keys=True).encode())
    elif args.action == "await-ready":
        _, data, _ = fetch(args.label, "observer-ready.json", 1024)
        row = json.loads(data)
        require(type(row) is dict and set(row) == {"run", "boot"} and row["run"] == run()
                and isinstance(row["boot"], str) and re.fullmatch("[0-9a-f]{64}", row["boot"])
                and row["boot"] != boot(), "observer identity")
        print("PASS distinct observer prepared before proof generation")
    else:
        require(args.member and args.limit, "archive input")
        raw, member, aid = fetch(args.label, args.member, args.limit << 20)
        with args.path.open("xb") as out:
            out.write(raw if args.zip else member)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print(f"id={aid}", f"digest={sha256(member).hexdigest()}", sep="\n", file=out)
        print("PASS verified exact ZIP before replay")


if __name__ == "__main__":
    main()
