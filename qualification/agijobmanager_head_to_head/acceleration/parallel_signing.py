"""Measure isolated dual-PQ signing for three distinct validators on fresh vote transcripts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import secrets
import time
from statistics import median

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.round_transcript import DOMAIN


def timers():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    wall, cpu = timers()
    return {"wall_ns": wall - start[0], "process_cpu_ns": cpu - start[1]}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def signature_bundle(provider, keys, message):
    return wallet.sign_message(provider, keys, message)


def votes(pool, provider, validators, message):
    if pool is None:
        return [signature_bundle(provider, keys, message) for keys in validators]
    tasks = [pool.submit(signature_bundle, provider, keys, message) for keys in validators]
    return [task.result(timeout=20) for task in tasks]


def verify(backends, signers, signatures, message):
    families = set(ledger.PQ_ONLY_ALGORITHMS)
    require(len(signatures) == len(signers) == 3, "round requires three distinct approvals")
    for keys, pair in zip(signers, signatures, strict=True):
        require(set(keys) == set(pair) == families, "validator lacks a native signature family")
        for backend in backends:
            require(all(backend.verify(kind, keys[kind].public_key, signature, message)
                        for kind, signature in pair.items()), "backend disagrees on a certified vote signature")


def quantile(values, fraction):
    return sorted(values)[math.ceil(len(values) * fraction) - 1]


def summary(sample):
    return {k: {"median_ns": int(median(r[k] for r in sample)),
                "p90_ns": quantile([r[k] for r in sample], .9),
                "max_ns": max(r[k] for r in sample)}
            for k in ("wall_ns", "process_cpu_ns")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--libcrypto", type=Path, required=True)
    p.add_argument("--pairs", type=int, choices=range(5, 16), default=12)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    require(len(cpus) == 3, "select three CPUs using taskset for the matched signing experiment")
    lib = args.libcrypto.resolve(strict=True)
    provider = OpenSSLCrypto(memory_library=lib)
    stock = OpenSSLCrypto()
    signers = [wallet.new_keys(provider, ledger.PQ_ONLY_ALGORITHMS) for _ in range(3)]
    require(len({keys[kind].public_key for keys in signers for kind in keys}) == 6,
            "signing trial unexpectedly reused a public key")
    seed = secrets.token_hex(32)
    chain = digest("r21-isolated-vote-cost-fixture/v1", seed)
    public_roster = [{kind: key.public_key for kind, key in keys.items()} for keys in signers]
    roster = digest("r21-isolated-vote-cost-roster/v1", public_roster)

    def message(height):
        return DOMAIN + canonical({"chain_id": chain, "height": height,
            "parent": digest("r21-vote-cost-parent/v1", {"seed": seed, "height": height}),
            "epoch": 0, "roster": roster, "round": 0, "phase": "prevote",
            "proposal": digest("r21-vote-cost-proposal/v1", {"seed": seed, "height": height})})

    rows = {"serial": [], "threads": []}
    seen = []
    start = timers()
    pending_serial = votes(None, provider, signers, message(1))
    cold_serial = elapsed(start)
    start = timers()
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="dual-pq-bench") as pool:
        pending_parallel = votes(pool, provider, signers, message(2))
        cold_parallel = elapsed(start)
        seen.extend(((message(1), pending_serial), (message(2), pending_parallel)))
        for position in range(args.pairs):
            labels = ("serial", "threads") if position % 2 == 0 else ("threads", "serial")
            for offset, label in enumerate(labels):
                transcript = message(3 + 2 * position + offset)
                start = timers()
                signatures = votes(pool if label == "threads" else None, provider, signers, transcript)
                rows[label].append(elapsed(start))
                seen.append((transcript, signatures))
    require(len({sha256(m).hexdigest() for m, _ in seen}) == len(seen), "a vote transcript was signed twice")
    backends = provider, stock
    for transcript, signatures in seen:
        verify(backends, signers, signatures, transcript)
    known, bundles = seen[0]
    wrong = message(len(seen) + 1)
    for backend in backends:
        for kind, signature in bundles[0].items():
            own, other = signers[0][kind].public_key, signers[1][kind].public_key
            require(not backend.verify(kind, own, signature, wrong) and
                    not backend.verify(kind, other, signature, known), "adverse vote verification did not refuse")
    result = {"status": "PASS_BOUNDED_VALUELESS_VOTE_SIGNING_COMPARISON",
        "scope": "local signing microbenchmark, fresh synthetic prevote domain, no signed history or key export",
        "provider": {"version": provider.version, "crypto_sha256": sha256(lib.read_bytes()).hexdigest(),
                     "stock_cli_version": stock.version},
        "affinity": cpus, "paired_samples": args.pairs, "votes_per_trial": 3, "families_per_vote": 2,
        "cold_first_trial_ns": {"serial": cold_serial, "threads_including_pool_start": cold_parallel},
        "sample": rows, "summary": {label: summary(records) for label, records in rows.items()},
        "individual_signatures_verified_by_both_backends": len(seen) * 6,
        "negative_controls": ["wrong transcript refused", "other validator public key refused"],
        "note": "CPU comparison charges all worker thread CPU. Private keys and test signatures stay in process memory."}
    with args.output.open("x", encoding="ascii") as output:
        output.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
