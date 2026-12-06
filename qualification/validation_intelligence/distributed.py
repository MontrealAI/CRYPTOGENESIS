"""Dispatch bounded escrow checks to pinned workers and verify before durable commit."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPException, HTTPResponse
from http.server import BaseHTTPRequestHandler
from ipaddress import ip_address
from pathlib import Path
from socket import AF_INET, AF_INET6, SOCK_STREAM, socket
import sqlite3
from time import perf_counter_ns

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.peer_tls import Credentials, Endpoint, PeerClient, PeerTLSServer, _Connection

from . import engine, queue


SCHEMA = "validation-escrow-worker-v1"
ROUTE = "/validation/escrow"
MAX_WORKERS = 8
MAX_ITEMS = 32
MAX_REQUEST = 256 * 1024


class WorkerClient(PeerClient):
    """Submit only the validation request on the existing pinned TLS transport."""

    def post_json(self, endpoint, path, value):
        if path != ROUTE:
            raise engine.ContractError("invalid validation worker route")
        raw = canonical(value)
        if len(raw) > MAX_REQUEST:
            raise engine.ContractError("worker request exceeds its wire budget")
        connection = _Connection(endpoint, self.context)
        try:
            connection.request("POST", ROUTE, raw, headers={"Content-Type": "application/json"})
            with HTTPResponse(connection.sock, method="POST") as response:
                response.begin()
                lengths = response.headers.get_all("Content-Length", failobj=[])
                if (response.status != 200 or response.chunked or response.getheader("Content-Type") != "application/json"
                        or len(lengths) != 1 or not 1 <= len(lengths[0]) <= 7
                        or not lengths[0].isascii() or not lengths[0].isdecimal()):
                    return None
                size = int(lengths[0])
                if not 1 <= size <= MAX_BYTES:
                    return None
                received = response.read(size)
                return loads(received) if len(received) == size else None
        except (OSError, HTTPException, ValueError):
            return None
        finally:
            connection.finish()


def reference(mission, evidence):
    """Check escrow receipts with independent first-occurrence accounting."""
    identity = engine.mission_id(mission)
    claim = mission["claim"]
    if claim["kind"] != "escrow-reconciliation":
        raise engine.ContractError("workers accept self-contained escrow checks")
    if evidence is None:
        return engine.receipt(identity, "unavailable", "ABSTAIN", "MISSING_EVIDENCE", None, None)
    method = "exact-escrow-v1"
    try:
        engine.fields(claim, {"kind", "funded", "phase"})
        expected = engine.amount(claim["funded"])
        if expected == 0 or claim["phase"] not in ("open", "closed"):
            raise engine.ContractError("invalid funded escrow requirement")
    except engine.ContractError:
        return engine.receipt(identity, method, "ABSTAIN", "INVALID_CONTRACT", None, None)
    try:
        engine.fields(evidence, {"effects", "outstanding"})
        outstanding = engine.amount(evidence["outstanding"])
        effects = evidence["effects"]
        if type(effects) is not list or len(effects) > engine.MAX_ENTRIES:
            raise engine.ContractError("invalid effect count")
        first = {}
        duplicate = None
        for row in effects:
            engine.fields(row, {"id", "kind", "amount"})
            key, kind, amount = engine.identifier(row["id"]), row["kind"], engine.amount(row["amount"])
            if kind not in ("payment", "refund") or amount == 0:
                raise engine.ContractError("invalid payment or refund")
            if key in first:
                duplicate = key
            else:
                first[key] = kind, amount
    except engine.ContractError:
        return engine.receipt(identity, method, "FAIL", "MALFORMED_EVIDENCE", None, evidence)
    paid = sum(amount for kind, amount in first.values() if kind == "payment")
    returned = sum(amount for kind, amount in first.values() if kind == "refund")
    accounted = paid + returned + outstanding
    observed = {"payment": str(paid), "refund": str(returned), "outstanding": str(outstanding),
                "accounted": str(accounted), "distinct_effects": len(first), "duplicate": duplicate}
    if duplicate is not None:
        reason = "DUPLICATE_EFFECT"
    elif accounted != expected:
        reason = "ESCROW_MISMATCH"
    elif (outstanding == 0) != (claim["phase"] == "closed"):
        reason = "PHASE_MISMATCH"
    else:
        return engine.receipt(identity, method, "PASS", "ESCROW_RECONCILED", observed, evidence)
    return engine.receipt(identity, method, "FAIL", reason, observed, evidence)


def compute(request):
    engine.fields(request, {"schema", "jobs"})
    jobs = request["jobs"]
    if request["schema"] != SCHEMA or type(jobs) is not list or not 1 <= len(jobs) <= MAX_ITEMS:
        raise engine.ContractError("worker input exceeds the admitted batch")
    outcomes = []
    for item in jobs:
        engine.fields(item, {"mission", "evidence"})
        mission, evidence = item["mission"], item["evidence"]
        engine.mission_id(mission)
        if mission["claim"]["kind"] != "escrow-reconciliation":
            raise engine.ContractError("worker accepts only its admitted validation method")
        outcomes.append(queue.check(mission, evidence))
    return {"schema": SCHEMA, "receipts": outcomes}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != ROUTE:
            self.send_error(404)
            return
        length = self.headers.get_all("Content-Length", failobj=[])
        if (self.headers.get_all("Transfer-Encoding") or self.headers.get("Content-Type") != "application/json"
                or len(length) != 1 or not 1 <= len(length[0]) <= 6 or not length[0].isascii()
                or not length[0].isdecimal() or not 1 <= int(length[0]) <= MAX_REQUEST):
            self.send_error(400)
            return
        try:
            raw = self.rfile.read(int(length[0]))
            if len(raw) != int(length[0]):
                raise ValueError("incomplete worker request")
            response = canonical(compute(loads(raw)))
        except ValueError:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, *_):
        return


def server(address, port, credentials, allowed_clients):
    """Start an application worker using the existing TLS trust and deadlines."""
    parsed = ip_address(address)
    reservation = socket(AF_INET6 if parsed.version == 6 else AF_INET, SOCK_STREAM)
    try:
        reservation.bind((address, port))
        return PeerTLSServer(reservation, Handler, credentials, allowed_clients)
    except BaseException:
        reservation.close()
        raise


@dataclass(frozen=True)
class Worker:
    endpoint: Endpoint
    capacity: int

    def __post_init__(self):
        if type(self.capacity) is not int or not 1 <= self.capacity <= MAX_ITEMS:
            raise engine.ContractError("worker capacity must be between 1 and 32")


class Coordinator:
    def __init__(self, client, workers):
        self.client = client
        self.workers = tuple(workers)
        if (not 1 <= len(self.workers) <= MAX_WORKERS
                or len({worker.endpoint.pin for worker in self.workers}) != len(self.workers)
                or len({(worker.endpoint.address, worker.endpoint.port) for worker in self.workers}) != len(self.workers)):
            raise engine.ContractError("configure one to eight workers with distinct endpoints and identities")
        self.batch_sizes = {worker: min(4, worker.capacity) for worker in self.workers}

    def _batch(self, worker, candidates):
        count = min(len(candidates), self.batch_sizes[worker])
        while count:
            rows = candidates[:count]
            request = {"schema": SCHEMA, "jobs": [{"mission": mission, "evidence": evidence}
                                                  for _, mission, evidence in rows]}
            try:
                size = len(canonical(request))
            except ValueError:
                size = MAX_REQUEST + 1
            if size <= MAX_REQUEST:
                return rows, request, size
            count //= 2
        return [], None, 0

    def _submit(self, worker, request, request_bytes, expected_count):
        started = perf_counter_ns()
        proposal = self.client.post_json(worker.endpoint, ROUTE, request)
        elapsed = perf_counter_ns() - started
        if proposal is None:
            return None, elapsed, request_bytes, 0
        size = len(canonical(proposal))
        try:
            engine.fields(proposal, {"schema", "receipts"})
            result = proposal["receipts"]
            if proposal["schema"] != SCHEMA or type(result) is not list or len(result) != expected_count:
                raise engine.ContractError("worker did not supply the complete receipt batch")
        except ValueError:
            return None, elapsed, request_bytes, size
        return result, elapsed, request_bytes, size

    def run(self, database, limit=queue.MAX_BATCH):
        work = queue.pending(database, limit)
        stats = {"selected": len(work), "completed": 0, "unavailable": 0, "disputed": 0, "wire_refused": 0,
                 "request_json_bytes": 0, "response_json_bytes": 0, "requests": 0, "batch_sizes": []}
        remaining, available = list(work), list(self.workers)
        with ThreadPoolExecutor(max_workers=len(self.workers)) as pool:
            while remaining and available:
                wave = {}
                for worker in available:
                    if not remaining:
                        break
                    rows, request, size = self._batch(worker, remaining)
                    if not rows:
                        del remaining[:1]
                        stats["wire_refused"] += 1
                        continue
                    del remaining[:len(rows)]
                    wave[worker] = rows, pool.submit(self._submit, worker, request, size, len(rows))
                for worker, (rows, future) in wave.items():
                    try:
                        proposed, elapsed, sent, received = future.result()
                    except ValueError:
                        stats["wire_refused"] += len(rows)
                        self.batch_sizes[worker] = max(1, self.batch_sizes[worker] // 2)
                        continue
                    stats["request_json_bytes"] += sent
                    stats["response_json_bytes"] += received
                    stats["requests"] += 1
                    stats["batch_sizes"].append(len(rows))
                    if proposed is None:
                        stats["unavailable"] += len(rows)
                        available.remove(worker)
                        self.batch_sizes[worker] = max(1, self.batch_sizes[worker] // 2)
                        continue
                    if elapsed > 40_000_000:
                        self.batch_sizes[worker] = max(1, self.batch_sizes[worker] // 2)
                    else:
                        self.batch_sizes[worker] = min(worker.capacity, self.batch_sizes[worker] * 2)
                    accepted = []
                    for (sequence, mission, evidence), outcome in zip(rows, proposed, strict=True):
                        checked = reference(mission, evidence)
                        raw = canonical(checked)
                        if raw == canonical(outcome):
                            accepted.append((raw, sequence))
                        else:
                            stats["disputed"] += 1
                    stats["completed"] += queue.complete(database, accepted)
        stats["unassigned"] = len(remaining)
        return stats


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--ca", required=True, type=Path)
    parser.add_argument("--cert", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    listen = commands.add_parser("serve")
    listen.add_argument("--address", default="127.0.0.1")
    listen.add_argument("--port", required=True, type=int)
    listen.add_argument("--client-pin", action="append", required=True)
    drain = commands.add_parser("drain")
    drain.add_argument("queue", type=Path)
    drain.add_argument("workers", type=Path)
    drain.add_argument("--limit", type=int, default=queue.MAX_BATCH)
    args = parser.parse_args(argv)
    credentials = Credentials(args.ca, args.cert, args.key)
    try:
        if args.command == "serve":
            with server(args.address, args.port, credentials, args.client_pin) as service:
                print(engine.render({"address": service.server_address[0], "port": service.server_address[1]}),
                      flush=True)
                service.serve_forever()
        else:
            routes = engine.read_document(args.workers)
            if type(routes) is not list or not 1 <= len(routes) <= MAX_WORKERS:
                raise engine.ContractError("provide a bounded array of enrolled workers")
            workers = []
            for route in routes:
                engine.fields(route, {"address", "port", "name", "pin", "capacity"})
                workers.append(Worker(Endpoint(route["address"], route["port"], route["name"], route["pin"]),
                                      route["capacity"]))
            with closing(queue.open_queue(args.queue)) as database:
                report = Coordinator(WorkerClient(credentials), workers).run(database, args.limit)
            print(engine.render(report))
            if any(report[name] for name in ("disputed", "unavailable", "wire_refused", "unassigned")):
                return 3
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
