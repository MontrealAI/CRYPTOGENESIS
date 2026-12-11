"""Apply an explicitly enrolled roster policy at certified block boundaries."""

from collections import Counter
from copy import deepcopy
import re

from .ledger import LedgerError, SOV_DYNAMIC_ROSTER_LIMIT, VALIDATORS, _integer, _object


FIELD = "validator_roster_policy"
OPERATORS = "operator_evidence"
SCHEMA = "sovereign.sov-roster-policy.v1"
STAGE = "stage_policy"
CANCEL = "cancel_policy"
OPERATIONS = {
    STAGE: {"kind", "policy", "effective_height", "effective_epoch"},
    CANCEL: {"kind", "version", "effective_epoch"},
}
MEMBERSHIP_CHANGES = {"add", "retire", "replace", "rotate_committee"}
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
_EVIDENCE = {"eligibility", "custody", "fault_domain", "transport"}
_RULES = {
    "schema", "version", "minimum_active", "maximum_active", "minimum_fault_domains",
    "minimum_membership_block_gap", "eligibility_rules",
}


def _commitment(value):
    return type(value) is str and _COMMITMENT.fullmatch(value) is not None


def _policy(policy, expected_version):
    _object(policy, _RULES, "governed roster policy")
    if policy["schema"] != SCHEMA or not _commitment(policy["eligibility_rules"]):
        raise LedgerError("governed roster requires versioned and reviewed eligibility rules")
    _integer(policy["version"], expected_version, expected_version, "governed roster policy version")
    minimum = _integer(policy["minimum_active"], VALIDATORS, SOV_DYNAMIC_ROSTER_LIMIT, "minimum active seats")
    _integer(policy["maximum_active"], minimum, SOV_DYNAMIC_ROSTER_LIMIT, "maximum active seats")
    _integer(policy["minimum_fault_domains"], 1, minimum, "minimum attested fault domains")
    _integer(policy["minimum_membership_block_gap"], label="minimum membership block gap")


def _check_roster(policy, validators, operators):
    """Check the signed declarations, including the per-domain fault budget."""
    size = len(validators)
    if not policy["minimum_active"] <= size <= policy["maximum_active"]:
        raise LedgerError("resulting roster is outside the governed seat bounds")
    _object(operators, set(validators), "governed roster operator evidence")
    domains = Counter()
    for record in operators.values():
        _object(record, _EVIDENCE, "reviewed operator eligibility, custody, domain and transport")
        if any(not _commitment(value) for value in record.values()):
            raise LedgerError("every governed seat requires exact review evidence commitments")
        domains[record["fault_domain"]] += 1
    if len(domains) < policy["minimum_fault_domains"] or max(domains.values()) > (size - 1) // 3:
        raise LedgerError("declared administration domains exceed the native fault budget")


def configure(enrollment, validators):
    _object(enrollment, {"policy", OPERATORS}, "governed roster policy enrollment")
    _policy(enrollment["policy"], 1)
    _check_roster(enrollment["policy"], validators, enrollment[OPERATORS])
    return {"active": deepcopy(enrollment["policy"]), OPERATORS: deepcopy(enrollment[OPERATORS]),
            "pending": None, "policy_epoch": 0, "activated_height": 0, "last_membership_height": None}


def effective(record, height):
    pending = record["pending"]
    if pending is None or height < pending["effective_height"]:
        return record
    return {**record, "active": pending["policy"], "pending": None, "policy_epoch": pending["effective_epoch"],
            "activated_height": pending["effective_height"]}


def plan(record, change, validators, operators, *, height):
    current = effective(record, height)
    active, pending, kind = current["active"], current["pending"], change["kind"]
    _check_roster(active, validators, operators)
    previous = current["last_membership_height"]
    if kind in MEMBERSHIP_CHANGES:
        if previous is not None and height - previous < active["minimum_membership_block_gap"]:
            raise LedgerError("membership change is earlier than the certified policy allows")
        previous = height
    if kind == STAGE:
        if pending is not None:
            raise LedgerError("cancel the existing staged roster policy before staging another")
        _policy(change["policy"], active["version"] + 1)
        epoch = current["policy_epoch"] + 1
        _integer(change["effective_epoch"], epoch, epoch, "next roster policy epoch")
        _integer(change["effective_height"], height + 1, label="roster policy effective height")
        pending = {name: deepcopy(change[name]) for name in ("policy", "effective_height", "effective_epoch")}
    elif kind == CANCEL:
        version = _integer(change["version"], 1, label="cancelled roster policy version")
        epoch = _integer(change["effective_epoch"], 1, label="cancelled roster policy epoch")
        if pending is None or version != pending["policy"]["version"] or epoch != pending["effective_epoch"]:
            raise LedgerError("cancellation does not name the current staged roster policy")
        pending = None
    if pending is not None:
        # A motion before the effective height must leave the scheduled policy
        # feasible. Cancellation and the exact membership motions are governed.
        _check_roster(pending["policy"], validators, operators)
    return {**current, "pending": pending, OPERATORS: deepcopy(operators), "last_membership_height": previous}
