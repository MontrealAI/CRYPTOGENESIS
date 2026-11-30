"""Public-archive assurance studies with a retained, scope-bound verifier instrument."""

from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import stat
import tempfile
from time import perf_counter_ns
from types import ModuleType
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .archive import verify_archive
from .codec import canonical, loads
from .crypto import OpenSSLCrypto, _sodium
from .research import EVIDENCE_SCHEMA, PROPOSAL_SCHEMA, ResearchJournal

UPSTREAM_COMMIT = "edbbbbe5c20e1bc8a61b599c6419c3727ba2f368"
UPSTREAM_FILE = "flywheel/retention.py"
UPSTREAM_SHA256 = "7d7587fd11bffebc7b4ab6a1118eda0a899094099949434722d1254e630973c7"
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_CALLS = 4096
HEX = re.compile(r"[a-f0-9]{64}\Z")
CHECKS = ("valid_history", "truncated_history", "wrong_checkpoint", "changed_signature")
SCHEMA = "cryptogenesis.research.archive-signatures.v1"
PACKAGE = Path(__file__).resolve().parent
PUBLIC_SOURCES = {
    "nist_fips_204": "https://csrc.nist.gov/pubs/fips/204/final",
    "nist_fips_205": "https://csrc.nist.gov/pubs/fips/205/final",
    "nist_ir_8610": "https://csrc.nist.gov/pubs/ir/8610/final",
    "nist_sp_800_208": "https://csrc.nist.gov/pubs/sp/800/208/final",
    "ietf_composite_signatures": "https://datatracker.ietf.org/doc/rfc10073/",
}
MAX_SOURCE_BYTES = 768 * 1024
SOURCE_SCHEMA = "cryptogenesis.research.source-observations.v1"


class VerificationBudgetExceeded(ValueError):
    """The study exhausted its configured number of fresh verification calls."""


class NoRedirect(HTTPRedirectHandler):
    """The observation pass follows only exact predeclared URLs."""

    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def object_digest(value):
    return sha256(canonical(value))


def read_bounded(path, limit):
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
            raise ValueError("research input must be a bounded regular file")
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("research input is empty or too large")
    return raw


def directory(path):
    if path.is_symlink():
        raise ValueError("research state directories cannot be symbolic links")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def retain(root, data):
    root = directory(root)
    payload = canonical(data)
    identity = sha256(payload)
    final = root / (identity + ".json")
    fd, temporary = tempfile.mkstemp(prefix=".record-", dir=root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, final)
        except FileExistsError:
            if read_bounded(final, len(payload)) != payload:
                raise ValueError("retained record fails content verification")
        descriptor = os.open(root, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return identity


def retained(root, receipt):
    if type(receipt) is not str or HEX.fullmatch(receipt) is None:
        raise ValueError("use an independently retained SHA-256 receipt")
    content = read_bounded(root / (receipt + ".json"), 512 * 1024)
    if sha256(content) != receipt:
        raise ValueError("retained record fails content verification")
    return loads(content)


def fetch_public_source(url):
    if url not in PUBLIC_SOURCES.values():
        raise ValueError("source is outside the research allowlist")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, headers={"User-Agent": "CRYPTOGENESIS-public-source-observer/1.0"})
    try:
        with opener.open(request, timeout=10) as response:
            data = response.read(MAX_SOURCE_BYTES + 1)
    except HTTPError as error:
        error.close()
        return {"status": "unavailable", "error": f"HTTP {error.code}"}
    except (OSError, URLError):
        return {"status": "unavailable", "error": "HTTPS retrieval did not complete"}
    if not data or len(data) > MAX_SOURCE_BYTES:
        return {"status": "unavailable", "error": "response is empty or exceeds the source budget"}
    return {"status": "observed", "sha256": sha256(data), "bytes": len(data)}


