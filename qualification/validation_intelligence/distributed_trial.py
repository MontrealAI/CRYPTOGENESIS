"""Run the durable queue over pinned TLS with two separately addressed worker processes."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack, closing, contextmanager
from dataclasses import replace
import os
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.peer_tls import certificate_pin

from ..peer_tls_fixture import OBSERVER, UNLISTED, lab_transport
from . import distributed, queue
from .measure import distribution, workload


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _jobs(begin, end):
    for index in range(begin, end):
        mission, evidence = workload(index)
        if mission["claim"]["kind"] != "escrow-reconciliation":
            mission["claim"] = {"kind": "escrow-reconciliation", "funded": "0", "phase": "open"}
        yield mission, evidence


@contextmanager
def _worker(credentials, pin):
    arguments = [sys.executable, "-I", "-m", distributed.__name__, "--ca", str(credentials.ca),
                 "--cert", str(credentials.certificate), "--key", str(credentials.key),
                 "serve", "--port", "0", "--client-pin", pin]
    command = Popen(arguments, stdout=PIPE, stderr=DEVNULL)
    try:
        with DefaultSelector() as selector:
            selector.register(command.stdout, EVENT_READ)
            if not selector.select(timeout=12):
                raise TimeoutError("pinned worker did not start")
            port = loads(command.stdout.readline())["port"]
        yield command, port
    finally:
        command.terminate()
        try:
            command.wait(timeout=5)
        except TimeoutExpired:
            command.kill()
            command.wait(timeout=5)
        command.stdout.close()


def _worker_cpu(processes):
    ticks = 0
    for process in processes:
        status = Path(f"/proc/{process.pid}/stat").read_text(encoding="ascii").rsplit(")", 1)[1].split()
        ticks += int(status[11]) + int(status[12])
    return ticks * 10**9 // os.sysconf("SC_CLK_TCK")


def _measure(database, count, coordinator=None, processes=()):
    totals = Counter()
    batches = Counter()
    delays = []
    before, cpu, workers = perf_counter_ns(), process_time_ns(), _worker_cpu(processes)
    with closing(queue.open_queue(database)) as db:
        for first in range(0, count, queue.MAX_BATCH):
            added = queue.enqueue(db, list(_jobs(first, min(first + queue.MAX_BATCH, count))))
            tick = perf_counter_ns()
            if coordinator is None:
                _check(queue.run_batch(db) == added, "local durable worker dropped a receipt")
            else:
                stats = coordinator.run(db)
                _check(stats["completed"] == added and not any(stats[name] for name in (
                    "unavailable", "disputed", "wire_refused", "unassigned"
                )), "remote queue did not produce a complete independently checked result")
                totals.update({key: stats[key] for key in ("request_json_bytes", "response_json_bytes", "requests")})
                batches.update(stats["batch_sizes"])
            delays.append(perf_counter_ns() - tick)
        _check(queue.run_batch(db) == 0, "finalized missions could be acquired again")
    with closing(queue.open_queue(database)) as db:
        readback = [loads(row[0]) for row in db.execute("SELECT outcome FROM missions ORDER BY sequence")]
    elapsed = perf_counter_ns() - before
    _check(len(readback) == count, "durable queue readback differs from admission")
    return {"campaign_ns": elapsed, "coordinator_cpu_ns": process_time_ns() - cpu,
            "worker_cpu_ns": _worker_cpu(processes) - workers,
            "committed_and_reopened": count, "verdicts": dict(Counter(item["status"] for item in readback)),
            "receipts_sha": digest("validation-queue-readback-v1", [item["receipt"] for item in readback]),
            "database_bytes": database.stat().st_size, "receipts_per_second": count * 10**9 // elapsed,
            "durable_batch_latency": distribution(delays), "transport": dict(totals),
            "request_batch_histogram": {str(size): total for size, total in sorted(batches.items())}}


def _controls(database, transport, coordinator, workers, processes):
    client = coordinator.client
    request = {"schema": distributed.SCHEMA, "jobs": [{"mission": mission, "evidence": evidence}
                                                      for mission, evidence in _jobs(0, 1)]}
    unauth = distributed.WorkerClient(transport.credentials[UNLISTED])
    _check(unauth.post_json(workers[0].endpoint, distributed.ROUTE, request) is None,
           "a same-CA client outside the pin roster was admitted")
    wrong_leaf = replace(workers[0].endpoint, pin="0" * 64)
    _check(client.post_json(wrong_leaf, distributed.ROUTE, request) is None, "coordinator trusted a different leaf")

    class AlteredProposal:
        def post_json(self, endpoint, route, request):
            report = client.post_json(endpoint, route, request)
            report["receipts"][0]["status"] = "PASS" if report["receipts"][0]["status"] != "PASS" else "FAIL"
            return report

    with closing(queue.open_queue(database)) as db:
        queue.enqueue(db, list(_jobs(0, 16)))
        changed = distributed.Coordinator(AlteredProposal(), [workers[0]]).run(db)
        _check(changed["disputed"] > 0 and changed["completed"] + changed["disputed"] == 16,
               "altered proposals did not remain pending")
        _check(queue.result(db, "work-0") is None, "a changed proposal reached durable storage")
        processes[0].terminate()
        processes[0].wait(timeout=5)
        missed = coordinator.run(db)
        _check(missed["unavailable"] > 0 and queue.pending(db, queue.MAX_BATCH), "outage did not retain pending work")
    with closing(queue.open_queue(database)) as db:
        recovered = distributed.Coordinator(client, [workers[1]]).run(db)
        _check(recovered["completed"] > 0 and not queue.pending(db, queue.MAX_BATCH),
               "a separately launched worker could not recover the durable queue")
        _check(queue.run_batch(db) == 0, "recovery produced a duplicate commit")
    return {"unlisted_client_rejected": True, "wrong_worker_pin_rejected": True,
            "altered_proposals_pending": changed["disputed"], "outage_retained": missed["unavailable"],
            "recovered_after_reopen": recovered["completed"], "duplicate_commits": 0}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 10000])
    args = parser.parse_args(argv)
    if args.sizes != sorted(set(args.sizes)) or not 1 <= args.sizes[0] <= args.sizes[-1] <= 10000:
        parser.error("use increasing sizes up to 10,000")
    with TemporaryDirectory(prefix="validation-distributed-") as scratch, ExitStack() as stack:
        root = Path(scratch)
        start = perf_counter_ns()
        transport = lab_transport(root / "tls", {"validation-a": 1, "validation-b": 2})
        credentials = transport.credentials[OBSERVER]
        pin = certificate_pin(credentials.certificate)
        workers, children = [], []
        for name, capacity in (("validation-a", 16), ("validation-b", 32)):
            process, port = stack.enter_context(_worker(transport.credentials[name], pin))
            workers.append(distributed.Worker(replace(transport.endpoints[name], port=port), capacity))
            children.append(process)
        startup = perf_counter_ns() - start
        coordinator = distributed.Coordinator(distributed.WorkerClient(credentials), workers)
        rows = []
        for count in args.sizes:
            local = _measure(root / f"local-{count}.sqlite", count)
            remote = _measure(root / f"distributed-{count}.sqlite", count, coordinator, children)
            _check(local["receipts_sha"] == remote["receipts_sha"], "distributed and local receipts differ")
            rows.append({"missions": count, "local_durable": local, "distributed_checked": remote})
        # Begin the refusal/restart control at the same size-independent scheduling point.
        coordinator = distributed.Coordinator(coordinator.client, workers)
        controls = _controls(root / "recovery.sqlite", transport, coordinator, workers, children)
        report = {"schema": "validation-worker-campaign-v1", "worker_processes": 2, "startup_ns": startup,
                  "scope": "two separately enrolled TLS worker processes on one Linux host",
                  "measurements": rows, "controls": controls}
        print(canonical(report).decode("ascii"))


if __name__ == "__main__":
    main()
