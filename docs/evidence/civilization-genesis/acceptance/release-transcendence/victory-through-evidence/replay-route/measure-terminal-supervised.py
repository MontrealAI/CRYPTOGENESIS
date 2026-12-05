"""Compare one governed-route validation change on a pinned archived terminal wave."""

import argparse
from collections import defaultdict
from contextlib import ExitStack, closing, contextmanager, nullcontext
from functools import wraps
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import resource
import sys
from time import perf_counter_ns
from unittest.mock import patch


def digest(data):
    return sha256(data).hexdigest()


def file_sha(path):
    return digest(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def load(name, path):
    source = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(source)
    source.loader.exec_module(module)
    return module


def resources():
    return tuple(resource.getrusage(kind) for kind in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))


class Meter:
    def __init__(self):
        self.times = defaultdict(lambda: {"calls": 0, "wall_ns": 0})

    def install(self, stack, owner, method, label):
        original = getattr(owner, method)

        @wraps(original)
        def measured(*args, **kwargs):
            started = perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                recorded = self.times[label]
                recorded["calls"] += 1
                recorded["wall_ns"] += perf_counter_ns() - started

        stack.enter_context(patch.object(owner, method, measured))


def run(freeze_path, prefix, installed, repo, output):
    descriptor = read(freeze_path)
    sys.path.insert(0, str(installed))
    from cryptogenesis import ledger, wallet
    from cryptogenesis.codec import canonical
    from cryptogenesis.submission import transaction_id
    from qualification import round_transcript, unified_network, unified_rules
    from qualification.native_history import NativeHistory, seal_reader
    from sovereign_compute import prague_state_execution

    for module in (ledger, wallet, unified_network, unified_rules, round_transcript, prague_state_execution):
        assert Path(module.__file__).resolve().is_relative_to(installed)
    for name, pin in descriptor["baseline_files"].items():
        assert file_sha(installed / name) == pin, name
    for name, pin in descriptor["candidate_files"].items():
        assert file_sha(repo / name) == pin, name

    candidate_transcript = load("qualification._route_candidate_transcript", repo / "qualification/round_transcript.py")
    with patch.object(round_transcript, "_Rules", candidate_transcript._Rules):
        candidate = load("qualification._route_candidate_rules", repo / "qualification/unified_rules.py")
    candidate.StandardNativeLedger = unified_rules.StandardNativeLedger
    candidate.UnifiedLedger = unified_rules.UnifiedLedger

    class VerifyOnly(unified_network.StandardCrypto):
        def sign(self, key, message):
            raise RuntimeError("observer cannot sign")

        def generate(self, algorithm):
            raise RuntimeError("observer cannot generate a signing key")

    provider = Path(descriptor["libcrypto_path"])
    assert file_sha(provider) == descriptor["libcrypto_sha256"]
    supervisor_path = Path(__file__).with_name("pinned-prague-worker-supervisor.py")
    assert file_sha(supervisor_path) == descriptor["supervisor_sha256"]
    supervisor = load("sovereign_compute._benchmark_supervisor", supervisor_path)
    assert prague_state_execution.specification() == descriptor["execution_specification"]
    assert prague_state_execution.dependencies() == descriptor["execution_dependencies"]

    @contextmanager
    def workers():
        with supervisor.PragueWorkerSupervisor(installed, specification=descriptor["execution_specification"],
                                               dependencies=descriptor["execution_dependencies"], workers=1) as worker:
            with patch.object(prague_state_execution, "Popen", worker.start_guest):
                yield
    assert file_sha(prefix / "SHA256SUMS") == descriptor["archive_manifest_sha256"]
    manifest = {line.split(maxsplit=1)[1]: line.split(maxsplit=1)[0]
                for line in (prefix / "SHA256SUMS").read_text().splitlines()}
    input_files = ["public/genesis.json", "funded-observation.json", "certified-operations.jsonl",
                   "installed-native-stock-replay.json", "workload.json"]
    first, last = descriptor["measured_heights"]
    for name in input_files + [f"public/seals/{height:08}.json" for height in range(1, last + 1)]:
        assert file_sha(prefix / name) == manifest[name], name
    opening = read(prefix / "funded-observation.json")["checkpoint"]
    assert opening["height"] == first - 1
    prior = read(prefix / "installed-native-stock-replay.json")
    assert prior["terminal_reconciled"] and prior["keyless"]
    assert prior["checkpoints"]["funded"] == read(prefix / "funded-observation.json")
    archived = {row["height"]: row for row in map(json.loads, (prefix / "certified-operations.jsonl").read_text().splitlines())}
    assert all(archived[height]["status"] == "committed" for height in range(first, last + 1))
    assert list(archived[height]["phase"] for height in range(first, last + 1)) == descriptor["archived_phases"]
    read_seal = seal_reader(prefix / "public/seals")
    genesis = wallet.read_json(prefix / "public/genesis.json")
    started = perf_counter_ns()
    with closing(NativeHistory(genesis, opening["chain_id"], read_seal, retain_blocks=False,
                               backend=VerifyOnly(memory_library=provider))) as history:
        with workers():
            history.advance(first - 1, opening["block_id"])
        parent = history.ledger
        assert parent.state_commitment() == opening["state_root"]
        opening_time = perf_counter_ns() - started
        print(json.dumps({"prepared_checkpoint": opening, "elapsed_ns": opening_time}), flush=True)
        trials = []
        for label in descriptor["trial_order"]:
            arm = (patch.object(unified_network, "Routes", candidate.Routes)
                   if label == "combined_route" else nullcontext())
            chain = parent.fork()
            chain.crypto = VerifyOnly(memory_library=provider)
            sample = Meter()
            oracle = []
            before = resources()
            started = perf_counter_ns()
            with ExitStack() as context:
                context.enter_context(arm)
                context.enter_context(workers())
                sample.install(context, ledger.Ledger, "_preview", "ledger_preview")
                sample.install(context, ledger.Ledger, "commit", "final_native_commit")
                sample.install(context, prague_state_execution, "_exchange", "prague_worker_and_ipc")
                sample.install(context, unified_network.StandardCrypto, "verify", "post_quantum_verification")
                for height in range(first, last + 1):
                    seal = read_seal(height)
                    chain = unified_network.verify_certified(chain, seal)
                    body = seal["native_block"]["body"]
                    packet, = body["transactions"]
                    txid = transaction_id(packet)
                    row = archived[height]
                    proof = chain._state["compute"]["receipts"][txid]
                    assert chain.height == row["height"] == height and chain.tip == row["block_id"]
                    assert chain.tip == ledger.block_id(body)
                    assert proof["status"] == row["status"]
                    assert proof["fee"] == row["native_fee"] and proof["evm_meter"]["charged_gas"] == row["gas"]
                    assert proof["evm"]["outcome"] == row["evm_outcome"] and txid == row["transaction"]
                    oracle.append({"height": height, "tip": chain.tip, "state_root": body["state_root"],
                                   "phase": row["phase"], "job": row["job"], "transaction": txid,
                                   "receipt_sha256": digest(canonical(proof))})
            elapsed = perf_counter_ns() - started
            after = resources()
            assert chain.state_commitment() == oracle[-1]["state_root"]
            timed = {"arm": label, "wall_ns": elapsed, "stages_inclusive": dict(sample.times),
                     "process_cpu_seconds": after[0].ru_utime + after[0].ru_stime - before[0].ru_utime - before[0].ru_stime,
                     "worker_child_cpu_seconds": after[1].ru_utime + after[1].ru_stime - before[1].ru_utime - before[1].ru_stime,
                     "outcomes_sha256": digest(canonical(oracle))}
            assert sample.times["final_native_commit"]["calls"] == last - first + 1
            assert sample.times["ledger_preview"]["calls"] == (last - first + 1) * (3 if label == "existing_route" else 2)
            trials.append(timed)
            print(json.dumps(timed), flush=True)
        assert len({trial["outcomes_sha256"] for trial in trials}) == 1

        # An ordinary operational refusal. A missing predecessor cannot be skipped.
        refused = {}
        for name, routes in (("existing_route", unified_rules.Routes), ("combined_route", candidate.Routes)):
            chain = parent.fork()
            tested = chain.tip
            with patch.object(unified_network, "Routes", routes):
                try:
                    unified_network.verify_certified(chain, read_seal(first + 1))
                except ledger.LedgerError as error:
                    refused[name] = str(error)
                else:
                    raise AssertionError("missing certified predecessor accepted")
            assert chain.tip == tested
        assert refused["existing_route"] == refused["combined_route"]

    result = {"schema": "sovereign.governed-replay-route-comparison.v1", "status": "PASS_EXACT_TERMINAL_WAVE_REPLAY",
              "descriptor_sha256": file_sha(freeze_path), "benchmark_sha256": file_sha(Path(__file__)),
              "opening": opening, "opening_cpu_and_worker_wall_ns": opening_time,
              "terminal": oracle[-1], "outcomes": oracle, "trials": trials, "missing_predecessor_controls": refused,
              "scope": "Archive-to-state replay of a local valueless pilot terminal wave, with independently compiled installed runtime, explicit same OpenSSL EVP provider and identical opt-in supervised fresh workers in both arms. Timings include supervisor startup and reaping. Stage wall times overlap. Full deployment, signer performance and distributed costs are separate."}
    with output.open("x") as report:
        report.write(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("freeze", "prefix", "installed", "repo", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    args = parser.parse_args()
    run(args.freeze, args.prefix, args.installed, args.repo, args.output)
