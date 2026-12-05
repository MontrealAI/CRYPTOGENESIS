"""Validate the ecosystem register and optionally reproduce its pinned Git blob digests."""

import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import urlsplit

SCHEMA = "sovereign.ecosystem-completeness/v1"
MAX_BYTES = 512 * 1024
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
STAGES = {
    "MISSING", "RESEARCH", "IMPLEMENTED", "QUALIFIED", "MERGED", "PUBLISHED",
    "OPERATIONAL", "INDEPENDENTLY VERIFIED",
}
EVIDENCE_REQUIRED = {
    "IMPLEMENTED": "source",
    "QUALIFIED": "qualification",
    "MERGED": "source",
    "PUBLISHED": "artifact",
    "OPERATIONAL": "operation",
    "INDEPENDENTLY VERIFIED": "external-acceptance",
}
CORE_ROWS = {
    "native-consensus", "native-time", "native-monetary", "treasury", "erc20-read", "erc20-factory",
    "erc20-lifecycle",
    "erc721", "erc1155", "erc6909", "digital-provenance", "names", "native-identity", "did-credentials",
    "escrow", "vaults", "credit", "exchange", "marketplace", "native-governance", "oracle-infrastructure",
    "ethereum-execution", "external-asset-bridges", "native-sdk", "desktop-linux", "desktop-macos",
    "desktop-windows", "mobile-ux", "device-custody", "authenticated-data", "agijob-manager",
    "autogenesis", "productive-commissioning", "ecosystem-composition", "ecosystem-superiority",
}
ASSURANCE = {"NONE", "REPRODUCIBLE", "SEPARATE_TECHNICAL", "EXTERNAL_INDEPENDENCE"}
KINDS = {"baseline", "source", "qualification", "artifact", "operation", "external-acceptance"}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def identifiers(value, label):
    require(isinstance(value, dict) and value and all(ID.fullmatch(key) for key in value), f"invalid {label}")
    return value


def text(value, label):
    require(isinstance(value, str) and value.strip(), f"empty or invalid {label}")


def digest(value, size, label):
    require(isinstance(value, str) and re.fullmatch(f"[a-f0-9]{{{size}}}", value), f"invalid {label}")


def https(value, label):
    text(value, label)
    parts = urlsplit(value)
    require(parts.scheme == "https" and parts.hostname and not parts.username, f"{label} requires public HTTPS")


def positive_number(value, label):
    require(type(value) is int and value > 0, f"invalid {label}")


def list_of_text(value, label):
    require(isinstance(value, list) and value and len(value) == len(set(value)), f"invalid list {label}")
    for entry in value:
        text(entry, label)


def read_unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON field {key}")
        result[key] = value
    return result


