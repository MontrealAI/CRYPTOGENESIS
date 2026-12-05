"""Compile and assess bounded, content-addressed productive work specifications offline."""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
from typing import Any

from cryptogenesis import codec

SCHEMA = "sovereign.productive-mission/v1"
MAX_MISSION_BYTES = 64 * 1024
MAX_EVIDENCE_FILES = 16
MAX_CHECKS = 128
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{0,79}")
SHA256 = re.compile(r"[0-9a-f]{64}")
EVM_ADDRESS = re.compile(r"0x[0-9a-f]{40}")


class MissionError(ValueError):
    """The specification or its evidence violated the mission format."""


def fields(value: Any, names: set[str], where: str) -> None:
    if type(value) is not dict or value.keys() != names:
        raise MissionError(f"{where}: expected fields {', '.join(sorted(names))}")


def identifier(value: Any, where: str) -> None:
    if type(value) is not str or not IDENTIFIER.fullmatch(value):
        raise MissionError(f"{where}: invalid identifier")


def fingerprint(value: Any, where: str) -> None:
    if type(value) is not str or not SHA256.fullmatch(value):
        raise MissionError(f"{where}: expected a lower-case SHA-256 digest")


def description(value: Any, where: str) -> None:
    if type(value) is not str or not value.strip() or len(value) > 4096:
        raise MissionError(f"{where}: expected 1 to 4096 characters")


def path_operand(operand: dict, evidence: dict) -> None:
    if set(operand) == {"value"}:
        return
    fields(operand, {"evidence", "path"}, "operand")
    identifier(operand["evidence"], "operand evidence")
    if operand["evidence"] not in evidence:
        raise MissionError("operand references undeclared evidence")
    path = operand["path"]
    if type(path) is not list or not 1 <= len(path) <= 16:
        raise MissionError("operand path must have 1 to 16 segments")
    for segment in path:
        if type(segment) is str and 1 <= len(segment) <= 256:
            continue
        if type(segment) is not int or not 0 <= segment < codec.MAX_ITEMS:
            raise MissionError("operand path has an invalid segment")


def parse(data: bytes) -> dict:
    if len(data) > MAX_MISSION_BYTES:
        raise MissionError("mission exceeds the specification byte limit")
    mission = codec.loads(data)
    fields(
        mission,
        {"schema", "id", "purpose", "evidence", "outcomes", "execution",
         "adjudication", "economics", "rights", "recovery", "successor"},
        "mission",
    )
    if mission["schema"] != SCHEMA:
        raise MissionError("unsupported mission schema")
    identifier(mission["id"], "mission")
    for name in ("purpose", "rights", "recovery", "successor"):
        description(mission[name], name)
    execution = mission["execution"]
    fields(execution, {"profile", "max_evidence_bytes"}, "execution")
    if execution["profile"] != "offline-json-evidence/v1":
        raise MissionError("unsupported execution profile")
    cap = execution["max_evidence_bytes"]
    if type(cap) is not int or not 1 <= cap <= MAX_EVIDENCE_BYTES:
        raise MissionError("invalid evidence budget")
    adjudication = mission["adjudication"]
    fields(adjudication, {"independent_acceptance_required", "scope"}, "adjudication")
    if adjudication["independent_acceptance_required"] is not True:
        raise MissionError("independent acceptance is required")
    description(adjudication["scope"], "adjudication scope")
    economics = mission["economics"]
    fields(economics, {"mode", "chain", "manager", "funding"}, "economics")
    if economics["mode"] != "valueless-native-agijobmanager":
        raise MissionError("only valueless native commissioning is in scope")
    description(economics["chain"], "chain identity")
    manager = economics["manager"]
    if type(manager) is not str or not EVM_ADDRESS.fullmatch(manager):
        raise MissionError("invalid Manager address")
    funding = economics["funding"]
    if funding is not None:
        fields(funding, {"employer", "token", "payout_atomic", "deadline_unix"}, "funding")
        for name in ("employer", "token"):
            address = funding[name]
            if type(address) is not str or not EVM_ADDRESS.fullmatch(address):
                raise MissionError(f"invalid {name} address")
        for name in ("payout_atomic", "deadline_unix"):
            if type(funding[name]) is not int or funding[name] <= 0:
                raise MissionError(f"{name} must be a positive integer")

    evidence = mission["evidence"]
    if type(evidence) is not dict or not 1 <= len(evidence) <= MAX_EVIDENCE_FILES:
        raise MissionError("invalid number of evidence artifacts")
    for name, artifact in evidence.items():
        identifier(name, "artifact")
        fields(artifact, {"sha256", "max_bytes"}, f"artifact {name}")
        if artifact["sha256"] is not None:
            fingerprint(artifact["sha256"], name)
        size = artifact["max_bytes"]
        if type(size) is not int or not 1 <= size <= min(cap, codec.MAX_BYTES):
            raise MissionError(f"invalid byte budget for {name}")

    checks = 0
    outcomes = mission["outcomes"]
    if type(outcomes) is not dict or not outcomes:
        raise MissionError("the mission must specify outcomes")
    used_evidence = set()
    for name, outcome in outcomes.items():
        identifier(name, "outcome")
        fields(outcome, {"description", "all"}, f"outcome {name}")
        description(outcome["description"], name)
        if type(outcome["all"]) is not list or not outcome["all"]:
            raise MissionError(f"{name}: missing acceptance checks")
        checks += len(outcome["all"])
        if checks > MAX_CHECKS:
            raise MissionError("acceptance check budget exceeded")
        for check in outcome["all"]:
            fields(check, {"left", "operator", "right"}, f"check in {name}")
            if check["operator"] not in ("eq", "lt", "le"):
                raise MissionError("unknown acceptance operator")
            operands = (check["left"], check["right"])
            for operand in operands:
                if type(operand) is not dict:
                    raise MissionError("invalid operand")
                path_operand(operand, evidence)
                if "evidence" in operand:
                    used_evidence.add(operand["evidence"])
            if not any("evidence" in operand for operand in operands):
                raise MissionError("a check must inspect pinned evidence")
    if execution["max_evidence_bytes"] < sum(a["max_bytes"] for a in evidence.values()):
        raise MissionError("aggregate budgets exceed the mission byte budget")
    if used_evidence != set(evidence):
        raise MissionError("every declared artifact must be used by a check")
    return mission


