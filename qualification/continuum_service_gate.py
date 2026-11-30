"""Exercise the installed Continuum worker in a real offline Linux namespace."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from shutil import copytree, ignore_patterns
from tempfile import TemporaryDirectory

from cryptogenesis import continuum, source_monitor
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import sha256


def response(content):
    return {"status": "observed", "sha256": sha256(content), "bytes": len(content)}


def run(records=None):
    repository = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="continuum-service-gate-") as directory:
        root = Path(directory)
        staging = root / "staging"
        observer, state = root / "observer", root / "research"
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
                    "--bind", str(state), "/research", "--chdir", "/", "/usr/bin/python3", "-ISB"]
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
        isolation = json.loads(subprocess.check_output([*command, "-c", probe], timeout=10))
        isolation["network_namespace_isolated"] = isolation.pop("network_namespace") != str(Path("/proc/self/ns/net").readlink())
        worker = [*command, "/opt/continuum/run-continuum.py", "--observer-state", "/observer",
                  "--state", "/research", "--fixtures", "/opt/continuum/fixtures"]
        step = json.loads(subprocess.check_output(worker, timeout=120))
        followup = json.loads(subprocess.check_output(worker, timeout=10))
        cycle = continuum.show_cycle(state, step["new_cycle"])
        missions = cycle["missions"]
        history = missions["historical-replay"].get("evidence", {})
        verification = history.get("verification", {})
        checks = {
            **isolation,
            "three_fixed_missions_passed": sorted(missions) == ["historical-replay", "portfolio-bounds", "witness-bounds"]
            and all(value["status"] == "passed" for value in missions.values()),
            "outage_and_all_observations_consumed": step["consumed_observations"] == 3
            and step["completed_observation"] == last["observation"],
            "separate_process_resumes_without_duplicate": followup["status"] == "idle"
            and followup["latest_cycle"] == cycle["cycle_receipt"],
            "observer_cursor_unchanged": (observer / "cursor.json").read_bytes() == before,
            "research_only": cycle["approval_authority"] is False,
        }
        report = {
            "schema": "cryptogenesis.research.continuum-service-gate.v1",
            "scope": "controlled observations, staged package, isolated worker, historical public signatures",
            "first_observation": first["observation"], "outage_observation": outage["observation"],
            "final_observation": last["observation"], "cycle_receipt": cycle["cycle_receipt"],
            "evaluator_sources": cycle["evaluator_sources"], "checks": checks,
            "missions": {name: value["status"] for name, value in missions.items()},
            "signed_archives": verification.get("archive_count"), "certified_blocks": verification.get("certified_blocks"),
            "signature_provider": history.get("signature_provider"),
            "passed": all(checks.values()),
        }
        if records is not None:
            records.mkdir(mode=0o700, parents=True)
            copytree(observer, records / "observer", ignore=ignore_patterns(".monitor.lock"))
            copytree(state, records / "research", ignore=ignore_patterns(".monitor.lock"))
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
