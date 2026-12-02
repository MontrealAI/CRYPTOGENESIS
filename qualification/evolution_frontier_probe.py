"""Replay a pinned publication plus two explicitly controlled changes through the installed observer/worker."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess

from cryptogenesis import continuum, source_monitor
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import sha256


PUBLISHER = "487d55985d80f85f6b749248c513ec43eae38336"
TARGET = "anthropic_lattice_readme"
README = "lattices/README.md"


def measure(repo):
    raw = subprocess.run(["git", "-C", str(repo), "show", PUBLISHER + ":" + README], timeout=20,
                         check=True, capture_output=True).stdout
    if not 1 <= len(raw) <= 768 * 1024:
        raise ValueError("publisher source exceeds its observation bound")
    snapshots = (raw, raw + b"\n\n", raw + b"\n\nControlled observation test: verify proof parameters.\n")
    with TemporaryDirectory(prefix="evolution-frontier-control-") as tmp:
        observer, state = Path(tmp) / "observer", Path(tmp) / "worker"
        events = []
        for version in (snapshots[0], None, snapshots[1], snapshots[2]):
            def fetch(url):
                if url != PUBLIC_SOURCES[TARGET] or version is None:
                    return {"status": "unavailable", "error": "controlled gap"}
                return {"status": "observed", "bytes": len(version), "sha256": sha256(version), "_payload": version}
            observation = source_monitor.poll(observer, fetch=fetch)
            run = continuum.advance(observer, state)
            event = {"outcome": observation["source_outcomes"][TARGET], "worker": run["status"]}
            if run["new_cycle"]:
                cycle = continuum.show_cycle(state, run["new_cycle"])
                event.update(cycle=run["new_cycle"], projections=cycle["source_experiment"]["sources"][TARGET],
                             missions={name: item["status"] for name, item in cycle["missions"].items()})
            events.append(event)
        if (events[2]["projections"]["lexical_sequence_changed"] or not events[3]["projections"]["lexical_sequence_changed"]
                or events[3]["projections"]["changed_term_counts"].get("proof", [0, 0])[1]
                - events[3]["projections"]["changed_term_counts"].get("proof", [0, 0])[0] != 1
                or continuum.advance(observer, state)["status"] != "idle"):
            raise ValueError("changed-source qualification or idle restart failed")
        return {"source": PUBLISHER, "file": README, "source_sha256": sha256(raw), "events": events,
                "scope": "Pinned public bytes, one modeled outage and two authored changes. These controls are separate from live source checks.",
                "approval_authority": False}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    print(json.dumps(measure(parser.parse_args().source), indent=2, sort_keys=True))