def observe_sources(state, previous=None, *, fetch=fetch_public_source):
    store = directory(state) / "source-observations"
    earlier = retained(store, previous) if previous is not None else None
    if earlier is not None and (
        type(earlier) is not dict or earlier.get("schema") != SOURCE_SCHEMA
        or type(earlier.get("sources")) is not dict
    ):
        raise ValueError("previous receipt is not a source observation")
    known = earlier["sources"] if earlier is not None else {}
    observed = {}
    for identifier, url in PUBLIC_SOURCES.items():
        observation = fetch(url)
        previous_row = known.get(identifier, {})
        if observation["status"] != "observed":
            change = "unavailable"
        elif previous_row.get("status") != "observed":
            change = "first_observation"
        elif observation["sha256"] == previous_row.get("sha256"):
            change = "same_bytes"
        else:
            change = "review_source_change"
        observed[identifier] = {"url": url, **observation, "change": change}
    result = {
        "schema": SOURCE_SCHEMA,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prior_receipt": previous,
        "sources": observed,
        "authority": "Public source byte observations for human review. No release or signing authority.",
    }
    result["receipt_sha256"] = retain(store, result)
    return result


def signature_identity(algorithm, public_key, signature, message):
    fields = (algorithm.encode("ascii"), public_key.encode("ascii"),
              signature.encode("ascii"), message)
    digest = hashlib.sha256(b"CRYPTOGENESIS/research/verification-memo/v1\x00")
    for field in fields:
        digest.update(len(field).to_bytes(8, "big"))
        digest.update(field)
    return digest.hexdigest()


class ObservedVerifier:
    """Instrument only the archive verifier; count fresh calls and exact matches."""

    def __init__(self, backend, seed=()):
        self.backend = backend
        self.seed = frozenset(seed)
        self.verified = set(seed)
        self.calls = 0
        self.hits = 0
        self.retained_hits = 0

    def validate_public_key(self, algorithm, public_key):
        return self.backend.validate_public_key(algorithm, public_key)

    def verify(self, algorithm, public_key, signature, message):
        identity = signature_identity(algorithm, public_key, signature, message)
        if identity in self.verified:
            self.hits += 1
            self.retained_hits += identity in self.seed
            return True
        self.calls += 1
        if self.calls > MAX_CALLS:
            raise VerificationBudgetExceeded("research verification call budget exceeded")
        accepted = self.backend.verify(algorithm, public_key, signature, message)
        if accepted:
            self.verified.add(identity)
        return accepted


def environment(backend):
    sodium_version = _sodium().sodium_version_string
    sodium_version.argtypes = []
    sodium_version.restype = ctypes.c_char_p
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "openssl_version": backend.version,
        "openssl_binary": sha256(read_bounded(Path(backend.binary), 32 * 1024 * 1024)),
        "libsodium_version": sodium_version().decode("ascii"),
        "verifier_code": {
            name: sha256(read_bounded(PACKAGE / name, 512 * 1024))
            for name in ("archive.py", "crypto.py", "ledger.py", "codec.py", "frontier_research.py")
        },
    }


def status(ledger):
    return {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
            "state_sha256": object_digest(ledger.state)}


def seed_record(archive, checkpoint, state, scope, verifier):
    confirmed = verify_archive(archive, checkpoint=checkpoint, crypto=verifier)
    if not confirmed.height:
        raise ValueError("the research workload requires a nonempty certified history")
    record = {
        "schema": SCHEMA, "scope": scope, "first_cycle": status(confirmed),
        "accepted_signature_inputs": sorted(verifier.verified), "backend_calls": verifier.calls,
    }
    return retain(state / "receipts", record), record


def load_seed(state, receipt, scope):
    record = retained(state / "receipts", receipt)
    if type(record) is not dict:
        raise ValueError("retained instrument is not an object")
    fingerprints = record.get("accepted_signature_inputs")
    if (record.get("schema") != SCHEMA or record.get("scope") != scope
            or type(fingerprints) is not list or not 1 <= len(fingerprints) <= MAX_CALLS
            or any(type(item) is not str or not HEX.fullmatch(item) for item in fingerprints)
            or fingerprints != sorted(set(fingerprints))):
        raise ValueError("retained instrument does not match this archive, checkpoint and verifier")
    return record


