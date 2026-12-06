"""Validate a previously admitted discovery engine through a new claim adapter."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet import write_json

from .discovery import KIND, evaluate_registered
from .engine import read_document


R1_MANIFEST = "5d33196999062cccec4420009692685fa3fabd43ae748bfdf28423fe447f4531"


def _stage(source, root):
    manifest = (source / "SHA256SUMS").read_bytes()
    if sha256(manifest).hexdigest() != R1_MANIFEST:
        raise ValueError("the Discovery R1 manifest differs from the authenticated artifact")
    recorded = dict(reversed(line.split("  ", 1)) for line in manifest.decode("ascii").splitlines())
    root.mkdir(parents=True)
    for name in ("discovery.sqlite", "public-trust.json", "successor-query.json", "campaign.json"):
        path = source / "archive" / name
        if sha256(path.read_bytes()).hexdigest() != recorded["./archive/" + name]:
            raise ValueError("the exact Discovery R1 input differs from its authenticated manifest")
        copyfile(path, root / name)
    provenance = read_document(root / "campaign.json")
    witness = provenance["observations"]["successor"]
    trust = read_document(root / "public-trust.json")
    mission = {
        "version": 1, "id": "qualified-method-scoped-result",
        "purpose": "Confirm the declared readiness decision of an independently pinned registered engine.",
        "claim": {"kind": KIND, "input": witness["input"], "engine": witness["engine"],
                  "qualification": witness["qualification"], "checkpoint": witness["checkpoint"],
                  "policy": digest("discovery-authority-policy-v1", trust["policy"]), "result": witness["result"]},
    }
    write_json(root / "mission.json", mission)


def _verify(root):
    mission, trust, query, provenance = [read_document(root / name) for name in (
        "mission.json", "public-trust.json", "successor-query.json", "campaign.json"
    )]
    journal = root / "discovery.sqlite"
    accepted = evaluate_registered(mission, journal, trust, query)
    historical = provenance["historical_head"]
    pinned = mission["claim"]
    controls = {}
    for name, challenged in (
        ("different_result", {**pinned, "result": 0}),
        ("wrong_qualification", {**pinned, "qualification": historical}),
        ("older_checkpoint", {**pinned, "checkpoint": historical}),
        ("wrong_policy", {**pinned, "policy": historical}),
    ):
        controls[name] = evaluate_registered({**mission, "claim": challenged}, journal, trust, query)["reason"]
    expected = {"different_result": "DISCOVERY_RESULT_MISMATCH", "wrong_qualification": "DISCOVERY_DEPENDENCY_MISMATCH",
                "older_checkpoint": "DISCOVERY_DEPENDENCY_MISMATCH", "wrong_policy": "DISCOVERY_DEPENDENCY_MISMATCH"}
    if (accepted["status"] != "PASS" or accepted["observation"]["execution_receipt"] !=
            provenance["observations"]["successor"]["pin"] or controls != expected):
        raise ValueError("registered method acceptance or dependency refusal differs from the retained result")
    return {"status": "VERIFIED", "receipt": accepted, "controls": controls, "discovery_manifest": R1_MANIFEST}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--retained-r1", type=Path)
    args = parser.parse_args(argv)
    if args.retained_r1 is not None:
        _stage(args.retained_r1, args.output)
    observed = _verify(args.output)
    print(canonical(observed).decode("ascii"))


if __name__ == "__main__":
    main()
