"""Local TEST evidence only. Neither the envelope nor its limits apply on the wire."""
import json
import os
import re
import tempfile

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet_storage import sync_directory

MAX_BLOCKS = 4096
MAX_ROW_BYTES = 64 * 1024
MAX_REPORT_BYTES = 4 * 1024 * 1024  # Includes the one terminating LF.
FIXTURE = "OFFLINE TEST export fixture only"
LIVE = "valueless local TEST on one host and administrator"
DIGEST = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
FIELDS = frozenset("""
height operation submission_to_retention_ms election_epoch eligible outgoing resulting
prevote_signers precommit_signers application_signers proof_wire_bytes checkpoint
""".split())


def _checkpoint(value, height):
    if (type(value) is not dict or value.keys() != {"height", "chain_id", "state_root", "tip"}
            or type(value["height"]) is not int or value["height"] != height
            or not all(type(value[k]) is str and DIGEST.fullmatch(value[k]) for k in ("chain_id", "state_root", "tip"))):
        raise ValueError("invalid TEST checkpoint")


def _row(row, height, prior, chain):
    if type(row) is not dict or row.keys() not in (FIELDS, FIELDS | {"committee_changed"}):
        raise ValueError("unexpected TEST block fields")
    _checkpoint(row["checkpoint"], height)
    if (row["checkpoint"]["chain_id"] != chain or type(row["height"]) is not int or row["height"] != height
            or type(row["operation"]) is not str or not row["operation"]
            or any(type(row[k]) is not int or row[k] < 0 for k in (
                "submission_to_retention_ms", "election_epoch", "eligible", "proof_wire_bytes"))
            or not row["proof_wire_bytes"] or not row["eligible"]):
        raise ValueError("invalid TEST block sequence or measurements")
    for key in ("outgoing", "resulting", "prevote_signers", "precommit_signers", "application_signers"):
        roles = row[key]
        if (type(roles) is not list or not roles or not all(type(r) is str and r for r in roles)
                or sorted(set(roles)) != roles or key.endswith("_signers") and not set(roles) <= set(row["outgoing"])):
            raise ValueError("invalid TEST roles")
    epoch = prior["election_epoch"] if prior else 0
    if (prior and prior["resulting"] != row["outgoing"] or row["election_epoch"] not in (epoch, epoch+1)
            or ("committee_changed" in row) != (row["election_epoch"] != epoch)
            or "committee_changed" in row and row["committee_changed"] is not (row["outgoing"] != row["resulting"])):
        raise ValueError("inconsistent TEST committee transition")


def encode(report):
    """Keep canonical flat JSON. Budget the header and each block independently."""
    if type(report) is not dict or type(report.get("blocks")) is not list:
        raise ValueError("missing TEST evidence")
    blocks = report["blocks"]
    if not 1 <= len(blocks) <= MAX_BLOCKS:
        raise ValueError("invalid TEST block count")
    if (report.get("scope") not in (LIVE, FIXTURE) or any(type(report.get(k)) is not str
            or not re.fullmatch("[0-9a-f]{40}", report[k]) for k in ("source", "tree"))):
        raise ValueError("invalid TEST source")
    final = report.get("checkpoint")
    _checkpoint(final, len(blocks))
    header = codec.canonical({**report, "blocks": []})
    # Each encoded row replaces the empty array's interior, plus separators.
    size = len(header) + len(blocks)  # n - 1 commas and one LF
    prior = None
    for height, row in enumerate(blocks, 1):
        size += len(codec.canonical(row, max_bytes=MAX_ROW_BYTES))
        if size > MAX_REPORT_BYTES:
            raise ValueError("oversized TEST report")
        _row(row, height, prior, final["chain_id"])
        prior = row
    if prior["checkpoint"] != final:
        raise ValueError("TEST terminal checkpoint mismatch")
    data = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    if len(data) != size:
        raise ValueError("TEST envelope length mismatch")
    return data


_UNSET = object()


def read(path, *, identity=None, checkpoint=_UNSET, stdout_sha256=_UNSET):
    data = read_bounded(path, MAX_REPORT_BYTES)
    if stdout_sha256 is not _UNSET and sha256(data) != stdout_sha256:
        raise ValueError("TEST file differs from captured stdout")
    # Re-encoding and comparing exact bytes also rejects duplicate JSON keys,
    # alternate spellings, trailing data and a missing final newline.
    try:
        report = json.loads(data.decode("ascii"))
        if encode(report) != data:
            raise ValueError("noncanonical TEST report")
    except RecursionError as error:
        raise ValueError("excessive TEST nesting") from error
    if identity is not None and (report["source"], report["tree"]) != identity:
        raise ValueError("wrong TEST source or tree")
    if checkpoint is not _UNSET and codec.canonical(report["checkpoint"]) != codec.canonical(checkpoint):
        raise ValueError("wrong TEST chain or checkpoint")
    return report


def publish(path, report):
    """Link a fully synced file once. A concurrent writer or symlink always loses."""
    payload = encode(report)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".test-report-")
    try:
        with os.fdopen(fd, "wb") as stream:
            if stream.write(payload) != len(payload):
                raise OSError("short TEST evidence write")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        sync_directory(path.parent)
    finally:
        os.unlink(temporary)
    return payload
