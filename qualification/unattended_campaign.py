"""Run unattended valueless payments, lose the full process cohort and recover finalized history."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
from ipaddress import ip_address
import json
import signal
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis.archive import write_archive
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import certificate_pin, read_topology
from cryptogenesis.wallet import read_json, write_json

from .distributed_peer import leader
from .faest_bridge import open_bridge as open_faest
from .finality_observer import open_journal
from .live_admission import submit
from .live_admission_campaign import LiveNetwork, verify_live_history
from .live_peer import _listener, open_operator
from .peer_tls_fixture import OBSERVER
from .reserve_verifier import _ReplayCrypto, open_verifiers
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_campaign import Campaign, seal_path
from .unified_network import CachedCrypto, _node_crypto
from .unified_rules import UnifiedLedger


def _operator(identity, directory, initial, possession, specs, topology_path, topology_pin, credentials, ready, stop):
    with _node_crypto(directory / identity, specs) as crypto:
        ledger = UnifiedLedger(initial, crypto)
        topology = read_topology(topology_path, topology_pin, ledger.chain_id)
        leaf = topology.credentials_for(identity, credentials.ca, credentials.certificate, credentials.key)
        listener = _listener(ip_address("127.0.0.1"), topology.endpoints[identity].port)
        with open_operator(identity, directory, ledger, possession, crypto, topology, leaf, listener) as peer:
            ready.value = 1
            while not stop.value:
                peer.poll()
                sleep(0.04)


class OperatorNetwork(LiveNetwork):
    """Use each normal operator's own pinned mTLS listener and durable role state."""

    def __init__(self, directory, initial, wallets, output):
        super().__init__(directory, initial, wallets, tls=True)
        self.possession = read_json(output / "genesis-possession.json")
        self.topology_path = output / "topology.json"
        endpoints = {name: {key: getattr(endpoint, key) for key in ("name", "address", "port", "pin")}
                     for name, endpoint in self.transport.endpoints.items()}
        observer = self.transport.credentials[OBSERVER]
        write_json(self.topology_path, {"format": "cryptogenesis.peer-topology.v1", "chain_id": initial.chain_id,
                                       "peers": endpoints, "observer_pins": [certificate_pin(observer.certificate)]})
        self.topology_pin = sha256(self.topology_path.read_bytes()).hexdigest()

    def start(self, identities):
        ready = []
        for name in identities:
            if name in self.members:
                raise LedgerError("duplicate operator process")
            self.sockets[name].close()
            flag = self.context.Value("b", 0, lock=False)
            proc = self.context.Process(target=_operator, name=name, args=(
                name, self.root, self.genesis, self.possession, self.specs, self.topology_path, self.topology_pin,
                self.transport.credentials[name], flag, self.stopped))
            proc.start()
            self.members[name] = proc
            ready.append(flag)
        self._wait(lambda: all(item.value for item in ready), "operator startup and durable history replay")


class ObserverProcess:
    """Exercise the distributed public observer through its unmodified command-line entry point."""

    def __init__(self, root, output, initial, network, inputs):
        self.directory = root / "autonomous-observer"
        self.log = (output / "observer.stdout").open("xb")
        self.errors = (output / "observer.stderr").open("xb")
        self.process = None
        leaf = network.transport.credentials[OBSERVER]
        sqisign, faest, cmake = inputs
        self.command = [sys.executable, "-m", "qualification.finality_observer",
                        "--genesis", output / "genesis.json", "--genesis-possession", output / "genesis-possession.json",
                        "--chain-id", initial.chain_id, "--journal", self.directory,
                        "--sqisign-archive", sqisign, "--faest-archive", faest]
        if cmake:
            self.command.extend(["--cmake-root", cmake])
        self.transport = ["--topology", network.topology_path, "--topology-sha256", network.topology_pin,
                          "--ca", leaf.ca, "--certificate", leaf.certificate, "--tls-key", leaf.key,
                          "--poll-seconds", "1"]

    def start(self, floor):
        self.process = subprocess.Popen([*self.command, "--checkpoint-height", str(floor[0]),
                                         "--checkpoint-tip", floor[1], *self.transport],
                                        stdout=self.log, stderr=self.errors)

    def wait_for(self, height, tip):
        until = monotonic() + 150
        path = self.directory / "certificates.sqlite3"
        while monotonic() < until:
            if self.process.poll() is not None:
                raise LedgerError("observer process exited before its required verified floor")
            if path.is_file():
                try:
                    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
                    try:
                        rows = db.execute("SELECT tip FROM proofs WHERE height=?", (height,)).fetchall()
                    finally:
                        db.close()
                except sqlite3.OperationalError:
                    rows = []
                if rows == [(tip,)]:
                    return
                if rows:
                    raise LedgerError("observer process reported a different or conflicting verified floor")
            sleep(0.1)
        raise LedgerError("observer process did not reach the required certified floor")

    def stop(self, *, crash, check=True):
        if self.process is None:
            return
        if self.process.poll() is None:
            if crash:
                self.process.kill()
            else:
                self.process.terminate()
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)
            raise
        code = self.process.returncode
        self.process = None
        if check and code != (-signal.SIGKILL if crash else 0):
            raise LedgerError(f"observer process ended with unexpected status {code}")

    def export(self, output, floor):
        self.stop(crash=False)
        subprocess.run([*self.command, "--checkpoint-height", str(floor[0]), "--checkpoint-tip", floor[1],
                        "--export", output], stdout=self.log, stderr=self.errors, check=True, timeout=180)
        receipt = read_json(output / "observer-receipt.json")
        if (receipt["height"], receipt["tip"]) != floor or receipt["quarantined"]:
            raise LedgerError("offline public export differs from the required terminal floor")
        return receipt

    def close(self):
        try:
            self.stop(crash=True, check=False)
        finally:
            self.log.close()
            self.errors.close()