def validate(record):
    require(record["schema"] == SCHEMA, "unknown register schema")
    text(record["scope"], "register scope")
    stage_definitions = record["stage_definitions"]
    require(set(stage_definitions) == STAGES, "incorrect stage definitions")
    for definition in stage_definitions.values():
        text(definition, "stage definition")

    base = record["baseline"]
    date.fromisoformat(base["observed_montreal_date"])
    https(base["repository"], "canonical repository")
    digest(base["canonical_main"], 40, "canonical main")
    digest(base["main_tree"], 40, "canonical tree")
    release = base["immutable_release"]
    positive_number(release["id"], "release ID")
    positive_number(release["asset_count"], "release asset count")
    digest(release["source"], 40, "release source")
    require(re.fullmatch(r"sovereign-testnet-v[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+", release["tag"]), "invalid valueless tag")
    for label in ("manifest", "attestation"):
        value = release[label]
        https(value["url"], label)
        digest(value["sha256"], 64, label)
        positive_number(value["size_bytes"], label)

    refs = identifiers(record["references"], "references")
    evidence = identifiers(record["evidence"], "evidence IDs")
    for label, reference in refs.items():
        text(reference["title"], label)
        https(reference["url"], label)
    for label, artifact in evidence.items():
        https(artifact["url"], label)
        digest(artifact["source"], 40, f"{label} source")
        kind = artifact["kind"]
        require(kind in KINDS, f"invalid evidence kind for {label}")
        if kind in {"operation", "qualification", "external-acceptance"}:
            text(artifact["scope"], f"{label} scope")
        if kind == "artifact":
            require((artifact["source"], artifact["tag"], artifact["release_id"]) ==
                    (release["source"], release["tag"], release["id"]), f"{label} differs from the enrolled release")
            digest(artifact["sha256"], 64, f"{label} digest")
            positive_number(artifact["size_bytes"], f"{label} size")
        if kind == "source" or "path" in artifact:
            location = PurePosixPath(artifact["path"])
            require(location.parts and not location.is_absolute() and ".." not in location.parts,
                    f"invalid source path for {label}")
            digest(artifact["git_blob"], 40, f"{label} git blob")
            digest(artifact["sha256"], 64, f"{label} digest")
        if kind == "operation":
            https(artifact["endpoint"], f"{label} endpoint")
        if kind == "external-acceptance":
            text(artifact["organization"], f"{label} independent organization")
        if kind == "external-acceptance" or "receipt_sha256" in artifact:
            digest(artifact["receipt_sha256"], 64, f"{label} receipt")

    categories = Counter()
    stages = Counter()
    seen = set()
    for row in record["capabilities"]:
        label = row["id"]
        require(isinstance(label, str) and ID.fullmatch(label) and label not in seen, f"duplicate or invalid capability {label}")
        seen.add(label)
        stage = row["status"]
        require(stage in STAGES, f"invalid stage for {label}")
        require(row["assurance"] in ASSURANCE, f"invalid assurance for {label}")
        for field in ("category", "accountable_role", "title", "scope"):
            text(row[field], f"{label} {field}")
        for field in ("references", "evidence", "gaps", "invariants", "journey", "acceptance", "operating_requirements"):
            list_of_text(row[field], f"{label} {field}")
        require(set(row["references"]) <= refs.keys() and set(row["evidence"]) <= evidence.keys(),
                f"unresolved references or evidence for {label}")
        linked = [evidence[ref] for ref in row["evidence"]]
        kinds = {item["kind"] for item in linked}
        if stage in EVIDENCE_REQUIRED:
            require(EVIDENCE_REQUIRED[stage] in kinds, f"{label} lacks evidence for {stage}")
        if stage == "MERGED":
            require(any(item["kind"] == "source" and item["source"] in {base["canonical_main"], release["source"]}
                        for item in linked), f"{label} lacks source in canonical history")
        if stage == "MISSING":
            require(row["assurance"] == "NONE", f"{label} claims assurance for missing scope")
        require((stage == "INDEPENDENTLY VERIFIED") == (row["assurance"] == "EXTERNAL_INDEPENDENCE"),
                f"{label} misstates independent assurance")
        categories[row["category"]] += 1
        stages[stage] += 1

    require(CORE_ROWS <= seen, f"missing baseline rows: {', '.join(sorted(CORE_ROWS - seen))}")
    require(evidence["main-tree"]["source"] == base["canonical_main"]
            and evidence["main-tree"]["tree"] == base["main_tree"], "baseline source record differs")
    return {"capabilities": len(seen), "categories": dict(categories), "stages": dict(stages)}


def verify_git(record, checkout):
    def git(*args):
        return subprocess.check_output(["git", "--no-lazy-fetch", "-C", str(checkout), *args], timeout=15)

    base = record["baseline"]
    require(git("rev-parse", f"{base['canonical_main']}^{{tree}}").decode().strip() == base["main_tree"],
            "canonical tree digest mismatch")
    verified = 0
    for label, artifact in record["evidence"].items():
        if "path" not in artifact:
            continue
        ref = f"{artifact['source']}:{artifact['path']}"
        require(git("rev-parse", ref).decode().strip() == artifact["git_blob"], f"{label} Git blob mismatch")
        require(hashlib.sha256(git("show", ref)).hexdigest() == artifact["sha256"], f"{label} SHA-256 mismatch")
        verified += 1
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("--git-repository", type=Path, help="also check local exact Git objects without downloading assets")
    args = parser.parse_args()
    try:
        with args.register.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "register exceeds its byte limit")
        record = json.loads(raw, object_pairs_hook=read_unique)
        result = validate(record)
        result["verified_git_blobs"] = verify_git(record, args.git_repository) if args.git_repository else None
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Register verification failed: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
