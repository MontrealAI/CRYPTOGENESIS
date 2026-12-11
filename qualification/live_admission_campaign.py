"""Exercise live transfer admission using the existing native valueless round protocol."""

from argparse import ArgumentParser
from contextlib import ExitStack, suppress
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.ledger import LedgerError, block_id
from cryptogenesis.wallet import read_json, write_json

from .distributed_peer import _Handler, _Server, get_peer_value, leader
from .faest_bridge import _open_bridges as open_faest_builds
from .live_admission import LiveNode, submit
from .restored_pq import RestoredCrypto
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_campaign import Campaign, seal_path
from .unified_network import Network, _node_crypto, verify_certified
from .unified_rules import UnifiedLedger


SCHEMA = "cryptogenesis.unified-live-admission.v1"


def run_live_peer(identity, reservation, endpoints, root, genesis, specs, ready, stopped, transport,
                  governed=False, outages=(), peer_type=LiveNode, handler=_Handler):
    """Start a disposable independent operator process with the selected read transport."""
    with _node_crypto(root / identity, specs) as crypto:
        if transport is None:
            server = _Server(reservation.getsockname(), handler, bind_and_activate=False)
            server.socket.close()
            server.socket = reservation
            server.server_activate()

            def fetch(peer, path):
                return get_peer_value(endpoints[peer], path)
        else:
            server = transport.server(reservation, handler)
            client = transport.client()

            def fetch(peer, path):
                return client.fetch(transport.endpoints[peer], path, round_budget=peer_budget)
        server.wire, server.sealed = b"[]", {}
        thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
        thread.start()
        peer = None
        try:
            peer = peer_type(identity, root, genesis, crypto, server, endpoints, fetch=fetch,
                            governed=governed, outages=outages)
            if transport is not None:
                peer.enable_framed(server, client, transport.endpoints)
            peer_budget = peer.ledger.round_envelope_budget
            wait_interval = getattr(peer, "wait_interval", None)
            ready.value = 1
            while not stopped.value:
                peer.poll()
                sleep(0.04 if wait_interval is None else wait_interval())
        finally:
            with suppress(OSError):
                server.shutdown()
                server.server_close()
            if peer is not None:
                peer.close()


class LiveNetwork(Network):
    """Control lifecycle and collect public observations while peers select blocks."""

    peer_type = LiveNode
    handler = _Handler

    def __init__(self, root, ledger, wallets, *, tls=False, governed=False):
        super().__init__(root, ledger, wallets)
        self.governed = governed
        self.outages = ()
        self.transport = None
        self.client = None
        if tls:
            try:
                from .peer_tls_fixture import OBSERVER, lab_transport

                self.transport = lab_transport(root / "transport", self.endpoints)
                self.client = self.transport.client(OBSERVER)
            except BaseException:
                self.__exit__(None, None, None)
                raise

    def fetch(self, identity, path):
        if self.transport is None:
            return get_peer_value(self.endpoints[identity], path)
        return self.client.fetch(self.transport.endpoints[identity], path, round_budget=self.ledger.round_envelope_budget)

    def transport_for(self, identity):
        return self.transport.role(identity) if self.transport else None

    def start(self, identities):
        started = []
        for identity in identities:
            if identity in self.members:
                raise LedgerError("live peer is already running")
            flag = self.context.Value("b", 0, lock=False)
            transport = self.transport_for(identity)
            process = self.context.Process(
                target=run_live_peer, name=identity,
                args=(identity, self.sockets[identity], self.endpoints, self.root, self.genesis,
                      self.specs, flag, self.stopped, transport, self.governed, self.outages, self.peer_type,
                      self.handler),
            )
            process.start()
            self.members[identity] = process
            started.append(flag)
        self._wait(lambda: all(flag.value for flag in started), "independent live peer startup")

    def collect(self, height, expected, *, allow_ahead=False):
        states = {name: self.status(name, height) for name in expected}
        if not any(item["sources"].get(str(height)) == "local-quorum" for item in states.values()):
            raise LedgerError("the live cohort did not assemble an observed local quorum")
        selected = next(iter(states))
        seal = self._wait(lambda: self.fetch(selected, f"/certified/{height}"), "live public round certificate")
        advanced = verify_certified(self.ledger, seal)
        for name, state in states.items():
            if allow_ahead and state["height"] > height:
                peer_seal = self._wait(lambda: self.fetch(name, f"/certified/{height}"), "retained peer certificate")
                tip = block_id(peer_seal["native_block"]["body"])
            else:
                tip = state["tip"] if state["height"] == height else None
            if tip != advanced.tip:
                raise LedgerError("independent live peers did not certify the same tip")
        self.ledger = advanced
        self.seals.append(seal)
        return seal


