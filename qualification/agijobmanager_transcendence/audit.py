"""Reconcile normalized historical contract reads against the frozen workload."""

from hashlib import sha256
from itertools import islice, zip_longest
import json
import re

from . import plan


SCHEMA = "sovereign.agijobmanager-transcendence-evidence.v1"
ROLES = frozenset({"employer", "agent", "reviewer1", "reviewer2", "reviewer3", "recipient30",
                   "recipient10", "governor", "manager"})
LIABILITIES = frozenset({"lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds",
                         "lockedClaims"})
PHASE_FIELDS = frozenset({"chain_id", "height", "block_id", "state_root", "manager", "next_job_id",
                          "next_token_id", "balances", "liabilities", "supply"})
NUMBER = re.compile(r"0|[1-9][0-9]{0,77}")
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
RESULT = "sovereign.agijobmanager-transcendence-audit.v1"
ANCHOR_FIELDS = ("chain_id", "manager", "height", "block_id", "state_root")


def fields(obj, keys, label):
    if type(obj) is not dict or obj.keys() != keys:
        raise ValueError(f"{label} has missing or unexpected fields")


def quantity(value, label):
    if type(value) is int and 0 <= value < 2**256:
        return value
    if type(value) is str and NUMBER.fullmatch(value):
        number = int(value)
        if number < 2**256:
            return number
    raise ValueError(f"invalid {label}")


def amounts(values, keys, label):
    fields(values, keys, label)
    return {name: quantity(amount, f"{label} {name}") for name, amount in values.items()}


def phase(value, label):
    fields(value, PHASE_FIELDS, label)
    for name in ("chain_id", "block_id", "state_root"):
        if type(value[name]) is not str or not value[name] or len(value[name]) > 256:
            raise ValueError(f"invalid {label} {name}")
    if type(value["manager"]) is not str or not ADDRESS.fullmatch(value["manager"]):
        raise ValueError(f"invalid {label} Manager address")
    return {**value, "manager": value["manager"].lower(), "height": quantity(value["height"], "height"),
            "next_job_id": quantity(value["next_job_id"], "next Job ID"),
            "next_token_id": quantity(value["next_token_id"], "next token ID"),
            "balances": amounts(value["balances"], ROLES, "balance"),
            "liabilities": amounts(value["liabilities"], LIABILITIES, "liability"),
            "supply": quantity(value["supply"], "supply")}


def check_phase(value, opening, *, label, next_job, next_token, balances, escrow):
    if any(value[key] != opening[key] for key in ("chain_id", "manager", "supply")):
        raise ValueError(f"{label} changed the chain, Manager or token supply")
    if (value["height"] < opening["height"] or value["next_job_id"] != next_job
            or value["next_token_id"] != next_token):
        raise ValueError(f"{label} counters do not match the funded prefix")
    if value["balances"] != balances:
        raise ValueError(f"{label} token distribution differs from the workload")
    liabilities = dict.fromkeys(LIABILITIES, 0)
    liabilities["lockedEscrow"] = escrow
    if value["liabilities"] != liabilities:
        raise ValueError(f"{label} liabilities do not reconcile")