def upstream_retention(checkout, state, receipt, scope):
    """Invoke only the reviewed, digest-pinned FRONTIER Ω retention module."""
    blob = read_bounded(checkout / UPSTREAM_FILE, 64 * 1024)
    if sha256(blob) != UPSTREAM_SHA256:
        raise ValueError("FRONTIER Ω retention source differs from its reviewed pin")
    module = ModuleType("pinned_frontier_retention")
    exec(compile(blob, UPSTREAM_FILE, "exec"), module.__dict__)
    instrument_path = "cryptogenesis/frontier_research.py"
    conditions = {"archive": scope["archive"], "checkpoint": scope["checkpoint"],
                  "verifier": scope["environment"]}
    evidence = {
        "instrument": {"path": instrument_path, "sha256": scope["instrument"]},
        "applicability": {
            "schema_version": 1, "conditions": conditions, "uncertainty": "Bounded local replay",
            "assumptions": ["A separately retained receipt and unchanged trusted verifier dependencies"],
            "failures": [],
        },
        "generative_operator": {"language": "Regenesis-replay-v1", "program": {"receipt_sha256": receipt}},
        "provenance": {"producer": "CRYPTOGENESIS", "frontier_commit": UPSTREAM_COMMIT},
        "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
        "costs": {"authority": "read-only public archive"}, "exposure": [], "supersedes": [],
    }
    records = directory(state / "frontier-retention") / receipt
    identity = module.store(records, evidence)
    matching = module.retrieve(records, {"schema_version": 1, "conditions": conditions}, PACKAGE.parent)
    if not any(item["id"] == identity for item in matching["records"]):
        raise ValueError("FRONTIER Ω did not recover the scoped instrument")
    return {"upstream_revision": UPSTREAM_COMMIT, "source_sha256": UPSTREAM_SHA256,
            "retained_record_sha256": identity}


def fixtures(directory_path, raw, checkpoint):
    parts = raw.splitlines(keepends=True)
    if len(parts) < 3:
        raise ValueError("research requires one or more certified archive blocks")
    changed = loads(parts[1])
    for signatures in changed["certificate"].values():
        algorithm, signature = next(iter(signatures.items()))
        signatures[algorithm] = ("B" if signature[0] == "A" else "A") + signature[1:]
        break
    inputs = {
        "valid_history": (raw, checkpoint),
        "truncated_history": (b"".join(parts[:-1]), checkpoint),
        "wrong_checkpoint": (raw, {**checkpoint, "block_id": "0" * 96 + ":" + "0" * 96}),
        "changed_signature": (parts[0] + canonical(changed) + b"\n" + b"".join(parts[2:]), checkpoint),
    }
    result = {}
    for label, (data, anchor) in inputs.items():
        path = directory_path / (label + ".jsonl")
        path.write_bytes(data)
        result[label] = (path, anchor)
    return result


def study(cases, verifier):
    start = perf_counter_ns()
    outcomes = {}
    for label, (path, checkpoint) in cases.items():
        try:
            confirmed = verify_archive(path, checkpoint=checkpoint, crypto=verifier)
            outcomes[label] = {"accepted": True, "state": status(confirmed)}
        except VerificationBudgetExceeded:
            raise
        except ValueError:
            outcomes[label] = {"accepted": False}
    return {"outcomes": outcomes, "OpenSSL_signature_verifications": verifier.calls,
            "memo_hits": verifier.hits, "retained_hits": verifier.retained_hits,
            "elapsed_ns": perf_counter_ns() - start}


