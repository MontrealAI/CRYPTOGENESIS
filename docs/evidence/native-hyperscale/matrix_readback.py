"""Reconstruct every public matrix history from a separately pinned report."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import monotonic_ns

from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json, write_json
from qualification import proof_components
from qualification.component_campaign import replay
from qualification.consensus_scale_ramp import source_identity
from qualification.validation_transcendence import require


def witness_roles(archive):
    roles = set()
    for folder in sorted((archive / "seals").iterdir()):
        manifest = read_json(folder / "manifest.json")
        seal = proof_components.load(folder, "seal", manifest["anchor"])["seal"]
        roles.update(seal["native_block"]["certificate"])
        for group in ("prevotes", "precommits"):
            roles.update(seal[group]["signatures"])
    return sorted(roles)


def check(root, job):
    archive = root / job["domain"]
    trusted = job["checkpoint"]
    with TemporaryDirectory(prefix="matrix-keyless-") as temp:
        outcome = replay(archive, trusted, Path(temp) / "native")
    require(outcome["keyless"] and outcome["checkpoint"] == trusted, "keyless checkpoint mismatch")
    require(outcome["job_status"] == "settled" and outcome["escrow"] == 0
            and outcome["accounts"] == job["test_supply"], "TEST supply or funded Job settlement differs")
    return {"domain": job["domain"], "certificate_roles": witness_roles(archive), **outcome}


def damaged_page_control(root, job):
    with TemporaryDirectory(prefix="matrix-damaged-") as temp:
        directory = Path(temp)
        copy = directory / "public"
        shutil.copytree(root / job["domain"], copy)
        page = next((copy / "seals" / "00000001" / "parts").glob("*.bin"))
        raw = page.read_bytes()
        page.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        try:
            replay(copy, job["checkpoint"], directory / "native")
        except LedgerError as error:
            return str(error)
    raise LedgerError("modified public component passed native keyless replay")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    content = (args.root / "report.json").read_bytes()
    require(sha256(content).hexdigest() == args.report_sha256, "matrix report differs from retained digest")
    report = json.loads(content)
    source, tree = source_identity()
    started = monotonic_ns()
    jobs = [job for wave in report["waves"] for job in wave["domains"]]
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        outcomes = list(executor.map(lambda job: check(args.root, job), jobs))
    count = len({outcome["checkpoint"]["chain_id"] for outcome in outcomes})
    total_height = sum(outcome["checkpoint"]["height"] for outcome in outcomes)
    require(count == len(jobs) == report["test_supply_count"], "replayed histories differ from the distinct TEST supplies")
    require(total_height == report["certified_native_blocks"], "replayed height count differs")
    result = {
        "verification_source": source, "verification_tree": tree, "campaign_source": report["source"],
        "pinned_report_sha256": args.report_sha256, "replayed_TEST_supplies": count,
        "replayed_native_blocks": total_height, "replayed_settled_jobs": len(outcomes),
        "distinct_certifying_role_assignments": sum(len(row["certificate_roles"]) for row in outcomes),
        "terminal_escrow_sum_TEST": sum(row["escrow"] for row in outcomes),
        "damaged_public_component_refusal": damaged_page_control(args.root, jobs[0]),
        "elapsed_ns": monotonic_ns() - started, "outcomes": outcomes,
    }
    write_json(args.destination, result)
    print(json.dumps({key: value for key, value in result.items() if key != "outcomes"}, sort_keys=True))


if __name__ == "__main__":
    main()