def manifest(mission: dict) -> dict:
    pin = hashlib.sha256(codec.canonical(mission)).hexdigest()
    return {
        "schema": "sovereign.productive-mission-manifest/v1",
        "mission_id": mission["id"],
        "mission_sha256": pin,
        "specification_uri": f"urn:sha256:{pin}",
        "economics": mission["economics"],
        "adjudication_required": True,
        "native_authority": "EXTERNAL",
    }


def read_bounded(path: Path, limit: int) -> bytes:
    if not path.is_file():
        raise MissionError(f"expected a regular file: {path}")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise MissionError(f"file exceeds the byte budget: {path}")
    return data


def operand_value(operand: dict, evidence: dict) -> Any:
    if "value" in operand:
        return operand["value"]
    value = evidence[operand["evidence"]]
    for segment in operand["path"]:
        if type(value) is dict and type(segment) is str and segment in value:
            value = value[segment]
        elif type(value) is list and type(segment) is int and segment < len(value):
            value = value[segment]
        else:
            raise MissionError(f"unresolved acceptance path in {operand['evidence']}")
    return value


def check_acceptance(check: dict, evidence: dict) -> bool:
    left = operand_value(check["left"], evidence)
    right = operand_value(check["right"], evidence)
    operator = check["operator"]
    if operator == "eq":
        return codec.canonical(left) == codec.canonical(right)
    if type(left) is not int or type(right) is not int:
        raise MissionError(f"{operator} requires integer operands")
    return left < right if operator == "lt" else left <= right


def assess(
    mission: dict, pin: str, files: dict[str, Path], submitted_pins: dict[str, str]
) -> dict:
    fingerprint(pin, "independently retained mission pin")
    compiled = manifest(mission)
    if compiled["mission_sha256"] != pin:
        raise MissionError("mission differs from the retained specification")
    declarations = mission["evidence"]
    if files.keys() != declarations.keys():
        raise MissionError("operator evidence inputs differ from the mission roster")
    future_artifacts = {name for name, artifact in declarations.items() if artifact["sha256"] is None}
    if submitted_pins.keys() != future_artifacts:
        raise MissionError("submitted pins must match the prospective artifact roster")
    documents = {}
    inputs = {}
    for name, declaration in sorted(declarations.items()):
        expected = submitted_pins[name] if name in future_artifacts else declaration["sha256"]
        fingerprint(expected, name)
        data = read_bounded(files[name], declaration["max_bytes"])
        if hashlib.sha256(data).hexdigest() != expected:
            raise MissionError(f"artifact digest mismatch: {name}")
        documents[name] = codec.loads(data)
        inputs[name] = {"bytes": len(data), "sha256": expected}
    outcomes = {}
    for name, outcome in sorted(mission["outcomes"].items()):
        checks = [check_acceptance(check, documents) for check in outcome["all"]]
        outcomes[name] = {"checks": checks, "pass": all(checks)}
    return {
        **compiled,
        "schema": "sovereign.productive-mission-assessment/v1",
        "predicate_result": "PASS" if all(row["pass"] for row in outcomes.values()) else "FAIL",
        "evidence": inputs,
        "outcomes": outcomes,
        "independent_acceptance": "NOT VERIFIED",
        "native_funding": "NOT EXECUTED",
        "native_settlement": "NOT EXECUTED",
    }


def named_options(arguments: list[str]) -> dict[str, str]:
    options = {}
    for argument in arguments:
        name, separator, value = argument.partition("=")
        if not separator or not value or name in options:
            raise MissionError("expected one named option per artifact")
        options[name] = value
    return options


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mission", type=Path)
    parser.add_argument("--pin", help="Evaluate against a mission digest retained outside this run")
    parser.add_argument("--evidence", action="append", default=[], metavar="ID=PATH")
    parser.add_argument("--artifact-pin", action="append", default=[], metavar="ID=SHA256",
                        help="Supply a retained submission digest for each prospective artifact")
    args = parser.parse_args()
    try:
        mission = parse(read_bounded(args.mission, MAX_MISSION_BYTES))
        if args.pin is None:
            if args.evidence or args.artifact_pin:
                raise MissionError("evaluation requires an externally retained mission pin")
            receipt = manifest(mission)
        else:
            files = {name: Path(path) for name, path in named_options(args.evidence).items()}
            receipt = assess(mission, args.pin, files, named_options(args.artifact_pin))
        print(codec.canonical(receipt).decode("ascii"))
        return 1 if receipt.get("predicate_result") == "FAIL" else 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"mission refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
