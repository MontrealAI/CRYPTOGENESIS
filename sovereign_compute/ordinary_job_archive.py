"""Immutable terminal rows inside the signed valueless application storage reservation."""
from collections import ChainMap

from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError, _integer, _object

FIELD = "ordinary_job_archive"
PROFILE = "sponsor-terminal-pages-v1"
SECTION = "retired_jobs"
BYTES = "retired_job_bytes"
ACTION = "job_retire"


def enabled(config):
    return config.get(FIELD) == PROFILE


def has_record(compute, identity):
    return identity in compute.get(SECTION, {})


def lookup(compute, identity):
    record = compute.get("jobs", {}).get(identity)
    return record if record is not None else compute.get(SECTION, {}).get(identity)


def records(compute):
    live = compute["jobs"]
    retained = compute.get(SECTION)
    return ChainMap(live, retained) if retained else live


def record_bytes(identity, record):
    # One comma per row; one extra byte per occupied page in state_pages._usage
    # accounts exactly for the two brackets and n-1 separators around a JSON page.
    return len(canonical([identity, record])) + 1


def validate_terminal(identity, record):
    from .native_jobs import BOUND_ID, bound_id

    if (type(identity) is not str or not BOUND_ID.fullmatch(identity) or type(record) is not dict
            or identity != bound_id(record.get("sponsor"), record.get("capture_slot"))
            or record.get("status") not in ("settled", "refunded")
            or type(record.get("escrow")) is not int or record["escrow"] != 0
            or "milestone" in record or "meter" in record or "capital" in record):
        raise LedgerError("retiring a Job requires a terminal ordinary sponsor-bound record with zero escrow")


def retire(state, actor, data):
    from cryptogenesis.state_pages import check_application_reservation
    from .native import commitment

    _object(data, {"job", "terminal_commitment"}, "terminal Job retirement")
    compute = state["compute"]
    identity = data["job"]
    if type(identity) is not str:
        raise LedgerError("invalid terminal Job identity")
    record = compute["jobs"].get(identity)
    validate_terminal(identity, record)
    if (actor != record["sponsor"] or identity in compute[SECTION] or
            commitment(data["terminal_commitment"]) != digest("ordinary-terminal-job-v1", [identity, record])):
        raise LedgerError("retirement requires its exact sponsor, live terminal record and commitment")
    size = record_bytes(identity, record)
    check_application_reservation(compute, retiring_bytes=size)
    compute[SECTION][identity] = compute["jobs"].pop(identity)
    compute[BYTES] += size


def validate(compute):
    archived = _object(compute[SECTION], label="authenticated retired ordinary Jobs")
    if archived.keys() & compute["jobs"].keys():
        raise LedgerError("a Job cannot be both live and retired")
    total = 0
    for identity, record in archived.items():
        validate_terminal(identity, record)
        total += record_bytes(identity, record)
    if _integer(compute[BYTES], label="authenticated terminal Job bytes") != total:
        raise LedgerError("terminal Job bytes differ from their authenticated records")