def run(archive, checkpoint, state, *, receipt=None, frontier_source=None, retain_only=False):
    if receipt is not None and retain_only:
        raise ValueError("retaining a new seed and consuming an existing receipt are separate operations")
    state = directory(state)
    raw = read_bounded(archive, MAX_ARCHIVE)
    anchor = loads(read_bounded(checkpoint, 4096))
    backend = OpenSSLCrypto()
    context = environment(backend)
    scope = {"archive": sha256(raw), "checkpoint": object_digest(anchor),
             "environment": object_digest(context), "instrument": context["verifier_code"]["frontier_research.py"]}
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-frontier-") as path:
        work = Path(path)
        copy = work / "archive.jsonl"
        copy.write_bytes(raw)
        if receipt is None:
            receipt, record = seed_record(copy, anchor, state, scope, ObservedVerifier(backend))
        else:
            record = load_seed(state, receipt, scope)
        result = {"first_cycle": record["first_cycle"], "seed_backend_calls": record["backend_calls"],
                  "receipt_sha256": receipt}
        if frontier_source is not None:
            result["frontier_retention"] = upstream_retention(frontier_source, state, receipt, scope)
        if retain_only:
            return result
        record = load_seed(state, receipt, scope)
        cases = fixtures(work, raw, anchor)
        policy = object_digest({"scope": scope, "real_baseline_verification": True,
                                "cache_requires_trusted_receipt": True})
        artifacts = {mode: object_digest({"instrument": scope["instrument"], "mode": mode})
                     for mode in ("baseline", "candidate")}
        proposal = {
            "schema": PROPOSAL_SCHEMA, "title": "Reuse exact authenticated signature work across archive assurance cycles",
            "hypothesis": "Avoid at least 30 percent of fresh signature verifications in the successor mandate.",
            "baseline_rationale": "Complete native archive replay with an in-process memo of successful exact signature checks, starting empty on the new mandate.",
            "baseline": {"artifact_sha256": artifacts["baseline"], "security_policy_sha256": policy},
            "candidate": {"artifact_sha256": artifacts["candidate"], "security_policy_sha256": policy},
            "workload_sha256": object_digest({"scope": scope, "cases": list(cases)}),
            "acceptance": {"objective": {"metric": "openssl_verifications", "direction": "lower",
                                         "min_improvement_bps": 3000},
                           "guardrails": [], "required_security_cases": list(CHECKS)},
        }
        journal = ResearchJournal(state / "research-journal.jsonl")
        proposal_id = journal.create(proposal)["proposal_id"]
        observations = {
            "baseline": study(cases, ObservedVerifier(OpenSSLCrypto())),
            "candidate": study(cases, ObservedVerifier(OpenSSLCrypto(), record["accepted_signature_inputs"])),
        }
    evidence = {}
    expected = {"valid_history": {"accepted": True, "state": record["first_cycle"]},
                **{case: {"accepted": False} for case in CHECKS if case != "valid_history"}}
    for role, value in observations.items():
        log = retain(state / "observations", {"environment": context, "role": role, "observation": value,
                                              "seed_receipt": receipt if role == "candidate" else None})
        evidence[role] = {
            "artifact_sha256": artifacts[role], "security_policy_sha256": policy,
            "workload_sha256": proposal["workload_sha256"], "environment_sha256": scope["environment"],
            "run_log_sha256": log, "measurement_kind": "observed",
            "metrics": {"openssl_verifications": value["OpenSSL_signature_verifications"]},
            "security_cases": {case: value["outcomes"][case] == outcome for case, outcome in expected.items()},
        }
    evaluation = journal.evaluate(proposal_id, {
        "schema": EVIDENCE_SCHEMA, "proposal_id": proposal_id, **evidence,
        "notes": "One public history and a checkpoint supplied by the operator. Local receipt integrity and unchanged trusted verifier dependencies are assumed. No deployment or signing authority.",
    })
    result.update(second_cycle=observations, proposal_id=proposal_id,
                  evaluation_id=evaluation["record_id"], decision=evaluation["payload"]["decision"])
    result["report_sha256"] = retain(state / "reports", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--retain-only", action="store_true")
    parser.add_argument("--receipt", help="SHA-256 retained through a trusted channel from the first cycle")
    parser.add_argument("--frontier-source", type=Path, help="local checkout with reviewed FRONTIER Ω retention source")
    parser.add_argument("--observe-sources", action="store_true", help="observe the fixed public research sources once")
    parser.add_argument("--previous-observation", help="optional trusted source receipt for byte comparison")
    args = parser.parse_args(argv)
    if args.observe_sources:
        if any((args.archive, args.checkpoint, args.receipt, args.frontier_source, args.retain_only)):
            parser.error("source observation and archive assurance are separate modes")
        result = observe_sources(args.state, args.previous_observation)
    else:
        if not args.archive or not args.checkpoint or args.previous_observation is not None:
            parser.error("archive assurance requires --archive and --checkpoint")
        result = run(args.archive, args.checkpoint, args.state, receipt=args.receipt,
                     frontier_source=args.frontier_source, retain_only=args.retain_only)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("decision", {}).get("status", "review-ready") == "review-ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
