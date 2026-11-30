"""Measure matched single-family and multi-family OpenSSL operations."""

import argparse
import base64
import itertools
import json
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile
from time import perf_counter_ns

from cryptogenesis import client, codec, crypto, testnet


def benchmark(samples):
    public, private = crypto.generate()
    payload = codec.message("benchmark", {"from": "alice", "to": "bob", "amount": 7, "nonce": 1})
    policies = [(name,) for name in crypto.ALGORITHMS]
    policies.extend(itertools.combinations(crypto.ALGORITHMS, 2))
    rows = []
    for allowed in policies:
        sign_times, verify_times = [], []
        for _ in range(samples):
            started = perf_counter_ns()
            signatures = crypto.sign(private, payload, allowed)
            signed = perf_counter_ns()
            accepted = crypto.verify(public, payload, signatures, allowed, len(allowed))
            verified = perf_counter_ns()
            if not accepted:
                raise RuntimeError("benchmark signature verification failed")
            sign_times.append(signed - started)
            verify_times.append(verified - signed)
        rows.append({
            "algorithms": list(allowed),
            "threshold": len(allowed),
            "raw_signature_bytes": sum(len(base64.b64decode(value)) for value in signatures.values()),
            "encoded_signature_bundle_bytes": len(codec.canonical(signatures)),
            "sign_ns_samples": sign_times,
            "verify_ns_samples": verify_times,
            "sign_ns_median": int(statistics.median(sign_times)),
            "verify_ns_median": int(statistics.median(verify_times)),
        })
    return {
        "measurement": "Local signing and verification including OpenSSL CLI and temporary file overhead",
        "platform": platform.platform(),
        "python": platform.python_version(),
        "openssl": subprocess.check_output(["openssl", "version"], text=True).strip(),
        "samples_per_policy": samples,
        "signed_message_bytes": len(payload),
        "policies": rows,
    }


def chain_benchmark(samples):
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-benchmark-") as directory:
        path = Path(directory) / "chain"
        testnet.initialize(path)
        with testnet.Testnet(path) as network:
            state = network.status()["state"]
            latencies = []
            series_started = perf_counter_ns()
            for _ in range(samples):
                transaction = client.transfer(state, network.keys("alice"), "alice", "bob", 1)
                started = perf_counter_ns()
                result = network.submit(transaction)
                network.wait(lambda: network.converged(result["height"]))
                latencies.append(perf_counter_ns() - started)
                state = result["state"]
            duration = perf_counter_ns() - series_started
            return {
                "scope": "serial local transfers with signing and four-validator convergence",
                "validators": len(network.peers),
                "confirmed_transfers": samples,
                "wall_ns": duration,
                "serial_transfers_per_second": samples * 1_000_000_000 / duration,
                "submit_to_all_nodes_ns_samples": latencies,
                "median_submit_to_all_nodes_ns": int(statistics.median(latencies)),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--chain", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.samples <= 100:
        parser.error("--samples must be between 1 and 100")
    report = benchmark(args.samples)
    if args.chain:
        report["chain"] = chain_benchmark(args.samples)
    output = json.dumps(report, indent=2) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
