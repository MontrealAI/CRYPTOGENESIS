"""Exercise the installed Continuum worker in a real offline Linux namespace."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from shutil import copytree, ignore_patterns
from tempfile import TemporaryDirectory

from cryptogenesis import continuum, research_quarantine, source_monitor
from cryptogenesis.codec import canonical, loads
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import read_bounded, sha256


def response(content):
    return {"status": "observed", "sha256": sha256(content), "bytes": len(content), "_payload": content}


def _construction_inputs(repository, root):
    suite = read_bounded(repository / "qualification" / "continuum_research_reviewed.json", 256 * 1024)
    if sha256(suite) != "b01a32018c05bd93217cc4c7d51a1dd8648a7bec6fe2e10333ee294bdb4799af":
        raise ValueError("research fixture differs from the previously reviewed suite")
    task, = (row["task"] for row in loads(suite)["cases"] if row["task"]["id"] == "fresh-r27-round-restoration")
    task_file, policy_file = root / "defensive-task.json", root / "reviewer-policy.json"
    policy = {
        "schema": research_quarantine.POLICY, "kind": research_quarantine.PROGRAM_KIND,
        "scope": research_quarantine.PROGRAM_PROFILE, "task": task, "facts": {},
        "approved_generators": [research_quarantine.reviewed_generator_digest()],
        "verifier_sources": research_quarantine.verifier_identity(),
        "qualification_limits": {"minimum_resolved": 32, "maximum_evidence_units": 640},
    }
    task_file.write_bytes(canonical(task))
    policy_file.write_bytes(canonical(policy))
    return task_file, policy_file, sha256(task_file.read_bytes()), sha256(policy_file.read_bytes())


def _construct_and_review(builder_base, state, cycle, prepared):
    task_file, policy_file, task_pin, policy_pin = prepared
    mount = ["--ro-bind", str(task_file), "/defensive-task.json"]
    authorization_probe = """
import json
from pathlib import Path
import sys

try:
    with Path("/defensive-task.json").open("ab"):
        pass
except OSError:
    task_read_only = True
else:
    task_read_only = False
print(json.dumps({"construction_task_read_only": task_read_only,
                  "reviewer_policy_absent_from_builder": not Path(sys.argv[1]).exists()}))
"""
    isolation = json.loads(subprocess.check_output(
        [*builder_base, *mount, "/usr/bin/python3", "-ISB", "-c", authorization_probe, str(policy_file)],
        timeout=10))
    entry = ["/usr/bin/python3", "-ISB", "/opt/continuum/run-continuum.py"]
    build = [*builder_base, *mount, *entry, "--state", "/research",
             "--construct-candidate", "/defensive-task.json", "--task-sha256", task_pin,
             "--review-policy-sha256", policy_pin, "--parent-cycle", cycle]
    stage = json.loads(subprocess.check_output(build, timeout=20))
    review_policy = ["--policy", str(policy_file), "--policy-sha256", policy_pin]
    reviewer = [sys.executable, "-m", "cryptogenesis.research_quarantine", "--state", str(state)]
    decision = json.loads(subprocess.check_output(
        [*reviewer, "review", stage["stage_receipt"], *review_policy], timeout=20))
    arguments = [stage["stage_receipt"], decision["review_receipt"], *review_policy]
    independent = json.loads(subprocess.check_output([*reviewer, "verify", *arguments], timeout=20))
    export = (json.loads(subprocess.check_output([*reviewer, "export", *arguments], timeout=20))
              if decision["decision"] == "eligible-for-research-review" else None)
    return stage, decision, independent == decision, export, isolation


def run(records=None):
    repository = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="continuum-service-gate-") as directory:
        root = Path(directory)
        staging = root / "staging"
        observer, state = root / "observer", root / "research"
        construction_inputs = _construction_inputs(repository, root)
        state.mkdir(mode=0o700)
        subprocess.run(["sh", str(repository / "deploy/install-continuum.sh")],
                       env={**os.environ, "CONTINUUM_STAGE_ROOT": str(staging)},
                       check=True, capture_output=True, timeout=10)
        app = staging / Path.home().relative_to("/") / ".local/share/cryptogenesis-continuum/app"
        first = source_monitor.poll(observer, fetch=lambda _: response(b"reviewed fixture before"))
        outage = source_monitor.poll(observer, fetch=lambda _: {"status": "unavailable", "error": "fixture outage"})
        changed = {PUBLIC_SOURCES[name] for name in (
            "nist_pq_signatures_round_3", "openssl_35_advisories", "ietf_scitt_mmr_receipts",
        )}
        last = source_monitor.poll(observer, fetch=lambda url: response(
            b"reviewed fixture after" if url in changed else b"reviewed fixture before"))
        before = (observer / "cursor.json").read_bytes()

        # Use an empty network namespace supplied by unshare. Bubblewrap can
        # then leave its loopback interface untouched in restricted runners.
        command = ["unshare", "--user", "--map-root-user", "--net",
                   "bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session", "--clearenv",
                   "--setenv", "HOME", "/nonexistent", "--setenv", "LANG", "C.UTF-8",
                   "--setenv", "PATH", "/usr/bin:/bin", "--dev", "/dev", "--tmpfs", "/tmp", "--proc", "/proc"]
        for path in ("/usr/bin", "/usr/lib", "/usr/sbin", "/bin", "/sbin", "/lib", "/lib64", "/etc/ld.so.cache"):
            if Path(path).exists():
                command.extend(("--ro-bind", path, path))
        command += ["--ro-bind", str(app), "/opt/continuum", "--ro-bind", str(observer), "/observer",
                    "--bind", str(state), "/research", "--chdir", "/"]
        python = [*command, "/usr/bin/python3", "-ISB"]
        probe = """
