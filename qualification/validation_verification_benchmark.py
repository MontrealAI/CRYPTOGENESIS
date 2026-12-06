"""Compare signature-check costs on the same certified 13-seat native block."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.node import Store

from .native_history import NativeHistory, restore, seal_reader
from .round_transcript import DOMAIN
from .unified_network import StandardCrypto
from .unified_rules import Routes


def inputs(root, checkpoint):
    read = seal_reader(root / "seals")
    seal = read(checkpoint["height"])
    block = seal["native_block"]
    body = block["body"]
    genesis = wallet.read_json(root / "genesis.json")
    with closing(NativeHistory(genesis, checkpoint["chain_id"], read)) as history:
        history.advance(checkpoint["height"] - 1, body["parent_hash"])
        parent = history.ledger.fork()
        history.advance(checkpoint["height"], checkpoint["tip"])
        if history.ledger.state_commitment() != checkpoint["state_root"] or parent.validator_count != 13:
            raise ledger.LedgerError("the retained checkpoint must bind this certified 13-seat block")
    routes = Routes(parent, [body], prepared_timeouts=True)
    candidate = ledger.block_id(body)
    messages = (
        (seal["prevotes"]["signatures"], DOMAIN + canonical(
            routes.body(seal["prevotes"]["round"], "prevote", candidate))),
        (seal["precommits"]["signatures"], DOMAIN + canonical(
            routes.body(seal["precommits"]["round"], "precommit", candidate))),
        (block["certificate"], parent.finality_message(body)),
    )
    policies = parent.state["validators"]
    work = [(suite, policies[signer]["keys"][suite], signature, message)
            for votes, message in messages for signer, proof in votes.items()
            for suite, signature in proof.items()]
    if len(work) != 54:
        raise ledger.LedgerError("the matched batch requires three full two-family quorums")
    return work


def sample(backend, workers, work):
    def verify(item):
        return backend.verify(*item)

    def child_ns():
        used = getrusage(RUSAGE_CHILDREN)
        return round((used.ru_utime + used.ru_stime) * 10**9)

    elapsed, cpu, child = perf_counter_ns(), process_time_ns(), child_ns()
    if workers == 1:
        passed = all(map(verify, work))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            passed = all(pool.map(verify, work))
    if not passed:
        raise ledger.LedgerError("verification implementations disagreed on a certified signature")
    return {"elapsed_ns": perf_counter_ns() - elapsed, "cpu_ns": process_time_ns() - cpu + child_ns() - child}


def recover_archive(root, checkpoint, library):
    genesis = wallet.read_json(root / "genesis.json")
    started = perf_counter_ns()
    backend = StandardCrypto() if library is None else StandardCrypto(memory_library=str(library))
    with TemporaryDirectory(prefix="validation-cold-restore-") as scratch:
        destination = Path(scratch) / "observer"
        with closing(NativeHistory(genesis, checkpoint["chain_id"], seal_reader(root / "seals"),
                                   backend=backend)) as history:
            restore(history, checkpoint["height"], checkpoint["tip"], destination)
        with closing(Store(destination, genesis, crypto=backend)) as observer:
            if (observer._pinned_validator is not None
                    or observer.ledger.state_commitment() != checkpoint["state_root"]):
                raise ledger.LedgerError("keyless restoration disagreed with the certified state")
        return perf_counter_ns() - started


def measure(root, checkpoint, libcrypto):
    work = inputs(root, checkpoint)
    executable = OpenSSLCrypto()
    provider = OpenSSLCrypto(memory_library=str(libcrypto))
    choices = [
        ("openssl-cli-serial", executable, 1),
        ("libcrypto-serial", provider, 1),
        ("libcrypto-2-threads", provider, 2),
        ("libcrypto-4-threads", provider, 4),
        ("libcrypto-8-threads", provider, 8),
    ]
    measurements = {name: [] for name, _, _ in choices}
    for name, backend, count in choices:
        sample(backend, count, work)
    # Rotate the arm order between runs to avoid always giving one arm the
    # first or last access to the same local resources.
    for offset in range(len(choices)):
        for name, backend, count in choices[offset:] + choices[:offset]:
            measurements[name].append(sample(backend, count, work))
    recovery = {"openssl-cli": [], "libcrypto": []}
    for order in ((None, libcrypto), (libcrypto, None), (None, libcrypto)):
        for library in order:
            recovery["openssl-cli" if library is None else "libcrypto"].append(
                recover_archive(root, checkpoint, library))
    seal_path = root / "seals" / f'{checkpoint["height"]:08d}.json'
    return {
        "verdict": "PASS",
        "scope": "One host, matched native phase and application signatures. Timing excludes history and state replay "
                 "and includes thread-pool creation and teardown in the threaded arms.",
        "checkpoint": checkpoint,
        "matched_signatures_per_arm_per_repeat": len(work),
        "repeats": len(choices),
        "seal_sha256": sha256(seal_path.read_bytes()).hexdigest(),
        "openssl_version": executable.version,
        "openssl_executable_sha256": sha256(Path(executable.binary).read_bytes()).hexdigest(),
        "libcrypto_sha256": sha256(libcrypto.read_bytes()).hexdigest(),
        "arms": {name: {"samples": stats,
                        "median_elapsed_ns": int(median(s["elapsed_ns"] for s in stats)),
                        "median_cpu_ns": int(median(s["cpu_ns"] for s in stats))}
                 for name, stats in measurements.items()},
        "keyless_recovery": {
            "scope": "Fresh backend and disk-backed observer per sample. Both arms use the same bounded per-instance "
                     "verification cache, verify every retained seal and reopen the observer against the trusted state.",
            "arms": {name: {"elapsed_ns": stats, "median_elapsed_ns": int(median(stats))}
                     for name, stats in recovery.items()},
        },
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("--trusted-checkpoint", type=Path, required=True)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(measure(args.history, wallet.read_json(args.trusted_checkpoint), args.libcrypto),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