class LiveCampaign(Campaign):
    def exercise(self, count, *, tls):
        self.genesis_evidence()
        submitted = []
        started = monotonic()
        with TemporaryDirectory(prefix="cryptogenesis-live-intake-") as directory:
            operator_root = Path(directory)
            with LiveNetwork(operator_root, self.genesis, self.validators, tls=tls) as network:
                self.network = network
                ingress = self.initial[-1]
                node = operator_root / ingress
                network.start((ingress,))
                idle = network.fetch(ingress, "/transfer-intake")
                self.check("no_transfer_or_slot_file_is_preloaded",
                           idle == [] and not (operator_root / "plans").exists()
                           and network.status(ingress, 0)["height"] == 0)

                first = self.transfer(11)
                modified = self.transfer(11)
                modified["body"]["payload"]["amount"] = 12
                malformed = dict(first, signatures={})
                self.check("runtime_intake_rejects_missing_and_mismatched_signatures",
                           not submit(node, malformed)["accepted"] and not submit(node, modified)["accepted"])
                self.check("runtime_intake_rejects_owner_signed_overdraft",
                           not submit(node, self.transfer(1001))["accepted"])
                receipt = submit(node, first)
                duplicate = submit(node, first)
                self.check("signed_transfer_admission_is_idempotent",
                           receipt["accepted"] and not receipt["duplicate"] and duplicate["duplicate"]
                           and receipt["id"] == duplicate["id"])
                self.check("conflicting_owner_signed_nonce_is_rejected",
                           not submit(node, self.transfer(13))["accepted"])
                prior = network.stop(ingress)
                network.start((ingress,))
                new = network.status(ingress, 0)
                self.check("queued_intent_survives_an_interrupted_operator_process",
                           new["pid"] != prior and network.fetch(ingress, "/transfer-intake") == [first])
                network.start(self.initial[:-1])
                seal = network.collect(1, self.initial)
                write_json(seal_path(self.output, 1), seal)
                self.check("nonleader_intake_reaches_native_quorum",
                           seal["native_block"]["body"]["transactions"] == [first]
                           and seal["proposal"]["validator"] != ingress)
                self.check("already_finalized_nonce_is_rejected",
                           not submit(node, first)["accepted"])
                submitted.append({"height": 1, "ingress": ingress, "receipt": receipt})

                for height in range(2, count + 1):
                    withholding = leader(self.initial, 0, height) if height == 2 else None
                    available = tuple(name for name in self.initial if name != withholding)
                    if withholding is not None:
                        network.stop(withholding)
                    transfer = self.transfer(6 + height)
                    receipt = submit(node, transfer)
                    self.check(f"runtime_transfer_{height}_admitted", receipt["accepted"])
                    seal = network.collect(height, available)
                    write_json(seal_path(self.output, height), seal)
                    if withholding is not None:
                        self.check("signed_round_progresses_without_the_original_leader",
                                   seal["precommits"]["round"] >= 1
                                   and seal["proposal"]["validator"] != withholding)
                        network.start((withholding,))
                        recovered = network.status(withholding, height)
                        self.check("restarted_validator_recovers_the_certified_history",
                                   recovered["tip"] == network.ledger.tip
                                   and recovered["sources"][str(height)] == "peer-sync")
                    self.check(f"runtime_transfer_{height}_matches_the_certified_body",
                               seal["native_block"]["body"]["transactions"] == [transfer])
                    submitted.append({"height": height, "ingress": ingress, "receipt": receipt})

                self.check("ordinary_admission_never_created_a_coordinator_slot_plan",
                           not (operator_root / "plans").exists())
                ledger = self.ledger
                write_archive(self.output / "ledger.jsonl", self.genesis.genesis,
                              [seal["native_block"] for seal in network.seals],
                              crypto=self.crypto, ledger_type=UnifiedLedger)
        replay = verify_live_history(self.output, self.crypto, ledger.chain_id, ledger.tip)
        report = {
            **replay, "transport": "mutual TLS 1.3" if tls else "loopback HTTP",
            "checks": self.checks, "submissions": submitted,
            "elapsed_milliseconds": int((monotonic() - started) * 1000),
            "scope": "independent disposable processes on one host with operator-local intake",
        }
        write_json(self.output / "report.json", report)
        return report


def verify_live_history(directory, crypto, chain_pin, tip_pin):
    archival = []

    def remember(_, block):
        if block is not None:
            archival.append(block)

    final = verify_archive(directory / "ledger.jsonl", crypto=crypto, ledger_type=UnifiedLedger,
                           expected_chain_id=chain_pin, expected_tip=tip_pin, observe_state=remember)
    ledger = UnifiedLedger(read_json(directory / "genesis.json"), crypto=crypto)
    if ledger.chain_id != chain_pin:
        raise LedgerError("live history genesis does not match the trusted pin")
    ledger.verify_genesis_possession(read_json(directory / "genesis-possession.json"))
    if not archival or len(list(directory.glob("seal-*.json"))) != len(archival):
        raise LedgerError("live evidence must cover all its certified blocks")
    events = []
    for height, native in enumerate(archival, 1):
        seal = read_json(seal_path(directory, height))
        next_ledger = verify_certified(ledger, seal)
        items = native["body"]["transactions"]
        if (seal["native_block"] != native or len(items) != 1 or items[0]["body"]["kind"] != "transfer"
                or seal["candidates"] != [native["body"]] or seal["lock_observations"]):
            raise LedgerError("live seal does not cover exactly one runtime ordinary transfer")
        events.append({"height": height, "tip": block_id(native["body"]), "round": seal["precommits"]["round"],
                       "proposer": seal["proposal"]["validator"], "transaction": items[0]["body"]})
        ledger = next_ledger
    if ledger.state != final.state or ledger.tip != tip_pin:
        raise LedgerError("live native proof history differs from its independently verified archive")
    return {"schema": SCHEMA, "passed": True, "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
            "validators": ledger.validator_count, "quorum": ledger.quorum,
            "balances": {actor: account["balance"] for actor, account in ledger.state["accounts"].items()},
            "events": events}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--faest-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--heights", type=int, choices=range(4, 33), default=8)
    parser.add_argument("--tls", action="store_true")
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    if args.verify and (not args.chain_id or not args.tip):
        parser.error("public live replay needs independently trusted chain and terminal pins")
    try:
        with ExitStack() as stack:
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest_builds(args.faest_archive, ("reference",)))["reference"]
            crypto = RestoredCrypto(sqisign, faest)
            if args.verify:
                result = verify_live_history(args.verify, crypto, args.chain_id, args.tip)
            else:
                args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
                result = LiveCampaign(args.output, crypto, "lattice", "hash-based", args.validators).exercise(
                    args.heights, tls=args.tls)
    except (OSError, ValueError) as error:
        parser.exit(1, f"live qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