import json
from pathlib import Path
try:
    Path("/observer/isolation-probe").touch()
except OSError:
    read_only = True
else:
    read_only = False
print(json.dumps({
    "observer_read_only": read_only,
    "host_home_absent": not Path("/home").exists(),
    "loopback_only": {line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]} == {"lo"},
    "network_namespace": str(Path("/proc/self/ns/net").readlink()),
}))
"""
        isolation = json.loads(subprocess.check_output([*python, "-c", probe], timeout=10))
        isolation["network_namespace_isolated"] = isolation.pop("network_namespace") != str(Path("/proc/self/ns/net").readlink())
        worker = [*python, "/opt/continuum/run-continuum.py", "--observer-state", "/observer",
                  "--state", "/research", "--fixtures", "/opt/continuum/fixtures"]
        step = json.loads(subprocess.check_output(worker, timeout=120))
        followup = json.loads(subprocess.check_output(worker, timeout=10))
        cycle = continuum.show_cycle(state, step["new_cycle"])
        candidate, review, evidence_replay, exported, construction_isolation = _construct_and_review(
            command, state, cycle["cycle_receipt"], construction_inputs)
        missions = cycle["missions"]
        history = missions["historical-replay"].get("evidence", {})
        verification = history.get("verification", {})
        checks = {
            **isolation,
            **construction_isolation,
            "offline_worker_compiled_source_binding": all(
                cycle["source_experiment"]["sources"][key]["binding_decisions"] ==
                ["consistent", "consistent", "inconsistent", "inconsistent"]
                for key in ("nist_pq_signatures_round_3", "openssl_35_advisories", "ietf_scitt_mmr_receipts")),
            "three_fixed_missions_passed": sorted(missions) == ["historical-replay", "portfolio-bounds", "witness-bounds"]
            and all(value["status"] == "passed" for value in missions.values()),
            "outage_and_all_observations_consumed": step["consumed_observations"] == 3
            and step["completed_observation"] == last["observation"],
            "separate_process_resumes_without_duplicate": followup["status"] == "idle"
            and followup["latest_cycle"] == cycle["cycle_receipt"],
            "observer_cursor_unchanged": (observer / "cursor.json").read_bytes() == before,
            "research_only": cycle["approval_authority"] is False,
            "offline_worker_constructed_quarantined_program": candidate["state"] == "quarantined"
            and candidate["explored_states"] > 1 and candidate["parent_cycle"] == cycle["cycle_receipt"],
            "independent_review_checked_all_64_assignments": review["decision"] == "eligible-for-research-review"
            and review["result"]["metrics"]["assignments"] == 64,
            "review_receipt_replays_and_binds_exported_data": evidence_replay
            and exported is not None and exported["review"] == review,
            "candidate_and_review_have_no_authority": all(candidate[flag] is False and review[flag] is False
                                                         for flag in research_quarantine.NO_AUTHORITY),
        }
        report = {
            "schema": "cryptogenesis.research.continuum-service-gate.v1",
            "scope": "controlled observations, isolated worker, signed history and independently checked typed construction",
            "first_observation": first["observation"], "outage_observation": outage["observation"],
            "final_observation": last["observation"], "cycle_receipt": cycle["cycle_receipt"],
            "evaluator_sources": cycle["evaluator_sources"], "checks": checks,
            "missions": {name: value["status"] for name, value in missions.items()},
            "signed_archives": verification.get("archive_count"), "certified_blocks": verification.get("certified_blocks"),
            "signature_provider": history.get("signature_provider"),
            "construction": candidate, "candidate_review": review,
            "passed": all(checks.values()),
        }
        if records is not None:
            records.mkdir(mode=0o700, parents=True)
            copytree(observer, records / "observer", ignore=ignore_patterns(".monitor.lock"))
            copytree(state, records / "research", ignore=ignore_patterns(".monitor.lock"))
            for source in construction_inputs[:2]:
                (records / source.name).write_bytes(source.read_bytes())
            if exported:
                (records / "reviewed-candidate.json").write_bytes(canonical(exported))
            (records / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="ascii")
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, help="retain the complete public test receipts in a new directory")
    args = parser.parse_args()
    report = run(args.records)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
