"""Replay public V5 certificates on exact source and count proposal previews."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from inspect import getfile
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from cryptogenesis import ledger
from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import Routes


def run(root):
    pin = read_json(root / "TERMINAL.json")
    genesis = read_json(root / "public/genesis.json")
    read = seal_reader(root / "public/seals")
    verified = NativeHistory(genesis, pin["chain_id"], read, retain_blocks=False)
    by_height = Counter()
    preview = ledger.Ledger._preview

    def count(state, body):
        by_height[body["height"]] += 1
        return preview(state, body)

    started = perf_counter_ns()
    cpu_started = process_time_ns()
    children = getrusage(RUSAGE_CHILDREN)
    try:
        with patch.object(ledger.Ledger, "_preview", count):
            terminal, _ = verified.advance(pin["height"], pin["block_id"])
        if terminal.state_commitment() != pin["state_root"]:
            raise ValueError("terminal root mismatch")
        child = getrusage(RUSAGE_CHILDREN)
        metrics = {
            "wall_ns": perf_counter_ns() - started, "python_cpu_ns": process_time_ns() - cpu_started,
            "child_cpu_ns": int((child.ru_utime + child.ru_stime - children.ru_utime - children.ru_stime) * 10**9),
        }
        histogram = {str(calls): heights for calls, heights in Counter(by_height.values()).items()}
        print(canonical({
            "mode": "full pinned keyless replay", "terminal": pin, "proposal_previews": sum(by_height.values()),
            "preview_calls_per_height_histogram": histogram,
            "implementation_sha256": sha256(Path(getfile(Routes)).read_bytes()).hexdigest(), "metrics": metrics,
        }).decode("ascii"))
    finally:
        verified.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("public_evidence", type=Path)
    run(parser.parse_args().public_evidence)
