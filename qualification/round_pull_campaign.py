"""Compare full-body and conditional round reads on the same 25-seat TEST workload."""

from argparse import ArgumentParser
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage

from cryptogenesis import wallet
from cryptogenesis.codec import canonical

from .consensus_scale_ramp import run
from .round_pull import RoundPullNetwork
from .validation_transcendence import require


def loopback_bytes():
    try:
        return int(Path("/sys/class/net/lo/statistics/tx_bytes").read_text())
    except (OSError, ValueError):
        return None


def compare_arm(output, conditional, halt_seconds):
    output.mkdir(mode=0o700)
    network = None

    def factory(root, ledger, wallets, *, tls):
        nonlocal network
        require(tls, "round pull qualification requires mutual TLS")
        network = RoundPullNetwork(root, ledger, wallets, conditional=conditional)
        return network

    start_cpu = getrusage(RUSAGE_CHILDREN)
    start_bytes = loopback_bytes()
    run(output, halt_seconds, network_factory=factory)
    end_bytes = loopback_bytes()
    end_cpu = getrusage(RUSAGE_CHILDREN)
    results = network.measurements()
    require(results["requests"] == results["full_responses"] + results["reused_responses"]
            + results["unusable_responses"], "peer read counters do not reconcile")
    require((results["reused_responses"] > 0) == conditional, "conditional control did not exercise the selected path")
    details = {"mode": "conditional" if conditional else "full",
               "round_sync": results,
               "loopback_interface_tx_delta": (end_bytes - start_bytes
                                               if start_bytes is not None and end_bytes is not None else None),
               "child_cpu_ms": round(1000 * ((end_cpu.ru_utime + end_cpu.ru_stime)
                                             - (start_cpu.ru_utime + start_cpu.ru_stime))),
               "scope": "Round response-body bytes and whole loopback interface delta, including other loopback traffic"}
    wallet.write_json(output / "round-pull.json", details)
    return details


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("full", "conditional"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--halt-seconds", type=int, choices=range(1, 121), default=6)
    args = parser.parse_args()
    print(canonical(compare_arm(args.output, args.mode == "conditional", args.halt_seconds)).decode("ascii"))


if __name__ == "__main__":
    main()
