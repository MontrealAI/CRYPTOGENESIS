"""Replay native Prague messages against an archived EthereumJS differential.

Supply prague-comparison.json extracted from the a2058c0 technical capsule,
ci/archived-actions/16479538975-testnet-public-prague-comparison.zip.
For a fresh comparison with both engines installed, use the existing
python -m qualification.prague.differential.run NPM_INSTALLATION command.
"""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path

from cryptogenesis.codec import canonical
from qualification.prague.differential import run as differential
from sovereign_compute import evm

REFERENCE = "f8f693f129d0b084678561d82f5fe33f2574c631841f6e6992c33fba3d2f33ff"
INPUTS = {
    "published-cases.json": "4fffb2893b1485d5ba90c75020dd09809f24e42074d024e4f90af05b6d8fb07e",
    "run.py": "2a81429bac50fa5570e66d8a4a614823c31433111ad66d2121c428e04117b500",
    "reference.mjs": "f40627b720cd5654b87f8b7fdb97d6b7fab78a3b69673775159d0f151924ae13",
}


def _compare(query, result, expected, *, expected_status="success", expected_storage=None, expected_word=None):
    """Check the whole effect, including the canonical state after each message."""
    actual = sha256(canonical(result)).hexdigest()
    receipt = result["receipt"]
    checks = {
        "full_effect": actual == expected["reference_sha256"],
        "outcome": receipt["outcome"] == expected["outcome"] == expected_status,
        "gas": receipt["gas_used"] == expected["reference_gas"],
    }
    if expected_storage is not None:
        contract = result["records"].get(query["message"]["to"], {})
        checks["published_storage"] = contract.get("storage") == expected_storage
    if expected_word is not None:
        checks["return_word"] = receipt["output"] == f"{expected_word:064x}"
    return {"case": expected["case"], "checks": checks, "matched": all(checks.values()),
            "outcome": receipt["outcome"], "gas": receipt["gas_used"],
            "request_sha256": sha256(canonical(query)).hexdigest(),
            "actual_sha256": actual, "archived_ethereumjs_sha256": expected["reference_sha256"]}


def replay(reference: Path):
    with reference.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or sha256(raw).hexdigest() != REFERENCE:
        raise ValueError("Supply the original prague-comparison.json from CI artifact 16479538975")
    archived = json.loads(raw)
    directory = differential.HERE
    contracts = directory.parent / "contracts.json"
    fixtures = json.loads((directory / "published-cases.json").read_bytes())
    engine = archived["primary_engine"]
    files = {directory / name: digest for name, digest in INPUTS.items()}
    files.update({
        contracts: archived["solidity_artifacts_sha256"],
        directory.parent / "variance-vyper.json": archived["vyper_artifacts_sha256"],
        directory / "package-lock.json": archived["npm_lock_sha256"],
        Path(evm.__file__): engine["adapter_sha256"],
        Path(evm.__file__).with_name("evm_worker.py"): engine["worker_sha256"],
    })
    for file, digest in files.items():
        if sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Prague reproduction input drift in {file.name}")
    if version(engine["name"]) != engine["version"] or fixtures["member_sha256"] != archived["upstream_fixture_sha256"]:
        raise ValueError("Execution dependency or fixture version differs from archived trial")
    cases = []

    def compare(name, query, **checks):
        row = archived["cases"][len(cases)]
        if row["case"] != name:
            raise ValueError("Historical case order differs")
        result = evm._worker(query)
        cases.append(_compare(query, result, row, **checks))
        return result

    differential.exercise_cases(contracts, fixtures, compare)
    if len(cases) != len(archived["cases"]):
        raise ValueError("Incomplete historical replay")
    return {"schema": "sovereign.civilization.prague-archive-replay.v1",
            "scope": "Native Prague message effects versus retained EthereumJS 10.1.0 digests",
            "reference_reexecuted": False, "production_authorized": False, "superiority_established": False,
            "excluded": ["full Ethereum envelopes", "consensus", "performance", "service cost"],
            "ci_artifact": 16479538975, "reference_sha256": REFERENCE,
            "inputs": {file.name: digest for file, digest in files.items()}, "engine": engine,
            "cases": cases, "matched": sum(row["matched"] for row in cases),
            "all_matched": all(row["matched"] for row in cases)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    result = replay(args.reference)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["all_matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
