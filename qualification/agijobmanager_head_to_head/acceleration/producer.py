"""Certify the frozen AGIJobManager workflow in a new valueless local lab."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing, contextmanager
from hashlib import sha256
from inspect import getfile
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.node import Store
from cryptogenesis.submission import transaction_id
from qualification import unified_rules, wallet_journey
from qualification.agijobmanager_head_to_head import native_lifecycle as workload
from qualification.checkpoint_sync import state_head
from qualification.live_admission import LiveRoutes, TransferQueue
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from sovereign_compute import prague_state_execution as execution

from fresh_fixture import build
from profile_replay import Profile


V5_SPECIFICATION = (
    "a0910ebb52d271dac6e878c753bcf14b75d72931d390b3e24d9bf4dfe61de4304c4953c73c250b93087f60e64e2047c1:"
    "3d328ee45b275a37bb7fe2936a6b43c25ccf797f36ccfc4ac72b20fe1c92aec4f596bdeb27c58a42120150804f79ac39")
V5_DEPENDENCIES = (
    "2388928b81ee7939815ef8a7846aa2482d8258ee3264cfa43f517cad1068ea0ea701251ed33154ca02e6aa18bad8731e:"
    "0d4cb22cf519fd0c36764af51214ca078954c22b229c5f9db6537586d763bd538d15935720555ad827e23e6bf34c4155")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def worker_launcher(mode):
    if mode == "stock":
        yield None
        return
    worker = Path(execution.__file__).resolve().with_name("prague_state_worker.py")
    if mode == "preloaded":
        from prague_forkserver_probe import Preloaded

        launcher = Preloaded(worker.parent.parent, worker)
    else:
        from sovereign_compute.prague_worker_supervisor import PragueWorkerSupervisor

        launcher = PragueWorkerSupervisor(worker.parent.parent, specification=V5_SPECIFICATION,
                                          dependencies=V5_DEPENDENCIES)
    with launcher as supervisor:
        with patch.object(execution, "Popen", supervisor.start_guest):
            yield supervisor


def profile_producer(profile, stack):
    profile.run(stack)
    for owner, name, label in (
        (wallet, "sign_message", "signing.dual-pq-envelope"),
        (OpenSSLCrypto, "sign", lambda _self, key, _message: "signing." + key.algorithm),
        (TransferQueue, "admit", "admission.durable-authorized-intent"),
        (TransferQueue, "pending", "scheduling.load-pending"),
        (TransferQueue, "prune", "admission.reconcile-pending"),
        (ledger.Ledger, "prepare_block", "proposal.prepare"),
        (LiveRoutes, "add", "consensus.validate-proposal-route"),
        (wallet_journey, "verify_certified", "consensus.verify-seal"),
        (Store, "commit", "persistence.commit-block"),
        (wallet, "write_json", "persistence.durable-file"),
    ):
        stack.enter_context(profile.observe(owner, name, label))


def percentile(samples, fraction):
    ordered = sorted(samples)
    return ordered[max(0, (len(ordered) * fraction + 99) // 100 - 1)]


def run_workload(fixture, observer_store, queue, public, plan, profile_clock, frozen, geth):
    opening, binding = plan["opening"], plan["binding"]
    require(state_head(fixture.ledger) == state_head(observer_store.ledger) == opening,
            "producer and storage do not begin at the same committed state")
    result = []
    reader = workload.Reader(fixture.ledger, binding)
    native_points = reader.addresses | {"manager": reader.manager, "token": reader.token}
    geth_points = geth["roles"] | {"manager": geth["manager"], "token": geth["token"]}
    reference = workload.geth_steps(frozen["workload"], geth)
    journal = public / "journal"

    for call, comparison in zip(plan["calls"], reference, strict=True):
        tick = perf_counter_ns()
        parent = fixture.ledger
        body = call["body"]
        height = parent.height + 1
        require(parent.transaction("compute", body["actor"], body["payload"], valid_for=1) == body,
                "signed intent differs from the prospectively frozen call")
        operation = {"index": call["index"], "height": height,
                     "timestamp": call["certified_unix"], "parent": parent.tip,
                     "intent_sha256": sha256(canonical(body)).hexdigest()}
        wallet.write_json(journal / f"{height:08d}-intent.json", operation)

        signature = wallet.sign_message(parent.crypto, fixture.keys[body["actor"]], ledger.tx_message(body))
        require(set(signature) == set(ledger.PQ_ONLY_ALGORITHMS), "owner intent lacks the two required signatures")
        envelope = ledger.envelope(body, signature)
        accepted = queue.admit(parent, envelope)
        require(accepted["accepted"] and not accepted["duplicate"], "fresh intent was not newly admitted")
        scheduled = queue.pending()
        require(scheduled == [envelope], "queue differed from the frozen one-intent schedule")

        certified_at = perf_counter_ns()
        fixture.include(scheduled[0], timestamp=call["certified_unix"])
        consensus_ns = perf_counter_ns() - certified_at
        seal = fixture.seals.pop()
        after = fixture.ledger
        txid = transaction_id(envelope)
        seal_path = public / "seals" / f"{height:08d}.json"
        wallet.write_json(seal_path, seal)
        observer_store.commit(seal["native_block"])
        require(state_head(after) == state_head(observer_store.ledger), "persistent store differs from the certified state")
        queue.prune(after)
        require(not queue.pending(), "certified intent remained queued")
        outcome = workload.verify_call(parent, after, seal["native_block"], call,
                                       native_points, geth_points, comparison)
        operation.update({"label": call["label"], "txid": txid, "seal_bytes": seal_path.stat().st_size,
                          "native_fee_test_atomic": outcome["fee_test_atomic"], "consensus_and_preview_ns": consensus_ns,
                          "elapsed_ns": perf_counter_ns() - tick, "outcome": outcome})
        wallet.write_json(journal / f"{height:08d}-certified.json", operation)
        result.append(operation)
        print(json.dumps({"arm": profile_clock, "height": height, "elapsed_ms": round(operation["elapsed_ns"] / 1e6, 1)}),
              flush=True)
    return result


def run(args):
    root = args.output.resolve()
    require(root.is_relative_to(Path("/tmp")) and not root.exists(),
            "choose a new disposable output directory under /tmp")
    require((args.worker == "stock") == (args.libcrypto is None),
            "stock requires CLI and a candidate requires an explicit libcrypto path")
    root.mkdir(mode=0o700)
    public = root / "public"
    frozen, geth = workload.references()
    require(execution.specification() == V5_SPECIFICATION and execution.dependencies() == V5_DEPENDENCIES,
            "execution differs from the frozen historical V5 descriptor")
    if args.libcrypto is None:
        crypto = StandardCrypto()
        provider = Path(crypto.binary)
    else:
        provider = args.libcrypto.resolve(strict=True)
        crypto = StandardCrypto(memory_library=provider)
    start = perf_counter_ns()
    with ExitStack() as retained:
        with worker_launcher(args.worker):
            genesis, fixture, binding = build(public, crypto, args.arm, args.app, args.build, args.compiler, args.modules)
            opening = wallet.read_json(public / "opening.json")
            require(binding == wallet.read_json(public / "binding.json"), "deployment binding differs from durable copy")
            store = retained.enter_context(closing(Store(root / "producer-store", genesis, crypto=crypto)))
            with closing(NativeHistory(genesis, opening["chain_id"], seal_reader(public / "seals"),
                                       retain_blocks=False, backend=crypto)) as history:
                history.advance(opening["height"], opening["block_id"])
                for height in range(1, opening["height"] + 1):
                    store.commit(history.read_seal(height)["native_block"])
                plan = workload.prepare(history, opening, binding, frozen, geth)
            wallet.write_json(public / "frozen-plan.json", plan)
            plan_pin = file_hash(public / "frozen-plan.json")
            require(plan_pin == sha256(canonical(plan) + b"\n").hexdigest(), "durable plan commitment differs")
            queue = retained.enter_context(closing(TransferQueue(root / "admission.sqlite3", fixture.ledger, governed=True)))

        setup_ns = perf_counter_ns() - start
        profile = Profile()
        sampled_at, resource_at = perf_counter_ns(), workload.process_resources()
        with ExitStack() as measured:
            supervisor = measured.enter_context(worker_launcher(args.worker))
            profile_producer(profile, measured)
            profile.phase = "signed-production"
            calls = run_workload(fixture, store, queue, public, plan, args.arm, frozen, geth)
            terminal = state_head(fixture.ledger)
            require(terminal["height"] == opening["height"] + 28, "incorrect terminal height")
            wallet.write_json(public / "terminal.json", terminal)
        spend = workload.elapsed_resources(sampled_at, resource_at)
    samples = [row["elapsed_ns"] for row in calls]
    report = {
        "schema": "sovereign.acceleration.frozen-producer/v1",
        "scope": "new isolated TEST network with fresh in-memory signer keys, one local four-seat round fixture and one durable store",
        "arm": args.arm, "worker": args.worker, "source": args.source, "native_freeze_source": frozen["native"]["source"],
        "provider": {"version": crypto.version, "name": provider.name, "sha256": file_hash(provider)},
        "execution_specification": V5_SPECIFICATION, "execution_dependencies": V5_DEPENDENCIES,
        "local_cpu_affinity": sorted(os.sched_getaffinity(0)),
        "implementation_sha256": {name: file_hash(Path(path)) for name, path in {
            "producer": __file__, "fresh_fixture": getfile(build), "round_routes": unified_rules.__file__,
            "worker_launcher": getfile(type(supervisor)) if supervisor is not None else execution.__file__,
        }.items()},
        "opening": opening, "terminal": terminal,
        "pins": {item: file_hash(public / item) for item in ("genesis.json", "opening.json", "binding.json", "terminal.json")},
        "prospective_plan_sha256": plan_pin, "setup_wall_ns": setup_ns,
        "seal_bytes": sum(row["seal_bytes"] for row in calls),
        "store_bytes": sum(path.stat().st_size for path in (root / "producer-store").iterdir() if path.is_file()),
        "worker_startup_ns": getattr(supervisor, "preload_ns", None), "workload_resources": spend,
        "latency_ns": {"p50": int(median(samples)), "p95": percentile(samples, 95), "p99": percentile(samples, 99)},
        "calls": calls, "profile": profile.results(),
    }
    wallet.write_json(public / "producer.json", report)
    print(json.dumps({"result": "SIGNED_LOCAL_WORKLOAD_COMPLETE", "arm": args.arm,
                      "wall_ns": spend["elapsed_ns"], "pinned_plan": plan_pin,
                      "pins": report["pins"], "terminal": terminal}, sort_keys=True), flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    for option in ("output", "app", "build", "compiler", "modules"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--worker", choices=("stock", "preloaded", "supervised"), required=True)
    parser.add_argument("--libcrypto", type=Path)
    parser.add_argument("--arm", required=True, choices=("baseline", "accelerated", "confirmation"))
    parser.add_argument("--source", required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
