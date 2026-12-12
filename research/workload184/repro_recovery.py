"""Interrupt a disposable public-history reader. Replay from genesis in a new process.

This is an observer restart over already retained, local public files. It does
not simulate validator restart, loss of a physical site, or disk cache eviction.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_rules import StandardNativeLedger

if __package__:
    from . import plan, repro
else:
    import plan, repro


def interrupt(root, at):
    """Read only public files. Stop only this short-lived observer process."""
    receipt = json.loads((root / "receipt.json").read_bytes(), object_pairs_hook=repro.unique)
    steps, _ = repro.bind_rows(receipt["rows"], plan.schedule(receipt["seed"]))
    genesis = loads((root / "genesis.json").read_bytes())
    balances, jobs = repro.check_start(genesis), {}
    chain = StandardNativeLedger(genesis, OpenSSLCrypto())
    with (root / "seals.jsonl").open("rb") as reader:
        for height in range(1, at+1):
            frame = reader.readline(MAX_BYTES+2)
            repro.require(frame.endswith(b"\n") and len(frame) <= MAX_BYTES + 1, "invalid public frame")
            chain = repro.check_step(chain, loads(frame[:-1]), steps[height], balances, jobs)
        checkpoint = {"height": chain.height, "tip": chain.tip, "state_root": chain.state_commitment(),
                      "escrow": {k: row["escrow"] for k, row in jobs.items() if row["escrow"]}}
        print(json.dumps(checkpoint), flush=True)
        os.kill(os.getpid(), signal.SIGKILL)


def cpu_ns():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((usage.ru_utime + usage.ru_stime) * 10**9)


def recover(root, at):
    reference = json.loads((root / "readback.json").read_bytes(), object_pairs_hook=repro.unique)
    seed = reference["seed"]
    begin_cpu = cpu_ns()
    before = subprocess.run([sys.executable, __file__, str(root), "--interrupt-at", str(at)],
                            capture_output=True, timeout=256)
    repro.require(before.returncode == -signal.SIGKILL, "observer interruption not confirmed")
    start = time.monotonic_ns()
    start_cpu = cpu_ns()
    after = subprocess.run([sys.executable, repro.__file__, str(root)],
                           stdout=subprocess.PIPE, check=True, timeout=256)
    restored, = json.loads(after.stdout, object_pairs_hook=repro.unique)
    repro.require(restored == reference and restored["height"] == 41 and restored["escrow"] == 0,
                  "restored observer differs from the original public receipt")
    elapsed = time.monotonic_ns() - start
    restart_cpu = cpu_ns() - start_cpu
    checkpoint = json.loads(before.stdout, object_pairs_hook=repro.unique)
    expected = {} if at == 20 else {seed + ("-paid" if at == 35 else "-refund"): 20}
    repro.require(checkpoint["height"] == at and checkpoint["escrow"] == expected,
                  "wrong interruption point or outstanding liability")
    return {"case": root.name, "seed": seed, "interruption": checkpoint, "signal": "SIGKILL",
            "receipt_sha256": restored["sha256"]["receipt.json"], "terminal_tip": restored["tip"],
            "terminal_escrow": restored["escrow"], "replayed_certificates": restored["height"],
            "prefix_cpu_ns": start_cpu-begin_cpu, "restart_cpu_ns": restart_cpu,
            "restart_wall_ns": elapsed, "within_256s": elapsed <= 256*10**9}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--interrupt-at", type=int, choices=(20, 35, 40), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.interrupt_at is not None:
        interrupt(args.runs[0], args.interrupt_at)
    results = [recover(root, at) for at in (20, 35, 40) for root in args.runs]
    print(json.dumps({"scope": "public TEST observer replay on local retained history",
                      "reader_sha256": sha256(Path(repro.__file__).read_bytes()).hexdigest(),
                      "cpu_affinity": sorted(os.sched_getaffinity(0)), "trials": results},
                     indent=2, sort_keys=True))
