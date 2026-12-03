"""Reproduce the two scoped public deliveries from exact historical Git objects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HISTORY = "5e05719bff622346e18e5e739d41135dea5f0440"
VERIFIER = "f3ae6ff0ae3a81116262f3394e931bfa631c3fe5"
ISSUER = "MCowBQYDK2VwAyEAZ31wGDDuRw7hCCR6F0JRawl97FBTyWwOOZijr4TtsK0="
COMMISSION_SHA = "e970ac99d6200604dd3981245467743f317213fac34215f8f35930c98cd6cac6"
MANIFEST_SHA = "6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7"
BASE = "tests/fixtures/historical/"
OMIT = BASE + "regenesis-elliptic-curve--hash-based.jsonl.gz"
BUNDLE = "evidence/contribution-genesis/commission-0001"
HISTORICAL_REMOTE = "https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/" + HISTORY + "/"
HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    path.write_bytes(canonical(value) + b"\n")


def pins():
    return json.loads((HERE / "files.json").read_bytes())


def case_inventory(case):
    require(case in ("complete", "missing"), "unknown evidence delivery")
    return {name: value for name, value in pins().items() if name != OMIT or case == "complete"}


def build_support(repo, target):
    """Recreate only the small shared support file. Signed gzip histories are never duplicated."""
    inventory = pins()
    with ZipFile(target, "x") as archive:
        for name, expected in sorted(inventory.items()):
            source = HISTORY if name.startswith(BASE) else VERIFIER
            data = subprocess.check_output(["git", "-C", str(repo), "show", source + ":" + name])
            require(sha(data) == expected, "historical Git blob differs: " + name)
            if name.endswith(".jsonl.gz"):
                continue
            member = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def prepare(case, support, target, repo=None):
    inventory = case_inventory(case)
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    with ZipFile(support) as archive:
        expected = {name for name in inventory if not name.endswith(".jsonl.gz")}
        require(len(archive.namelist()) == len(expected) and set(archive.namelist()) == expected,
                "shared support member list differs")
        for name, expected_sha in inventory.items():
            if name in expected:
                data = archive.read(name)
            elif repo is not None:
                data = subprocess.check_output(["git", "-C", str(repo), "show", HISTORY + ":" + name])
            else:
                with urlopen(HISTORICAL_REMOTE + name, timeout=90) as source:
                    data = source.read(2_000_001)
            require(sha(data) == expected_sha, "historical input differs: " + name)
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    return sha(canonical(inventory))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build-support")
    build.add_argument("repo", type=Path)
    build.add_argument("output", type=Path)
    scoped = sub.add_parser("prepare")
    scoped.add_argument("case", choices=("complete", "missing"))
    scoped.add_argument("support", type=Path)
    scoped.add_argument("destination", type=Path)
    scoped.add_argument("--repo", type=Path)
    args = parser.parse_args()
    if args.command == "build-support":
        build_support(args.repo, args.output)
    else:
        print(prepare(args.case, args.support, args.destination, args.repo))
