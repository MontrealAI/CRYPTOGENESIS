"""Bounded, advisory research records; no execution or protocol upgrade authority.

All measurements are caller-supplied observations.  Passing the mechanical review
gate does not establish independent reproduction, cryptographic security, or
permission to activate a candidate.  See docs/RESEARCH.md.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - the supported operating systems are POSIX.
    fcntl = None  # type: ignore[assignment]


PROPOSAL_SCHEMA = "cryptogenesis.research.proposal.v1"
EVIDENCE_SCHEMA = "cryptogenesis.research.evidence.v1"
JOURNAL_SCHEMA = "cryptogenesis.research.journal.v1"
MAX_DOCUMENT_BYTES = 256 * 1024
MAX_JOURNAL_BYTES = 16 * 1024 * 1024
MAX_RECORDS = 10_000
MAX_INTEGER = (1 << 63) - 1
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_NAME = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")


class ResearchError(ValueError):
    """Invalid research input, unavailable storage, or a damaged journal."""


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ResearchError("duplicate JSON field")
        result[key] = value
    return result


def _parse_int(text: str) -> int:
    if len(text) > 20:
        raise ResearchError("integer is outside the supported range")
    value = int(text)
    if not -MAX_INTEGER <= value <= MAX_INTEGER:
        raise ResearchError("integer is outside the supported range")
    return value


def _reject_number(_text: str) -> None:
    raise ResearchError("use integer measurements in explicit units; floats are forbidden")


def _bounded(value: Any, depth: int = 0) -> None:
    if depth > 16:
        raise ResearchError("document nesting is too deep")
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        if not -MAX_INTEGER <= value <= MAX_INTEGER:
            raise ResearchError("integer is outside the supported range")
        return
    if type(value) is str:
        if len(value) > 16_384:
            raise ResearchError("text field is too large")
        try:
            value.encode("utf-8")
        except UnicodeError as error:
            raise ResearchError("text is not valid UTF-8") from error
        return
    if type(value) is list:
        if len(value) > 512:
            raise ResearchError("list contains too many entries")
        for item in value:
            _bounded(item, depth + 1)
        return
    if type(value) is dict:
        if len(value) > 512 or any(type(key) is not str for key in value):
            raise ResearchError("invalid object fields")
        for key, item in value.items():
            if len(key) > 128:
                raise ResearchError("field name is too large")
            _bounded(key, depth + 1)
            _bounded(item, depth + 1)
        return
    raise ResearchError("document contains an unsupported value type")


def _canonical(value: Any) -> bytes:
    _bounded(value)
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_DOCUMENT_BYTES:
        raise ResearchError("document exceeds the byte limit")
    return encoded


def strict_json_loads(data: bytes | str) -> dict[str, Any]:
    """Decode one bounded object, rejecting duplicate fields and non-integers."""
    if type(data) is str:
        try:
            raw = data.encode("utf-8")
        except UnicodeError as error:
            raise ResearchError("input is not valid UTF-8") from error
    elif type(data) is bytes:
        raw = data
    else:
        raise ResearchError("JSON input must be bytes or text")
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise ResearchError("document exceeds the byte limit")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_int=_parse_int, parse_float=_reject_number,
                            parse_constant=_reject_number)
    except (ValueError, UnicodeError, RecursionError) as error:
        if isinstance(error, ResearchError):
            raise
        raise ResearchError("invalid JSON document") from error
    if type(result) is not dict:
        raise ResearchError("JSON root must be an object")
    _canonical(result)
    return result


def _fields(value: Any, names: set[str], label: str) -> dict[str, Any]:
    if type(value) is not dict or set(value) != names:
        raise ResearchError(f"{label} must contain exactly: {', '.join(sorted(names))}")
    return value


def _text(value: Any, label: str, maximum: int = 4000) -> str:
    if type(value) is not str or not value.strip() or len(value) > maximum:
        raise ResearchError(f"invalid {label}")
    if "PRIVATE KEY-----" in value or "-----BEGIN OPENSSH PRIVATE KEY" in value:
        raise ResearchError("private key material must not enter the research journal")
    return value


def _hash(value: Any, label: str) -> str:
    if type(value) is not str or _HEX.fullmatch(value) is None:
        raise ResearchError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _name(value: Any, label: str) -> str:
    if type(value) is not str or _NAME.fullmatch(value) is None:
        raise ResearchError(f"invalid {label}")
    return value


def _integer(value: Any, label: str, minimum: int = 0,
             maximum: int = MAX_INTEGER) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ResearchError(f"invalid {label}")
    return value


def _direction(value: Any) -> str:
    if type(value) is not str or value not in ("lower", "higher"):
        raise ResearchError("metric direction must be lower or higher")
    return value


def validate_proposal(proposal: dict[str, Any]) -> dict[str, Any]:
    """Return a detached validated proposal; the canonical bytes define its ID."""
    _canonical(proposal)
    _fields(proposal, {"schema", "title", "hypothesis", "baseline_rationale",
                       "baseline", "candidate", "workload_sha256", "acceptance"},
            "proposal")
    if proposal["schema"] != PROPOSAL_SCHEMA:
        raise ResearchError("unsupported proposal schema")
    _text(proposal["title"], "title", 160)
    _text(proposal["hypothesis"], "hypothesis")
    _text(proposal["baseline_rationale"], "baseline rationale")
    _hash(proposal["workload_sha256"], "workload_sha256")
    for role in ("baseline", "candidate"):
        _fields(proposal[role], {"artifact_sha256", "security_policy_sha256"}, role)
        for field in ("artifact_sha256", "security_policy_sha256"):
            _hash(proposal[role][field], f"{role}.{field}")
    acceptance = _fields(proposal["acceptance"],
                         {"objective", "guardrails", "required_security_cases"},
                         "acceptance")
    objective = _fields(acceptance["objective"],
                        {"metric", "direction", "min_improvement_bps"}, "objective")
    metric_names = {_name(objective["metric"], "objective metric")}
    _direction(objective["direction"])
    _integer(objective["min_improvement_bps"], "minimum improvement", 1, 1_000_000)
    if objective["direction"] == "lower" and objective["min_improvement_bps"] > 10_000:
        raise ResearchError("a lower-is-better objective cannot improve more than 100%")
    guardrails = acceptance["guardrails"]
    if type(guardrails) is not list or len(guardrails) > 32:
        raise ResearchError("invalid guardrails")
    for guardrail in guardrails:
        _fields(guardrail, {"metric", "direction", "max_regression_bps"}, "guardrail")
        name = _name(guardrail["metric"], "guardrail metric")
        if name in metric_names:
            raise ResearchError("a metric may appear only once in the acceptance criteria")
        metric_names.add(name)
        _direction(guardrail["direction"])
        _integer(guardrail["max_regression_bps"], "maximum regression", 0, 10_000)
    cases = acceptance["required_security_cases"]
    if type(cases) is not list or not 1 <= len(cases) <= 128:
        raise ResearchError("declare at least one required security case")
    for case in cases:
        _name(case, "security case")
    if len(set(cases)) != len(cases):
        raise ResearchError("required security cases must be distinct")
    return copy.deepcopy(proposal)


def proposal_id(proposal: dict[str, Any]) -> str:
    validated = validate_proposal(proposal)
    return hashlib.sha256(b"CRYPTOGENESIS/research/proposal/v1\x00" +
                          _canonical(validated)).hexdigest()


def _validate_run(run: Any, label: str) -> None:
    _fields(run, {"artifact_sha256", "security_policy_sha256", "workload_sha256",
                  "environment_sha256", "run_log_sha256", "measurement_kind",
                  "metrics", "security_cases"}, label)
    for field in ("artifact_sha256", "security_policy_sha256", "workload_sha256",
                  "environment_sha256"):
        _hash(run[field], f"{label}.{field}")
    if run["run_log_sha256"] is not None:
        _hash(run["run_log_sha256"], f"{label}.run_log_sha256")
    if type(run["measurement_kind"]) is not str or run["measurement_kind"] not in (
            "observed", "estimated"):
        raise ResearchError("measurement_kind must be observed or estimated")
    metrics = run["metrics"]
    if type(metrics) is not dict or len(metrics) > 64:
        raise ResearchError("invalid metrics")
    for name, value in metrics.items():
        _name(name, "metric name")
        _integer(value, "metric value")
    cases = run["security_cases"]
    if type(cases) is not dict or len(cases) > 256:
        raise ResearchError("invalid security case results")
    for name, passed in cases.items():
        _name(name, "security case")
        if type(passed) is not bool:
            raise ResearchError("security case results must be booleans")


def validate_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    _canonical(evidence)
    _fields(evidence, {"schema", "proposal_id", "baseline", "candidate", "notes"},
            "evidence")
    if evidence["schema"] != EVIDENCE_SCHEMA:
        raise ResearchError("unsupported evidence schema")
    _hash(evidence["proposal_id"], "proposal_id")
    _text(evidence["notes"], "evidence notes")
    _validate_run(evidence["baseline"], "baseline")
    _validate_run(evidence["candidate"], "candidate")
    return copy.deepcopy(evidence)


def evaluate_proposal(proposal: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    """Apply predeclared gates to supplied evidence without executing anything.

    Unsupported or malformed data raises ResearchError.  Well-formed evidence
    that is missing, incomparable, estimated, adverse, or insufficient is kept
    as an explicit abstention or rejection by ResearchJournal.evaluate().
    """
    proposal = validate_proposal(proposal)
    evidence = validate_evidence(evidence)
    expected_id = proposal_id(proposal)
    if evidence["proposal_id"] != expected_id:
        raise ResearchError("evidence is bound to a different proposal")
    safety: list[str] = []
    unknown: list[str] = []
    performance: list[str] = []
    baseline, candidate = evidence["baseline"], evidence["candidate"]
    if proposal["baseline"]["security_policy_sha256"] != proposal["candidate"]["security_policy_sha256"]:
        safety.append("proposal_changes_security_policy")
    if proposal["baseline"]["artifact_sha256"] == proposal["candidate"]["artifact_sha256"]:
        unknown.append("baseline_and_candidate_artifacts_are_identical")
    required_cases = proposal["acceptance"]["required_security_cases"]
    for role, run in (("baseline", baseline), ("candidate", candidate)):
        if run["artifact_sha256"] != proposal[role]["artifact_sha256"]:
            unknown.append(f"{role}_artifact_mismatch")
        if run["security_policy_sha256"] != proposal[role]["security_policy_sha256"]:
            safety.append(f"{role}_security_policy_mismatch")
        if run["workload_sha256"] != proposal["workload_sha256"]:
            unknown.append(f"{role}_workload_mismatch")
        if run["measurement_kind"] != "observed":
            unknown.append(f"{role}_measurements_not_observed")
        if run["run_log_sha256"] is None:
            unknown.append(f"{role}_run_log_missing")
        for case in required_cases:
            if case not in run["security_cases"]:
                unknown.append(f"{role}_security_case_missing:{case}")
        for case, passed in sorted(run["security_cases"].items()):
            if not passed:
                safety.append(f"{role}_security_case_failed:{case}")
    if baseline["environment_sha256"] != candidate["environment_sha256"]:
        unknown.append("measurement_environments_differ")
    comparisons: list[dict[str, Any]] = []
    criteria = [proposal["acceptance"]["objective"], *proposal["acceptance"]["guardrails"]]
    for position, criterion in enumerate(criteria):
        name = criterion["metric"]
        if name not in baseline["metrics"] or name not in candidate["metrics"]:
            unknown.append(f"metric_missing:{name}")
            continue
        before, after = baseline["metrics"][name], candidate["metrics"][name]
        gain = before - after if criterion["direction"] == "lower" else after - before
        basis_points = gain * 10_000 // before if before else None
        # Very small baselines can produce a ratio larger than the bounded JSON
        # integer range.  Keep the exact fraction and do not truncate the gate.
        if basis_points is not None and not -MAX_INTEGER <= basis_points <= MAX_INTEGER:
            basis_points = None
        comparison: dict[str, Any] = {
            "metric": name, "direction": criterion["direction"], "baseline": before,
            "candidate": after, "improvement_bps": basis_points,
            "improvement_ratio": {"numerator": gain, "denominator": before},
            "role": "objective" if position == 0 else "guardrail",
        }
        if position == 0:
            if before == 0:
                unknown.append("objective_baseline_is_zero")
                comparison["satisfied"] = None
            else:
                passed = gain * 10_000 >= before * criterion["min_improvement_bps"]
                comparison["satisfied"] = passed
                if not passed:
                    performance.append("objective_improvement_not_demonstrated")
        else:
            passed = gain * 10_000 >= -before * criterion["max_regression_bps"]
            comparison["satisfied"] = passed
            if not passed:
                performance.append(f"guardrail_regressed:{name}")
        comparisons.append(comparison)
    reasons = safety + unknown + performance
    if safety:
        status, recommendation = "needs-work", "retain-baseline"
    elif unknown:
        status, recommendation = "abstain", "no-comparison"
    elif performance:
        status, recommendation = "needs-work", "retain-baseline"
    else:
        status, recommendation = "review-ready", "independent-review"
    return {
        "phase": "evaluated", "status": status, "recommendation": recommendation,
        "reasons": reasons, "comparisons": comparisons,
        "evidence_assurance": "caller-supplied; not independently reproduced",
        "deployment_authorized": False,
    }


def _digest(domain: bytes, value: dict[str, Any]) -> str:
    return hashlib.sha256(domain + b"\x00" + _canonical(value)).hexdigest()


class ResearchJournal:
    """Append validated proposal/evaluation records to a local hash-chain file.

    A trusted, separately retained head digest is needed to detect a complete
    journal rewrite or truncation.  This file is not a distributed ledger.
    A nonblocking OS lock prevents concurrent writers within cooperating local
    processes.  A damaged or partial final record fails closed.
    """

    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        if fcntl is None:
            raise ResearchError("research journal locking requires a POSIX operating system")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        flags = os.O_CREAT | os.O_RDWR | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
        lock_path = self.path.with_name(self.path.name + ".lock")
        try:
            descriptor = os.open(lock_path, flags, 0o600)
        except OSError as error:
            raise ResearchError("cannot open the research journal lock") from error
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ResearchError("journal lock must be a regular file")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ResearchError("research journal is busy") from error
            try:
                yield
            finally:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _load(self) -> list[dict[str, Any]]:
        try:
            descriptor = os.open(self.path, os.O_RDONLY | os.O_NONBLOCK |
                                 getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return []
        except OSError as error:
            raise ResearchError("cannot open the research journal") from error
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ResearchError("journal must be a regular file")
            data = stream.read(MAX_JOURNAL_BYTES + 1)
        if len(data) > MAX_JOURNAL_BYTES:
            raise ResearchError("research journal exceeds its byte limit")
        if data and not data.endswith(b"\n"):
            raise ResearchError("research journal has a partial final record")
        lines = data.splitlines()
        if len(lines) > MAX_RECORDS:
            raise ResearchError("research journal contains too many records")
        records: list[dict[str, Any]] = []
        proposals: dict[str, dict[str, Any]] = {}
        seen_evidence: set[tuple[str, str]] = set()
        previous: str | None = None
        for index, line in enumerate(lines):
            record = strict_json_loads(line)
            _fields(record, {"schema", "index", "previous", "kind", "proposal_id",
                             "payload", "record_id"}, "journal record")
            if record["schema"] != JOURNAL_SCHEMA or type(record["index"]) is not int:
                raise ResearchError("unsupported journal schema or index")
            if record["index"] != index or record["previous"] != previous:
                raise ResearchError("research journal chain is discontinuous")
            expected = _digest(b"CRYPTOGENESIS/research/record/v1",
                               {key: value for key, value in record.items() if key != "record_id"})
            if record["record_id"] != expected:
                raise ResearchError("research journal record digest mismatch")
            identifier = _hash(record["proposal_id"], "proposal_id")
            if record["kind"] == "proposal":
                proposal = validate_proposal(record["payload"])
                if proposal_id(proposal) != identifier or identifier in proposals:
                    raise ResearchError("invalid or repeated proposal record")
                proposals[identifier] = proposal
            elif record["kind"] == "evaluation":
                if identifier not in proposals:
                    raise ResearchError("evaluation precedes its proposal")
                payload = _fields(record["payload"], {"evidence", "evidence_id", "decision"},
                                  "evaluation payload")
                evidence = validate_evidence(payload["evidence"])
                evidence_id = _digest(b"CRYPTOGENESIS/research/evidence/v1", evidence)
                if payload["evidence_id"] != evidence_id or (identifier, evidence_id) in seen_evidence:
                    raise ResearchError("invalid or repeated evidence record")
                if payload["decision"] != evaluate_proposal(proposals[identifier], evidence):
                    raise ResearchError("recorded evaluation does not match its evidence")
                seen_evidence.add((identifier, evidence_id))
            else:
                raise ResearchError("unknown research journal event")
            records.append(record)
            previous = expected
        return records

    def _append(self, records: list[dict[str, Any]], kind: str, identifier: str,
                payload: dict[str, Any]) -> dict[str, Any]:
        if len(records) >= MAX_RECORDS:
            raise ResearchError("research journal contains too many records")
        record: dict[str, Any] = {
            "schema": JOURNAL_SCHEMA, "index": len(records),
            "previous": records[-1]["record_id"] if records else None,
            "kind": kind, "proposal_id": identifier, "payload": payload,
        }
        record["record_id"] = _digest(b"CRYPTOGENESIS/research/record/v1", record)
        encoded = _canonical(record) + b"\n"
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(self.path, flags, 0o600)
        except OSError as error:
            raise ResearchError("cannot append to the research journal") from error
        with os.fdopen(descriptor, "ab", buffering=0) as stream:
            information = os.fstat(stream.fileno())
            if not stat.S_ISREG(information.st_mode):
                raise ResearchError("journal must be a regular file")
            if information.st_size + len(encoded) > MAX_JOURNAL_BYTES:
                raise ResearchError("research journal exceeds its byte limit")
            offset = 0
            while offset < len(encoded):
                written = stream.write(encoded[offset:])
                if not written:
                    raise ResearchError("could not write a complete research record")
                offset += written
            os.fsync(stream.fileno())
        return copy.deepcopy(record)

    def create(self, proposal: dict[str, Any]) -> dict[str, Any]:
        validated = validate_proposal(proposal)
        identifier = proposal_id(validated)
        with self._locked():
            records = self._load()
            for record in records:
                if record["kind"] == "proposal" and record["proposal_id"] == identifier:
                    return copy.deepcopy(record)
            return self._append(records, "proposal", identifier, validated)

    def import_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        """Import data only.  Instructions in proposal text are never executed."""
        return self.create(proposal)

    def evaluate(self, identifier: str, evidence: dict[str, Any]) -> dict[str, Any]:
        _hash(identifier, "proposal_id")
        validated = validate_evidence(evidence)
        with self._locked():
            records = self._load()
            proposals = [record for record in records if record["kind"] == "proposal"
                         and record["proposal_id"] == identifier]
            if not proposals:
                raise ResearchError("proposal does not exist in this journal")
            decision = evaluate_proposal(proposals[0]["payload"], validated)
            evidence_id = _digest(b"CRYPTOGENESIS/research/evidence/v1", validated)
            for record in records:
                if (record["kind"] == "evaluation" and record["proposal_id"] == identifier
                        and record["payload"]["evidence_id"] == evidence_id):
                    return copy.deepcopy(record)
            return self._append(records, "evaluation", identifier,
                                {"evidence": validated, "evidence_id": evidence_id,
                                 "decision": decision})

    def inspect(self, identifier: str | None = None) -> list[dict[str, Any]]:
        if identifier is not None:
            _hash(identifier, "proposal_id")
        with self._locked():
            records = self._load()
        if identifier is not None:
            records = [record for record in records if record["proposal_id"] == identifier]
        return records

    def export_proposal(self, identifier: str) -> dict[str, Any]:
        for record in self.inspect(identifier):
            if record["kind"] == "proposal":
                return record["payload"]
        raise ResearchError("proposal does not exist in this journal")

    def head(self) -> str | None:
        """Return a digest that a reviewer may retain outside the journal."""
        records = self.inspect()
        return records[-1]["record_id"] if records else None
