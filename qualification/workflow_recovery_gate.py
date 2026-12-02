"""Exercise the installed workflow CLI across fresh processes on the certified public stock campaign."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import wallet
from cryptogenesis.codec import canonical


def run(source, pins, directory, *, budget):
    source = source.resolve()
    directory.mkdir(mode=0o700)
    grant = wallet.read_json(source / "comparison.json")["mission"]
    wallet.write_json(directory / "head.json", pins)
    wallet.write_json(directory / "request.json", {"grant": grant})
    def invoke(action, *, journal=False):
        (directory / "response.json").unlink(missing_ok=True)
        cmd = [sys.executable, "-m", "sovereign_compute.omega_cli", action, "--history", str(source),
               "--pins", str(directory / "head.json"), "--input", str(directory / "request.json"),
               "--output", str(directory / "response.json")]
        if journal:
            cmd.extend(["--journal", str(directory / "journal")])
        started = perf_counter_ns()
        subprocess.run(cmd, check=True, capture_output=True)
        return wallet.read_json(directory / "response.json"), (perf_counter_ns() - started) // 1000

    proof, proof_us = invoke("mandate-proof")
    wallet.write_json(directory / "request.json", {"grant": grant, "proof": proof, "max_blocks": budget}, replace=True)
    latencies, totals, phases = [], [], Counter()
    for _ in range(2 * pins["height"] + 1):
        report, elapsed = invoke("mandate-resume", journal=True)
        latencies.append(elapsed)
        totals.append(report["block_reads"])
        phases[report["phase"]] += 1
        if report["block_reads"] > budget:
            raise ValueError("per-process block budget exceeded")
        if report["status"] == "caught-up":
            break
        if report["block_reads"] == 0 or "progress" in report or "stages" in report:
            raise ValueError("catch-up stopped or presented partial state as terminal")
    else:
        raise ValueError("bounded recovery failed to reach the retained head")
    warm, warm_us = invoke("mandate-resume", journal=True)
    if warm["block_reads"] != 0 or warm["progress"] != report["progress"]:
        raise ValueError("a completed journal did not serve the same certified checkpoint")
    stages = list(report["stages"])
    while len(stages) < report["progress"]["stage"]:
        wallet.write_json(directory / "request.json", {"grant": grant, "proof": proof, "max_blocks": budget,
                          "after": stages[-1]["stage"]}, replace=True)
        page, _ = invoke("mandate-resume", journal=True)
        if not page["stages"] or page["block_reads"] != 0:
            raise ValueError("stage pagination did not continue the completed checkpoint")
        stages.extend(page["stages"])
    (directory / "response.json").unlink()
    wallet.write_json(directory / "request.json", {"grant": grant}, replace=True)
    with TemporaryDirectory(dir=directory) as clean:
        # Same verified source, different journal. The legacy command executes the native verifier from genesis.
        cmd = [sys.executable, "-m", "sovereign_compute.omega_cli", "mandate-status", "--history", str(source),
               "--pins", str(directory / "head.json"), "--input", str(directory / "request.json"),
               "--journal", clean, "--output", str(directory / "response.json")]
        started = perf_counter_ns()
        subprocess.run(cmd, check=True, capture_output=True)
        full = wallet.read_json(directory / "response.json")
        full_us = (perf_counter_ns() - started) // 1000
    if any(full[k] != v for k, v in report["progress"].items()):
        raise ValueError("projection differs from a clean native consensus replay")
    completion = sum(totals)
    if completion != 2 * pins["height"]:
        raise ValueError("fresh recovery must authenticate and consume the complete canonical interval")
    return {"chain_id": pins["chain_id"], "height": pins["height"], "tip": pins["tip"], "root": pins["root"],
            "grant": grant, "stage_ends": [row["uses"] for row in stages], "uses": full["uses"],
            "status": full["status"], "spent_test_units": full["spent"], "max_blocks": budget,
            "fresh_recovery_processes": len(totals), "total_seal_reads": completion, "maximum_reads": max(totals),
            "terminal_warm_reads": warm["block_reads"], "phase_counts": dict(phases),
            "median_process_us": int(median(latencies)), "max_process_us": max(latencies),
            "total_recovery_process_us": sum(latencies), "warm_process_us": warm_us, "full_native_status_us": full_us,
            "full_native_proof_generation_us": proof_us, "proof_file_bytes": len(canonical(proof)), "private_journal_bytes": (directory/"journal"/"agent.sqlite3").stat().st_size,
            "trust": "Consumer receives independent terminal chain, height, tip and root. Proof producer and comparison replay native certificates.",
            "process_scope": "Fresh Python interpreter per call on a single host. Includes process launch, imports, file I/O and SQL commits. Excludes customer or multi-host finality claims."}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True, help="separately retained public_commerce pins file")
    parser.add_argument("--budget", type=int, default=8)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        report = run(args.history, wallet.read_json(args.pins)["primary"], Path(tmp)/"recovery", budget=args.budget)
    wallet.write_json(args.output, report)