class Unattended(Campaign):
    def exercise(self, verifier, count, observer_inputs=None):
        self.genesis_evidence()
        initial = UnifiedLedger(self.genesis.genesis, verifier)
        initial.verify_genesis_possession(read_json(self.output / "genesis-possession.json"))
        floor = (0, initial.tip)
        started = monotonic()
        stages, observations = [], []
        with TemporaryDirectory(prefix="unattended-operators-") as tmp, ExitStack() as stack:
            root = Path(tmp)
            network = stack.enter_context(OperatorNetwork(root / "roles", self.genesis, self.validators, self.output))
            self.network = network
            seats = self.initial
            network.start(seats)
            external = None
            if observer_inputs:
                external = ObserverProcess(root, self.output, initial, network, observer_inputs)
                stack.callback(external.close)
                external.start(floor)
            observer_path = root / "observer"
            observer_resources = stack.enter_context(ExitStack())
            observer = observer_resources.enter_context(open_journal(observer_path, initial, *floor))
            pool = stack.enter_context(ThreadPoolExecutor(max_workers=len(seats)))
            last, gap = monotonic(), count // 2
            for height in range(1, count + 1):
                withheld = leader(seats, 0, height) if height == count // 4 else None
                active = tuple(name for name in seats if name != withheld)
                if withheld:
                    network.stop(withheld)
                ingress = active[(height - 1) % len(active)]
                cold = height == gap
                if cold:
                    if external:
                        external.wait_for(*floor)
                        external.stop(crash=True)
                    for name in seats:
                        if name != ingress:
                            network.stop(name)
                    observer_resources.close()
                intent = self.transfer(1)
                receipt = submit(network.root / ingress, intent)
                if not receipt["accepted"] or receipt["duplicate"]:
                    raise LedgerError("signed workload was not freshly admitted")
                if cold:
                    network.stop(ingress)
                    if network.members:
                        raise LedgerError("complete cohort stop was not reached")
                    network.start(seats)
                    if external:
                        external.start(floor)
                    observer = observer_resources.enter_context(open_journal(observer_path, initial, *floor))
                    if observer.ledger.height != height - 1:
                        raise LedgerError("restarted observer lost an accepted certificate")
                seal = network.collect(height, active)
                if seal["native_block"]["body"]["transactions"] != [intent]:
                    raise LedgerError("certified transaction differs from the submitted owner intent")
                write_json(seal_path(self.output, height), seal)
                event = observer.poll(seats, network.fetch, pool)
                if event["quarantined"] or event["verified_tip"] != network.ledger.tip:
                    raise LedgerError("verify-only observer differs from the validator head")
                floor = (height, event["verified_tip"])
                if withheld:
                    if seal["precommits"]["round"] < 1 or withheld in seal["precommits"]["signatures"]:
                        raise LedgerError("the unavailable leader participated in finality")
                    network.start((withheld,))
                    restored = network.status(withheld, height)
                    if restored["tip"] != network.ledger.tip or restored["sources"][str(height)] != "peer-sync":
                        raise LedgerError("restarted proposer did not synchronize from peers")
                now = monotonic()
                stages.append({"height": height, "receipt": receipt["id"], "ingress": ingress,
                               "inter_certificate_ms": int((now - last) * 1000),
                               "cold_restart_after_receipt": cold, "missing_proposer": withheld})
                observations.append(event)
                last = now
            if (root / "roles" / "plans").exists() or any(
                    network.status(name, count)["tip"] != floor[1] for name in seats):
                raise LedgerError("terminal peer agreement or runtime-only admission failed")
            observer_resources.close()
            with open_journal(observer_path, initial, *floor) as recovered:
                if recovered.ledger.tip != network.ledger.tip:
                    raise LedgerError("terminal observer replay disagrees with the live chain")
            service_receipt = None
            if external:
                external.wait_for(*floor)
                service_receipt = external.export(self.output / "observer-export", floor)
            elapsed = int((monotonic() - started) * 1000)
            write_archive(self.output / "ledger.jsonl", self.genesis.genesis,
                          [seal["native_block"] for seal in network.seals], crypto=verifier, ledger_type=UnifiedLedger)
        replay = verify_live_history(self.output, verifier, initial.chain_id, floor[1])
        if replay["height"] != count or replay["balances"] != {"alice": 1000 - count, "bob": count}:
            raise LedgerError("independent archive differs from the deterministic payment schedule")
        result = {"format": "cryptogenesis.unattended-operator-trial.v1", "chain_id": initial.chain_id,
                  "tip": floor[1], "height": count, "validators": len(seats), "balances": replay["balances"],
                  "elapsed_milliseconds": elapsed, "workload": stages, "observations": observations,
                  "separate_observer_export": service_receipt,
                  "scope": "single-host Linux processes, mTLS, disposable valueless ownership"}
        write_json(self.output / "report.json", result)
        return result


