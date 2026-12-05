"""Measure the frozen AGIJobManager replay without changing consensus code."""

from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack, closing
from functools import wraps
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from qualification import chained_peer, native_history, unified_network, versioned_seals
from qualification.checkpoint_sync import state_head
from qualification.agijobmanager_head_to_head import native_lifecycle as workload
from sovereign_compute import prague_state_execution


class Profile:
    def __init__(self):
        self.stack = []
        self.phase = "initialization"
        self.rows = defaultdict(dict)
        self.counts = defaultdict(int)
        self.certificates = []

    def observe(self, owner, name, label, *, detailed=None):
        original = getattr(owner, name)

        @wraps(original)
        def measured(*args, **kwargs):
            category = label(*args, **kwargs) if callable(label) else label
            key = (self.phase, category)
            row = self.rows.setdefault(key, {"calls": 0, "errors": 0, "inclusive_ns": 0,
                                             "exclusive_ns": 0, "maximum_ns": 0})
            row["calls"] += 1
            frame = [0]
            self.stack.append(frame)
            start = perf_counter_ns()
            try:
                result = original(*args, **kwargs)
            except BaseException:
                row["errors"] += 1
                raise
            else:
                if detailed is not None:
                    detailed(result, perf_counter_ns() - start)
                return result
            finally:
                elapsed = perf_counter_ns() - start
                self.stack.pop()
                if self.stack:
                    self.stack[-1][0] += elapsed
                row["inclusive_ns"] += elapsed
                row["exclusive_ns"] += elapsed - frame[0]
                row["maximum_ns"] = max(row["maximum_ns"], elapsed)

        return patch.object(owner, name, measured)

    def exchange(self, result, elapsed):
        _, accounts, slots = result
        self.counts[(self.phase, "account_reads")] += len(accounts)
        self.counts[(self.phase, "slot_reads")] += len(slots)

    def block(self, result, elapsed):
        self.certificates.append({"height": result.height, "replay_ns": elapsed})

    def run(self, stack):
        def openssl(_self, argv, **_kwargs):
            # An argument can contain a temporary path. Retain only approved labels.
            if argv[0] == "pkeyutl":
                return "openssl-cli.verify" if "-verify" in argv else "openssl-cli.other-pkeyutl"
            return "openssl-cli." + argv[0]

        targets = (
            (OpenSSLCrypto, "_run", openssl, None),
            (OpenSSLCrypto, "verify", lambda _self, algorithm, *_: "pq.verify." + algorithm, None),
            (OpenSSLCrypto, "validate_public_key", "pq.public-key-validation", None),
            (native_history, "verify_certified", "history.certificate", self.block),
            (unified_network, "live_intents", "consensus.live-intent", None),
            (unified_network.Routes, "__init__", "consensus.route", None),
            (chained_peer, "verify_phases", "consensus.phases", None),
            (ledger.Ledger, "commit", "state.commit", None),
            (ledger.Ledger, "_preview", "state.preview", None),
            (ledger.Ledger, "_execute", "state.execute", None),
            (ledger.Ledger, "_owned_state_commitment", "state.commitment", None),
            (ledger.Ledger, "_authorize", "authorization.policy", None),
            (prague_state_execution, "_validated_delta", "state.authenticated-delta", None),
            (prague_state_execution, "canonical", "evm.wire-encode", None),
            (prague_state_execution.SlotTree, "get", "state.slot-read", None),
            (prague_state_execution.SlotTree, "write", "state.slot-write", None),
            (prague_state_execution, "_exchange", "evm.worker-and-ipc", self.exchange),
            (prague_state_execution, "Popen", "evm.worker-spawn", None),
            (versioned_seals, "read", "storage.seal-read-and-decode", None),
            (workload, "verify_call", "application.receipt-check", None),
        )
        for owner, name, label, details in targets:
            stack.enter_context(self.observe(owner, name, label, detailed=details))

    def results(self):
        return {
            "stages": [{"phase": phase, "name": name, **row}
                       for (phase, name), row in sorted(self.rows.items())],
            "observations": [{"phase": phase, "name": name, "count": count}
                             for (phase, name), count in sorted(self.counts.items())],
            "certificates": self.certificates,
        }


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "opening", "binding", "terminal", "reference", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("opening", "binding", "terminal", "reference"):
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--libcrypto", type=Path)
    parser.add_argument("--unprofiled", action="store_true")
    parser.add_argument("--preloaded-worker", action="store_true")
    args = parser.parse_args()

    def pinned(name):
        return workload.checked_json(getattr(args, name), getattr(args, name + "_sha256"))

    opening, binding, terminal, reference = (pinned(name) for name in
                                             ("opening", "binding", "terminal", "reference"))
    reference.pop("cold_keyless_replay", None)
    frozen, geth = workload.references()
    genesis = wallet.read_json(args.history / "genesis.json")
    profile = Profile()
    supervisor = None
    elapsed_at, resource_at = perf_counter_ns(), workload.process_resources()
    with ExitStack() as stack:
        if args.preloaded_worker:
            from prague_forkserver_probe import Preloaded

            worker_file = Path(prague_state_execution.__file__).with_name("prague_state_worker.py")
            supervisor = stack.enter_context(Preloaded(worker_file.parent.parent, worker_file))
            stack.enter_context(patch.object(prague_state_execution, "Popen", supervisor.start_guest))
        if not args.unprofiled:
            profile.run(stack)
        if args.libcrypto is None:
            crypto = unified_network.StandardCrypto()
            provider_path = Path(crypto.binary)
        else:
            provider_path = args.libcrypto.resolve(strict=True)
            crypto = unified_network.StandardCrypto(memory_library=provider_path)
        crypto_id = {"version": crypto.version, "name": provider_path.name,
                     "sha256": sha256(provider_path.read_bytes()).hexdigest()}
        history = stack.enter_context(closing(native_history.NativeHistory(
            genesis, opening["chain_id"], native_history.seal_reader(args.history / "seals"),
            retain_blocks=False, backend=crypto)))
        profile.phase = "opening"
        plan = workload.prepare(history, opening, binding, frozen, geth)
        profile.phase = "workload"
        result = workload.verify(history, plan, terminal, frozen, geth)
        if state_head(history.ledger) != terminal:
            raise ValueError("candidate history differs from the retained terminal checkpoint")
    resources = workload.elapsed_resources(elapsed_at, resource_at)
    if canonical(result) != canonical(reference):
        raise ValueError("candidate replay differs from the exact retained result")
    report = {"schema": "sovereign.agijobmanager-keyless-replay-profile/v3",
              "backend": "explicit-evp" if args.libcrypto else "stock-cli",
              "profiler_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "profiled": not args.unprofiled, "provider": crypto_id,
              "result_sha256": sha256(canonical(result)).hexdigest(),
              "status": "PASS_EXACT_FROZEN_REPLAY", "calls": len(result["calls"]),
              "terminal": terminal, "resources": resources, **profile.results()}
    report["worker_launch"] = ({"mode": "preloaded-fresh-child", "fresh_children": len(supervisor.children),
                                "preload_ns": supervisor.preload_ns}
                               if supervisor else {"mode": "stock-one-shot"})
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({key: report[key] for key in ("backend", "status", "resources", "result_sha256")}))


if __name__ == "__main__":
    main()
