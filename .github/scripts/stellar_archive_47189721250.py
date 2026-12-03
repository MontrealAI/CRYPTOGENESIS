"""Read-only reconciliation of this single hosted history and its independently chosen source pins."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


REPO = "MontrealAI/CRYPTOGENESIS"
RUN = 47189721250
TARGET = "10bd8cbb7bf87c378c50fb04249a17857829d410"
TAG = "stellar-state-evidence-2026-12-03-run-47189721250"
DATA = Path(__file__).resolve().parents[2] / "docs/evidence/stellar-49152-run-47189721250"
SUMS = "fc797ac0c2e8b33bf4862251067689950f4946f1804986695537840e19fae631"
WHEEL = "cryptogenesis_omega-0.1.0-py3-none-any.whl"
LIMIT = 64 * 1024**2
PRIVATE = re.compile(rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|"(?:private_pem|private_key|secret_key|mnemonic|seed_phrase|recovery_phrase)"\s*:', re.I)
SHARD = re.compile(r"seals/[0-9]{5}\.jsonl\.gz")
PAGE = re.compile(r"snapshot/pages/[0-9a-f]{96}-[0-9a-f]{96}\.json")
META = {"genesis.json", "head.json", "certification.json", "balance-proof.json", "state-waves.json", "snapshot/manifest.json"}
META |= {f"waves/{i}.json" for i in range(1, 4)} | {f"refusals/{i:02}.json" for i in range(1, 9)}
SMALL = {
    "head": {"fresh-head.json"},
    "producer": {"archive.json", WHEEL, "fresh-native-cold.json", "producer-commitments.txt"},
    "cold": {"installed-source-profile.json", "keyless-recovery.json", "native-cold.json",
             "qualification.json", "runner-boots.txt", "unpacked.json"}}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_trace():
    require(sha(DATA / "SHA256SUMS") == SUMS, "incorrect archival checksum list")
    sums = dict(line.split("  ")[::-1] for line in (DATA / "SHA256SUMS").read_text().splitlines())
    for name in ("TRACE.json", "README-EN.md", "README-FR.md"):
        require(sha(DATA / name) == sums[name], "archival guide or provenance differs")
    trace = json.loads((DATA / "TRACE.json").read_bytes())
    for a in trace["artifacts"]:
        require(sums[a["name"] + ".zip"] == a["digest"].removeprefix("sha256:"), "published artifact pins differ")
    return trace


def identity(trace, run, jobs, artifacts, lookup_detail=None):
    require(all(run[k] == v for k, v in trace["run"].items()) and run["repository"]["id"] == 1478386594
            and run["head_repository"]["id"] == 1478386594, "original workflow identity or success differs")
    require(jobs["total_count"] == len(jobs["jobs"]) == 2, "both original jobs are required")
    fields = ("id", "run_id", "run_attempt", "name", "status", "conclusion", "head_sha", "started_at", "completed_at")
    enrolled = {j["id"]: j for j in trace["jobs"]}
    for j in jobs["jobs"]:
        require(j["id"] in enrolled and all(j.get(k) == enrolled[j["id"]].get(k) for k in fields)
                and j["conclusion"] == "success", "original job execution differs")
    require({j["id"] for j in jobs["jobs"]} == set(enrolled), "original job roster differs")
    expected = {a["id"]: a for a in trace["artifacts"]}
    require(artifacts["total_count"] == len(artifacts["artifacts"]) == 4
            and {a["id"] for a in artifacts["artifacts"]} == set(expected), "original artifact roster differs")
    for a in artifacts["artifacts"]:
        enrolled = expected[a["id"]]
        fields = ("id", "name", "size_in_bytes", "digest", "expired")
        require(not a["expired"] and all(a[k] == enrolled[k] for k in fields),
                "source artifact identity or availability differs")
        run_identity = a.get("workflow_run")
        if run_identity is None:
            require(lookup_detail is not None, "artifact registry omits the original workflow identity")
            detail = lookup_detail(a["id"])
            require(all(detail.get(k) == a[k] for k in fields), "artifact detail conflicts with the complete registry")
            run_identity = detail.get("workflow_run")
        require(run_identity == enrolled["workflow_run"], "source artifact workflow identity differs")


_spec = importlib.util.spec_from_file_location("stellar_archive_http", Path(__file__).with_name("stellar_archive_http.py"))
_http = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_http)


def gh(endpoint, *, absent=False, output=None):
    return _http.request_github(REPO, endpoint, missing=absent, stream=output,
                                accept=_http.download_media(endpoint) if output is not None else "application/vnd.github+json")


def check_wrapper(path, artifact):
    require(path.stat().st_size == artifact["size_in_bytes"]
            and sha(path) == artifact["digest"].removeprefix("sha256:"), "original wrapper bytes differ: " + path.name)


def read_small(directory, trace):
    gathered = {}
    for role, names in SMALL.items():
        a, = [a for a in trace["artifacts"] if a["name"] == f"stellar-49152-{role}-{RUN}-1"]
        path = directory / (a["name"] + ".zip")
        check_wrapper(path, a)
        with ZipFile(path) as z:
            require(len(z.infolist()) == len(names) and set(z.namelist()) == names
                    and all(i.file_size <= 3 * 1024**2 for i in z.infolist()), "nonpublic or unrecognized receipt member")
            gathered.update({name: z.read(name) for name in names})
    raw_head = gathered["fresh-head.json"]
    pin = json.loads(raw_head)
    frozen = trace["qualification"]
    require(hashlib.sha256(raw_head).hexdigest() == frozen["head_sha256"] and pin == trace["head"] == frozen["head"]
            and pin["height"] == 7032, "terminal pin differs")
    get = lambda name: json.loads(gathered[name])
    require(get("qualification.json") == frozen and frozen["accounts"] == 49152 and frozen["financial_authority"] is False
            and frozen["stable_native_receipts_identical"] is True, "cold qualification differs")
    for name, field in (("native-cold.json", "cold_receipt_sha256"), ("keyless-recovery.json", "snapshot_receipt_sha256")):
        require(hashlib.sha256(gathered[name]).hexdigest() == frozen[field], "cold receipt differs")
    original = importlib.util.spec_from_file_location("original_stellar_receipt", Path(__file__).with_name("stellar_full_receipt.py"))
    checks = importlib.util.module_from_spec(original)
    original.loader.exec_module(checks)
    producer, consumer = get("fresh-native-cold.json"), get("native-cold.json")
    for row in (producer, consumer):
        checks.check_campaign(row, pin, "full")
    require(checks.stable(producer) == checks.stable(consumer), "separately executed native results differ")
    require(get("keyless-recovery.json")["accounts"] == 49152 and get("keyless-recovery.json")["head"] == pin,
            "keyless snapshot differs")
    boots = dict(n.split("=") for n in gathered["runner-boots.txt"].decode().splitlines())
    c = dict(n.split("=") for n in gathered["producer-commitments.txt"].decode().splitlines())
    require(set(boots.values()) == {c["boot_sha256"], "ba08bcb8ad5f1e49be535800b9c7f84d16c9f8852f9a094ffe7bbb18e2172745"}
            and len(set(boots.values())) == 2 and c["producer_attempt"] == "1"
            and c["head_sha256"] == frozen["head_sha256"] and c["archive_sha256"] == trace["native_archive"]["sha256"]
            and hashlib.sha256(gathered[WHEEL]).hexdigest() == c["wheel_sha256"], "producer/receiver handoff differs")
    native = trace["native_archive"]
    require(get("archive.json") == {"archive_bytes": native["bytes"], "expanded_bytes": native["expanded_bytes"],
            "file": native["filename"], "head": pin, "members": native["members"], "schema": "stellar.native-state-wave-archive.v1",
            "sha256": native["sha256"]} and get("unpacked.json") == {"head": pin, "members": native["members"], "sha256": native["sha256"]},
            "native archive inventory differs")


def check_history(wrapper, expected, pin, native_source, *, account_targets=(32776, 40960, 49152)):
    with TemporaryDirectory(dir=wrapper.parent) as tmp:
        local = Path(tmp) / "native.zip"
        with ZipFile(wrapper) as z:
            require(z.namelist() == [expected["filename"]], "history wrapper contains other material")
            member, = z.infolist()
            require(member.file_size == expected["bytes"], "native archive length differs")
            with z.open(member) as source, local.open("xb") as dest:
                shutil.copyfileobj(source, dest, 2**20)
        require(sha(local) == expected["sha256"], "native history digest differs")
        with ZipFile(local) as z:
            names = z.namelist()
            require(len(names) == len(set(names)) == expected["members"] and META <= set(names)
                    and all(PAGE.fullmatch(n) or SHARD.fullmatch(n) for n in set(names) - META)
                    and sum(i.file_size for i in z.infolist()) == expected["expanded_bytes"]
                    and all(i.file_size <= LIMIT for i in z.infolist()), "invalid native public inventory or size")
            shards = sorted(n for n in names if SHARD.fullmatch(n))
            require(shards and shards == [f"seals/{i:05d}.jsonl.gz" for i in range(len(shards))]
                    and any(PAGE.fullmatch(n) for n in names), "missing native shards or page objects")
            height = 0
            for info in z.infolist():
                if SHARD.fullmatch(info.filename):
                    count = 0
                    with z.open(info) as compressed, gzip.GzipFile(fileobj=compressed) as raw:
                        while line := raw.readline(2 * 1024**2 + 2):
                            count += 1
                            require(count <= 256 and len(line) <= 2 * 1024**2 + 1 and line.endswith(b"\n")
                                    and not PRIVATE.search(line), "invalid or private public seal record")
                    require(count, "empty certificate shard")
                    height += count
                else:
                    require(not PRIVATE.search(z.read(info)), "private native material in public record")
            report = json.loads(z.read("state-waves.json"))
            require(height == pin["height"] and json.loads(z.read("head.json")) == pin == report["head"]
                    and report["source"] == native_source and report["targets"] == list(account_targets),
                    "actual complete history, enrollment or head differs")


def collect(work):
    trace = load_trace()
    work.mkdir(parents=True, exist_ok=False)
    # Before expiry the original run is authoritative. Its first collection needs no new release to exist.
    first_expiry = min(datetime.fromisoformat(a["expires_at"]) for a in trace["artifacts"])
    public = datetime.now(timezone.utc) >= first_expiry
    if public:
        released = gh("releases/tags/" + TAG, absent=True)
        require(released is not None and released["draft"] is False, "original retention has elapsed and no published archival copy is available")
        ref = gh("git/ref/tags/" + TAG)
        require(released["tag_name"] == TAG and released["target_commitish"] == TARGET and released["prerelease"] is True
                and ref["ref"] == "refs/tags/" + TAG and ref["object"]["type"] == "commit"
                and ref["object"]["sha"] == TARGET, "published archival tag differs")
        found = gh(f"releases/{released['id']}/assets?per_page=100")
        assets = {a["name"]: a for a in found}
        require(len(assets) == len(found) == 8, "published archival asset roster differs")
    else:
        prefix = f"actions/runs/{RUN}"
        registry = gh(prefix + "/artifacts?per_page=100")
        identity(trace, gh(prefix + "/attempts/1"), gh(prefix + "/attempts/1/jobs?per_page=100"),
                 registry, lookup_detail=lambda artifact_id: gh(f"actions/artifacts/{artifact_id}"))
    for a in trace["artifacts"]:
        name = a["name"] + ".zip"
        path = work / name
        endpoint = f"releases/assets/{assets[name]['id']}" if public else f"actions/artifacts/{a['id']}/zip"
        with path.open("xb") as stream:
            gh(endpoint, output=stream)
        check_wrapper(path, a)
    read_small(work, trace)
    check_history(work / f"stellar-49152-history-{RUN}-1.zip", trace["native_archive"], trace["head"], trace["native_source"])
    print("Verified all four original wrappers, two native results, 7,032 sealed blocks, 49,152 accounts and public inventory.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    collect(parser.parse_args().destination)