def verify_unattended(directory, verifier, chain_pin, tip_pin, *, count=None, validators=None):
    """Check the signed workload and proposer failover without consulting the controller report."""
    result = verify_live_history(directory, verifier, chain_pin, tip_pin)
    height, size = result["height"], result["validators"]
    if not 8 <= height <= 256 or size not in (4, 7) or (count is not None and count != height):
        raise LedgerError("history differs from the required unattended workload")
    if validators is not None and validators != size:
        raise LedgerError("history differs from the required validator count")
    if result["balances"] != {"alice": 1000 - height, "bob": height}:
        raise LedgerError("terminal ownership differs from the unattended workload")
    for event in result["events"]:
        transaction = event["transaction"]
        if (transaction["actor"] != "alice" or transaction["nonce"] != event["height"] - 1 or
                transaction["payload"] != {"to": "bob", "amount": 1}):
            raise LedgerError("certified owner, nonce or payment differs from the workload")
    outage = height // 4
    initial = read_json(directory / "genesis.json")
    withheld = leader(tuple(sorted(initial["validators"])), 0, outage)
    seal = read_json(seal_path(directory, outage))
    if seal["precommits"]["round"] < 1 or withheld in seal["precommits"]["signatures"]:
        raise LedgerError("expected later-round quorum without the original proposer")
    return result


def main():
    p = ArgumentParser(description=__doc__)
    for name in ("sqisign-archive", "faest-archive", "cmake-root"):
        p.add_argument(f"--{name}", type=Path, required=name != "cmake-root")
    p.add_argument("--validators", type=int, choices=(4, 7))
    p.add_argument("--heights", type=int, choices=range(8, 257), metavar="8..256")
    p.add_argument("--external-observer", action="store_true",
                   help="also run, interrupt, restart and export the independent observer service CLI")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    p.add_argument("--chain-id")
    p.add_argument("--tip")
    args = p.parse_args()
    if args.verify and (not args.chain_id or not args.tip):
        p.error("supply independent genesis and terminal commitments")
    with ExitStack() as stack:
        inputs = (args.sqisign_archive, args.faest_archive)
        backends = stack.enter_context(open_verifiers(*inputs, cmake_root=args.cmake_root))
        verifier = _ReplayCrypto(*backends)
        if args.verify:
            result = verify_unattended(args.verify, verifier, args.chain_id, args.tip,
                                       count=args.heights, validators=args.validators)
        else:
            args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
            signer = CachedCrypto(stack.enter_context(open_sqisign(inputs[0], cmake_root=args.cmake_root)),
                                  stack.enter_context(open_faest(inputs[1])))
            result = Unattended(args.output, signer, "lattice", "hash-based", args.validators or 4).exercise(
                verifier, args.heights or 32, (*inputs, args.cmake_root) if args.external_observer else None)
        print(json.dumps({key: result[key] for key in ("chain_id", "height", "tip", "balances")}, sort_keys=True))


if __name__ == "__main__":
    main()