def duplicate_free(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field in observation")
    return obj


def rows(path, fingerprint):
    with path.open("rb") as source:
        while raw := source.readline(4097):
            if len(raw) > 4096:
                raise ValueError("observation row exceeds its byte budget")
            fingerprint.update(raw)
            yield json.loads(raw, object_pairs_hook=duplicate_free)


def same_observation(observed, expected):
    return (type(observed) is dict and observed.keys() == expected.keys()
            and all(type(observed[key]) is type(value) and observed[key] == value for key, value in expected.items()))


def verify_funded(path, population, reached):
    expected = islice(plan.jobs(population), reached)
    fingerprint = sha256()
    for item, observation in zip_longest(expected, rows(path, fingerprint)):
        if item is None or observation is None:
            raise ValueError("funded observations disagree with the exact enrolled prefix")
        want = {key: item[key] for key in ("id", "payout_micro_units", "spec")}
        want.update({"employer": plan.EMPLOYER, "assigned": False, "completed": False,
                     "disputed": False, "expired": False, "duration": 3600})
        if not same_observation(observation, want):
            raise ValueError(f"funded Job {item['id']} differs from the planned contract read")
    return fingerprint.hexdigest()


def verify_terminal(path, population, reached, opening_balances):
    balances = opening_balances.copy()
    next_token = plan.FIRST_TOKEN
    counts = {"settled": 0, "cancelled": 0}
    fingerprint = sha256()
    for item, observation in zip_longest(islice(plan.jobs(population), reached), rows(path, fingerprint)):
        if item is None or observation is None:
            raise ValueError("terminal observations disagree with the exact funded prefix")
        resolution, job_id = item["resolution"], item["id"]
        counts[resolution] += 1
        want = {"id": job_id, "status": resolution, "token_id": None, "owner": None, "token_uri": None}
        if resolution == "settled":
            payout = item["payout_micro_units"]
            share = (payout * plan.REVIEW_REWARD_PERCENT // 100) // len(plan.REVIEWERS)
            treasury30, treasury10 = payout * 30 // 100, payout * 10 // 100
            balances[plan.EMPLOYER] -= payout
            balances["recipient30"] += treasury30
            balances["recipient10"] += treasury10
            for reviewer in plan.REVIEWERS:
                balances[reviewer] += share
            balances[plan.AGENT] += payout - treasury30 - treasury10 - share * len(plan.REVIEWERS)
            want.update({"token_id": next_token, "owner": plan.EMPLOYER, "token_uri": "ipfs://" + item["delivery"]})
            next_token += 1
        if not same_observation(observation, want):
            raise ValueError(f"terminal Job {job_id} differs from its enrolled disposition")
    return counts, balances, next_token, fingerprint.hexdigest()


def reconcile(frozen, plan_pin, evidence, funded_rows, terminal_rows=None):
    fields(evidence, {"schema", "plan_sha256", "lane", "opening", "funded", "terminal"}, "evidence")
    if (evidence["schema"] != SCHEMA or evidence["plan_sha256"] != plan_pin
            or evidence["lane"] not in ("native", "ethereum")):
        raise ValueError("evidence does not bind the frozen workload and supported lane")
    opening = phase(evidence["opening"], "opening checkpoint")
    funded = phase(evidence["funded"], "funded checkpoint")
    supply = frozen.get("capitalization", {}).get("expected_supply_micro_units", plan.SUPPLY)
    if (opening["next_job_id"] != plan.FIRST_JOB or opening["next_token_id"] != plan.FIRST_TOKEN
            or opening["supply"] != supply or sum(opening["balances"].values()) != supply
            or opening["balances"]["manager"] != 0 or any(opening["liabilities"].values())):
        raise ValueError("opening checkpoint differs from the frozen clean fixture")
    reached = funded["next_job_id"] - opening["next_job_id"]
    population = frozen["population"]
    if not 0 <= reached <= population or (reached and funded["height"] <= opening["height"]):
        raise ValueError("funded Job count is outside the frozen population")
    escrow = plan.escrow_required(reached)
    balances = opening["balances"].copy()
    if balances[plan.EMPLOYER] < escrow:
        raise ValueError("opening employer balance cannot fund the claimed prefix")
    balances[plan.EMPLOYER] -= escrow
    balances["manager"] += escrow
    check_phase(funded, opening, label="funded state", next_job=plan.FIRST_JOB + reached,
                next_token=plan.FIRST_TOKEN, balances=balances, escrow=escrow)
    funded_pin = verify_funded(funded_rows, population, reached)
    anchors = {name: {key: value[key] for key in ANCHOR_FIELDS} for name, value in
               (("opening", opening), ("funded", funded))}
    result = {"schema": RESULT, "plan_sha256": plan_pin, "lane": evidence["lane"],
              "population_target": population, "funded_jobs": reached, "peak_locked_escrow_micro_units": escrow,
              "funding_status": "PASS" if reached == population else "BLOCKED", "terminal_status": "NOT RUN",
              "checkpoint_anchors": anchors, "funded_observations_sha256": funded_pin,
              "scope": "Economic reconciliation of pinned normalized observations. Authenticate the source archives separately."}
    if evidence["terminal"] is None and terminal_rows is None:
        return result
    if frozen.get("qualification_scope") == "FUND_ONLY":
        raise ValueError("funded-only scope cannot admit terminal settlement evidence")
    if evidence["terminal"] is None or terminal_rows is None:
        raise ValueError("terminal checkpoint and observations must be paired")
    terminal = phase(evidence["terminal"], "terminal checkpoint")
    counts, balances, next_token, terminal_pin = verify_terminal(terminal_rows, population, reached, opening["balances"])
    check_phase(terminal, funded, label="terminal state", next_job=plan.FIRST_JOB + reached,
                next_token=next_token, balances=balances, escrow=0)
    if reached and terminal["height"] <= funded["height"]:
        raise ValueError("terminal checkpoint does not follow the funded checkpoint")
    anchors["terminal"] = {key: terminal[key] for key in ANCHOR_FIELDS}
    return {**result, "terminal_status": "PASS", "terminal_counts": counts, "terminal_liabilities_micro_units": 0,
            "terminal_observations_sha256": terminal_pin,
            "terminal_balances": balances, "conserved_supply_micro_units": plan.SUPPLY}


def load_evidence(path):
    with path.open("rb") as source:
        raw = source.read(65_537)
    if len(raw) > 65_536:
        raise ValueError("checkpoint descriptor exceeds its byte budget")
    return json.loads(raw, object_pairs_hook=duplicate_free)


def compare(native, ethereum):
    if (native.get("schema") != RESULT or ethereum.get("schema") != RESULT or native.get("lane") != "native"
            or ethereum.get("lane") != "ethereum" or native["plan_sha256"] != ethereum["plan_sha256"]
            or native["population_target"] != ethereum["population_target"]):
        raise ValueError("paired audits must cover the same frozen plan and one instance of each lane")
    matched = (native["funding_status"] == ethereum["funding_status"] == "PASS"
               and native["terminal_status"] == ethereum["terminal_status"] == "PASS")
    if matched:
        for result in (native, ethereum):
            counts = amounts(result.get("terminal_counts"), {"settled", "cancelled"}, "terminal counts")
            balances = amounts(result.get("terminal_balances"), ROLES, "terminal balances")
            expected_population = result["population_target"]
            if (result["funded_jobs"] != expected_population or sum(counts.values()) != expected_population
                    or sum(balances.values()) != plan.SUPPLY or result.get("terminal_liabilities_micro_units") != 0
                    or not result.get("terminal_observations_sha256")
                    or "terminal" not in result.get("checkpoint_anchors", {})):
                raise ValueError("paired audit does not attest to a complete terminal workload")
    fields_match = (native.get("terminal_balances") == ethereum.get("terminal_balances")
                    and native.get("terminal_counts") == ethereum.get("terminal_counts"))
    return {"schema": "sovereign.agijobmanager-transcendence-comparison.v1", "plan_sha256": native["plan_sha256"],
            "population_target": native["population_target"], "native_funded": native["funded_jobs"],
            "ethereum_funded": ethereum["funded_jobs"],
            "economic_outcome_match": ("PASS" if fields_match else "FAIL") if matched else "BLOCKED",
            "distributed_service_superiority": "NOT RUN", "complete_cost_superiority": "NOT RUN",
            "scope": "Paired economic reconciliation. Service and cost acceptance require their enrolled evidence."}
