"""Construct and transfer a bounded artifact transport recipe on actual release evidence."""

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import resource
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import zipfile

from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain, sha256
from . import evidence_packet
from .hosted_archive import copy_checked, package

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "qualification/autogenesis_contract.json"
INSTRUMENT = "qualification/evidence_packet.py"
METHODS = ("stage", "stream")


def discover(spec, runs):
    """Determine the exact archive IDs for the requested source runs."""
    inventory = json.loads(spec.read_bytes())
    names = {row["name"] for row in inventory["runs"]}
    if not set(runs) <= names:
        raise ValueError("requested work is absent from the retained inventory")
    identities = sorted(a["id"] for run in inventory["runs"] if run["name"] in runs for a in run["artifacts"])
    return identities


def staged(spec, pin, vault, ids, limit, output):
    subset, records = evidence_packet.selection(spec, pin, ids)
    with TemporaryDirectory(dir=output.parent) as work:
        stage = Path(work)
        manifest = stage / "selected.json"
        manifest.write_bytes(subset)
        with zipfile.ZipFile(vault) as archive:
            if archive.read("inventory.json") != spec.read_bytes():
                raise ValueError("retained inventory differs from the anchored source")
            for ident, row in records.items():
                with archive.open(f"objects/{ident}.zip") as incoming, (stage / f"{ident}.zip").open("xb") as outgoing:
                    copy_checked(incoming, outgoing, row)
        candidate = stage / "candidate.zip"
        result = package(manifest, stage, candidate)
        if candidate.stat().st_size > limit:
            raise ValueError("staged packet exceeds the byte budget")
        candidate.rename(output)
        return result | {"packet_bytes": output.stat().st_size}


def invoke(case, inputs, mode, output, *, reference=False):
    spec, expected_digest, vault = inputs[case["family"]]
    start, cpu = perf_counter_ns(), process_time_ns()
    ids = case["expected_ids"] if reference else discover(spec, case["runs"])
    deliver = evidence_packet.assemble if mode == "stream" else staged
    report = deliver(spec, expected_digest, vault, ids, case["budget"], output)
    observed = evidence_packet.verify(spec, expected_digest, output, case["expected_ids"])
    if observed["archive_sha256"] != report["archive_sha256"]:
        raise ValueError("the independent archive verifier disagrees with the assembled output")
    return {"artifact_ids": ids, "archive_sha256": report["archive_sha256"], "bytes": report["packet_bytes"],
            "wall_ns": perf_counter_ns() - start, "cpu_ns": process_time_ns() - cpu}


def trial(frontier_source, inputs, out):
    out.mkdir(parents=True, exist_ok=False)
    total_started = perf_counter_ns()
    frontier = connect(frontier_source)
    spec = json.loads(CONTRACT.read_bytes())
    index = frontier.evidence_index("cryptogenesis-original-artifact-transport")
    source_sha = sha256((ROOT / INSTRUMENT).read_bytes())
    common = {"inventory_schema": "cryptogenesis.hosted-archive.v1", "retains_original_bytes": True}
    with TemporaryDirectory(dir=out) as folder:
        scratch = Path(folder)

        def training(request):
            method = request["method"]
            stats = invoke(spec["training"], inputs, method, scratch / f"{method}.zip")
            return {"accepted": True, "measurement": stats, "method": method}

        training_cases = [{"id": method, "priority": 1, "dependencies": {"source": source_sha},
                           "spec": {"method": method}} for method in METHODS]
        trained = frontier.successor_select(index, training_cases, len(training_cases), training)
        if trained["unresolved"] or not all(item["accepted"] for item in trained["outcomes"]):
            raise ValueError("a candidate transport failed construction")
        results = [item["result"] for item in trained["outcomes"]]
        selected = min(results, key=lambda row: (row["measurement"]["cpu_ns"], row["method"]))["method"]
        receipt = retain(out / "receipts", {"training": results, "selected": selected})
        artifact = {"path": INSTRUMENT, "sha256": source_sha}
        retained_id = frontier.retention.store(out / "flywheel", {
            "instrument": artifact,
            "applicability": {"schema_version": 1, "conditions": common,
                              "assumptions": ["A trusted external inventory and retained original artifacts are available."],
                              "uncertainty": "Transport qualification only.", "failures": []},
            "generative_operator": {"language": "ArtifactTransport", "program": {"method": selected}},
            "provenance": frontier.provenance(), "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
            "costs": {"training_verifications": trained["verification_calls"]}, "exposure": [], "supersedes": [],
        })
        candidates = frontier.retention.retrieve(out / "flywheel", {"schema_version": 1, "conditions": common}, ROOT)
        retained, = [row["record"] for row in candidates["records"] if row["id"] == retained_id]
        method = retained["generative_operator"]["program"]["method"]
        all_cases = {}
        for name, case in spec["confirmation"].items():
            compared = {"reference": [], "retained": []}
            for repetition in range(spec["repetitions"]):
                order = tuple(compared) if repetition % 2 else tuple(reversed(compared))
                for arm in order:
                    direct = arm == "reference"
                    row = invoke(case, inputs, "stream" if direct else method,
                                 scratch / f"{name}-{arm}-{repetition}.zip", reference=direct)
                    compared[arm].append(row)
            if len({row["archive_sha256"] for rows in compared.values() for row in rows}) != 1:
                raise ValueError("complete conventional packager disagrees on authentic evidence")
            all_cases[name] = {"runs": compared, "median_cpu_ns": {
                arm: int(median(row["cpu_ns"] for row in rows)) for arm, rows in compared.items()},
                "parent_vault_bytes": inputs[case["family"]][2].stat().st_size}
        total_gain = all(100 * row["median_cpu_ns"]["retained"] <= 90 * row["median_cpu_ns"]["reference"]
                         for row in all_cases.values())
    graph = frontier.graph({
        "objective": "Preserve offline access to exact original public assurance artifacts",
        "workshop": {"uncertainty": "Does the retained recipe apply to unrelated evidence scopes?",
                     "routes": ["Exact reviewed checklists", "Retained scope selection"],
                     "sources": [{"title": name} for name in inputs], "case_ids": list(all_cases)},
        "artifacts": {"instrument": artifact, "retained-record": {"sha256": retained_id}},
        "verification": {"checks": [{"passed": True} for _ in all_cases]},
        "spec": {"inherited_capability": receipt},
    }, {"status": "admitted"}, [])
    return {"schema": spec["schema"], "contract_sha256": hashlib.sha256(CONTRACT.read_bytes()).hexdigest(),
            "provenance": frontier.provenance(), "graph": graph, "seed_receipt": receipt, "retained_record": retained_id,
            "training": results, "retained_method": method, "confirmation": all_cases,
            "promotion_threshold_crossed": total_gain, "decision": "conventional-streaming-remains-default",
            "scope": "Externally authored grammar. No model inference or autonomous improvement of the inventor measured.",
            "complete_study_wall_ns": perf_counter_ns() - total_started,
            "peak_process_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "production_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--evolution", type=Path, required=True)
    parser.add_argument("--emergence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    inputs = {
        "evolution": (ROOT / "evidence/evolution-hosted-inventory.json",
                      "1bfceb417a25e063a0005054f61687013c60fa95370e85f9c844c88ed5176ed2", args.evolution),
        "emergence": (ROOT / "evidence/emergence-hosted-inventory.json",
                       "80830d790bf28922d994e7d71ae643555e216b850381723fb218cde732ac9b92", args.emergence),
    }
    result = trial(args.frontier_source, inputs, args.out)
    (args.out / "qualification.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(args.out / "qualification.json")


if __name__ == "__main__":
    main()
