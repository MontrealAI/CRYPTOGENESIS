"""Route publisher revisions to the exact public assurance checks that depend on them."""

from hashlib import sha256 as digest
import json
import re

from .codec import canonical
from .frontier_change import body
from .research_storage import retain
from .source_monitor import checked_receipt
from .threat_graph import affected, node

NANODA_BASELINE = "0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929"
EXPORTER_BASELINE = "076e8e57707e813375e8f9da8bf989799ace9680"
REVISION = re.compile(r"[0-9a-f]{40}")
VERSION = re.compile(r"(\d{1,3})\.(\d{1,3})\.(\d{1,3})")

PINS = {
    "nanoda_publisher_ref": ("nanoda", NANODA_BASELINE, "master"),
    "lean_exporter_publisher_ref": ("lean4export", EXPORTER_BASELINE, "master"),
    "lean_publisher_release": ("lean", "4.34.1", "v"),
    "openssl_publisher_releases": ("openssl", "3.5.9", "openssl-"),
    "libsodium_publisher_release": ("libsodium", "1.0.18", ""),
}

GRAPH = {
    **{component: node("verification-component") for component, _, _ in PINS.values()},
    "public-proof-export": node("intermediate", "lean", "lean4export"),
    "consensus-lean-kernel": node("assurance", "lean"),
    "lattice-lean-kernel": node("assurance", "lean", "public-proof-export"),
    "consensus-nanoda": node("assurance", "nanoda", "public-proof-export"),
    "lattice-nanoda": node("assurance", "nanoda", "public-proof-export"),
    "native-signer-correspondence": node("assurance", "openssl", "lean"),
    "historical-provider-replay": node("assurance", "openssl", "libsodium"),
    "native-peer-tls-qualification": node("assurance", "openssl"),
    "historical-hosted-artifact-integrity": node("assurance"),
}

CHECKS = {
    "consensus-lean-kernel": "frozen-consensus-replay",
    "lattice-lean-kernel": "frozen-lattice-replay",
    "consensus-nanoda": "frozen-consensus-replay",
    "lattice-nanoda": "frozen-lattice-replay",
    "native-signer-correspondence": "frozen-signer-vectors",
    "historical-provider-replay": "pinned-public-archive-replay",
    "native-peer-tls-qualification": "valueless-peer-transport",
}
GRAPH_SHA256 = digest(canonical(GRAPH)).hexdigest()
SCHEMA = "cryptogenesis.assurance-requalification.v1"


def version(value, prefix, suffix=""):
    if type(value) is not str or not value.startswith(prefix) or not value.endswith(suffix):
        return None
    return VERSION.fullmatch(value.removeprefix(prefix).removesuffix(suffix))


def publisher_revision(name, raw):
    """Project publisher metadata onto immutable revisions or stable release identifiers."""
    selected, _, marker = PINS[name]
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        return None
    if selected in ("nanoda", "lean4export"):
        if type(value) is not dict or value.get("ref") != "refs/heads/" + marker:
            return None
        target = value.get("object")
        if type(target) is not dict or target.get("type") != "commit":
            return None
        commit = target.get("sha")
        return commit if type(commit) is str and REVISION.fullmatch(commit) else None
    rows = value if selected == "openssl" else [value]
    if type(rows) is not list or len(rows) > 20:
        return None
    versions = []
    for row in rows:
        if type(row) is not dict or row.get("draft") is not False or row.get("prerelease") is not False:
            continue
        match = version(row.get("tag_name"), marker, "-RELEASE" if selected == "libsodium" else "")
        if match:
            candidate = tuple(map(int, match.groups()))
            if selected != "openssl" or candidate[:2] == (3, 5):
                versions.append(candidate)
    return ".".join(map(str, max(versions))) if versions else None


def qualification_scope(components):
    if not components or not set(components) <= {component for component, _, _ in PINS.values()}:
        raise ValueError("requalification must cite a registered verification component")
    closure = affected(GRAPH, components)
    claims = sorted(name for name, entry in GRAPH.items() if entry["kind"] == "assurance")
    selected = [claim for claim in claims if claim in closure]
    return {
        "candidate_requires_requalification": selected,
        "unaffected_claims": [claim for claim in claims if claim not in closure],
        "bounded_checks": sorted({CHECKS[claim] for claim in selected}),
    }


def observed_revision(observer, name, row):
    if row.get("status") != "observed" or "payload_sha256" not in row:
        return None
    if row["payload_sha256"] != row.get("sha256"):
        raise ValueError("publisher body differs from observer digest")
    raw = body(observer / "source-bodies", row["sha256"], row["bytes"])
    return publisher_revision(name, raw)


def queue_observation(observer, state, observation, record):
    """Queue immutable, advisory work from an already verified source receipt."""
    rows = record["sources"]
    loaded = {}
    jobs = []
    for name, (component, pin, _) in PINS.items():
        current = rows.get(name, {})
        revision = observed_revision(observer, name, current)
        if revision is None or revision == pin:
            continue
        before = current.get("last_observed_receipt")
        prior_revision = None
        if before:
            if before not in loaded:
                loaded[before] = checked_receipt(observer, before)
            previous = loaded[before]["sources"].get(name, {})
            prior_revision = observed_revision(observer, name, previous)
        if revision == prior_revision:
            continue
        report = {
            "schema": SCHEMA,
            "status": "awaiting-pinned-candidate",
            "approval_authority": False,
            "source": name,
            "observation": observation,
            "publisher_body_sha256": current["sha256"],
            "component": component,
            "qualified_pin": pin,
            "previous_publisher_value": prior_revision,
            "publisher_value": revision,
            "graph_sha256": GRAPH_SHA256,
            "historical_evidence": "preserved",
            **qualification_scope([component]),
        }
        jobs.append({"component": component, "request": retain(state / "requalifications", report)})
    return jobs
