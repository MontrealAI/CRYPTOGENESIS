"""Exercise exact active-roster restart against real native votes and mTLS leaves."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing, contextmanager, nullcontext
from dataclasses import asdict, replace
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.ledger import LedgerError, make_policy
from cryptogenesis.peer_tls import PeerClient, certificate_pin, read_topology
from cryptogenesis.research_storage import sha256
from cryptogenesis.wallet import new_keys, read_json, write_json

from .faest_bridge import open_bridge as open_faest
from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .live_peer import open_operator
from .peer_tls_fixture import OBSERVER
from .prepared_pq import SUITES
from .roster_restart import FORMAT, read_restart
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_campaign import ENTRANT, Campaign, balances, seal_path
from .unified_network import CachedCrypto, _node_crypto, verify_certified
from .unified_rules import UnifiedLedger


SCHEMA = "cryptogenesis.native-roster-restart-qualification.v1"


def _pin(path):
    return sha256(path.read_bytes())


def _rejects(operation, reason):
    try:
        operation()
    except ValueError as error:
        if reason in str(error):
            return True
        raise
    return False


def _run_restarted(identity, reservation, root, genesis, possession, specs, ready, stopped, leaf, output, manifest_pin):
    with _node_crypto(root / identity, specs) as crypto:
        initial = UnifiedLedger(genesis, crypto)
        topology_path = output / "active-topology.json"
        topology_pin = _pin(topology_path)
        topology = read_topology(topology_path, topology_pin, initial.chain_id)
        restart = read_restart(root / identity, output / "restart.json", manifest_pin,
                               output / "predecessor-topology.json", chain_id=initial.chain_id,
                               topology_pin=topology_pin, ca=leaf.ca, topology=topology)
        credentials = topology.credentials_for(identity, leaf.ca, leaf.certificate, leaf.key, ca_pem=restart.ca_pem)
        with open_operator(identity, root, initial, possession, crypto, topology, credentials,
                           nullcontext(reservation), restart=restart, governed=True) as peer:
            ready.value = 1
            while not stopped.value:
                peer.poll()
                sleep(0.04)


class RestartNetwork(LiveNetwork):
    def __init__(self, root, ledger, wallets, output):
        super().__init__(root, ledger, wallets, tls=True, governed=True)
        self.output = output
        self.manifest_pin = None
        self.topology_path = output / "active-topology.json"
        self.prior_path = output / "predecessor-topology.json"
        self.manifest_path = output / "restart.json"
        self.ca = output / "transport-ca.pem"
        shutil.copyfile(self.transport.credentials[OBSERVER].ca, self.ca)

    def start(self, identities):
        if self.manifest_pin is None:
            return super().start(identities)
        flags = []
        possession = read_json(self.output / "genesis-possession.json")
        for identity in identities:
            flag = self.context.Value("b", 0, lock=False)
            process = self.context.Process(
                target=_run_restarted, name=identity,
                args=(identity, self.sockets[identity], self.root, self.genesis, possession, self.specs, flag,
                      self.stopped, self.transport.credentials[identity], self.output, self.manifest_pin),
            )
            process.start()
            self.members[identity] = process
            flags.append(flag)
        self._wait(lambda: all(flag.value for flag in flags), "active-only operator restart")

    def prepare(self, active, retired):
        assert self.transport is not None
        peers = {name: {field: value for field, value in asdict(endpoint).items() if field != "alternate_pins"}
                 for name, endpoint in self.transport.endpoints.items()}
        original = {"format": "cryptogenesis.peer-topology.v1", "chain_id": self.ledger.chain_id, "peers": peers,
                    "observer_pins": [certificate_pin(self.transport.credentials[OBSERVER].certificate)]}
        write_json(self.prior_path, original)
        write_json(self.topology_path, {**original, "peers": {name: peers[name] for name in active}})
        write_json(self.manifest_path, {
            "format": FORMAT,
            "chain_id": self.ledger.chain_id,
            "checkpoint": {"height": self.ledger.height, "block_id": self.ledger.tip},
            "topology_sha256": _pin(self.topology_path),
            "previous_topology_sha256": _pin(self.prior_path),
            "ca_sha256": _pin(self.ca),
            "retired_leaves": {retired: [peers[retired]["pin"]]},
        })
        self.manifest_pin = _pin(self.manifest_path)
        shutil.copyfile(self.transport.credentials[retired].certificate, self.output / "retired-leaf.pem")

    def restore(self, identity, *, root=None, manifest=None, topology=None, pin=None):
        root = self.root if root is None else root
        manifest = self.manifest_path if manifest is None else manifest
        topology_path = self.topology_path if topology is None else topology
        topology_pin = _pin(topology_path)
        topology = read_topology(topology_path, topology_pin, self.ledger.chain_id)
        guard = read_restart(root / identity, manifest, pin or _pin(manifest), self.prior_path,
                             chain_id=self.ledger.chain_id, topology_pin=topology_pin, ca=self.ca, topology=topology)
        return topology, guard


@contextmanager
def _unexpected_listener():
    raise AssertionError("invalid restart reached the native TLS listener")
    yield


def _snapshot_native(role, target):
    """Take an exact private native backup before replacing the seat."""
    target.mkdir(mode=0o700)
    (target / "native").mkdir(mode=0o700)
    source, backup = role / "native" / "ledger.sqlite3", target / "native" / "ledger.sqlite3"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(backup)) as copy:
            original.backup(copy)
    backup.chmod(0o600)
    shutil.copytree(role / "seals", target / "seals")


class RestartCampaign(Campaign):
    def certify_live(self, envelope, roles, *, ingress=None):
        if ingress is None:
            ingress = roles[0]
        receipt = submit(self.network.root / ingress, envelope, governed=True)
        if not receipt["accepted"] or receipt["duplicate"]:
            raise LedgerError("the live role did not admit the authorized fresh intent")
        height = self.ledger.height + 1
        seal = self.network.collect(height, roles)
        if seal["native_block"]["body"]["transactions"] != [envelope]:
            raise LedgerError("the certificate does not match the submitted live intent")
        write_json(seal_path(self.output, height), seal)
        return seal

    def exercise(self):
        started = monotonic()
        self.genesis_evidence()
        possession = read_json(self.output / "genesis-possession.json")
        replacement_keys = new_keys(self.crypto, SUITES)
        with TemporaryDirectory(prefix="cryptogenesis-roster-restart-") as temporary:
            root = Path(temporary)
            wallets = {**self.validators, ENTRANT: replacement_keys}
            with RestartNetwork(root / "roles", self.genesis, wallets, self.output) as network:
                self.network = network
                self.network.start(self.initial)
                original = self.active[-1]
                survivor = self.active[0]
                self.certify_live(self.transfer(5), self.active)
                earlier = self.ledger.tip
                stale_root = root / "restored"
                stale_root.mkdir(mode=0o700)
                stale_role = stale_root / survivor
                _snapshot_native(network.root / survivor, stale_role)

                replacement = self.ledger.transaction("replace_validator", "governance", {
                    "incoming": ENTRANT, "outgoing": original, "policy": make_policy(replacement_keys.values()),
                })
                self.certify_live(self.governance(replacement, possession=replacement_keys), self.active)
                self.network.start((ENTRANT,))
                self.check("fresh_seat_installed_both_certified_prefix_layers_under_the_predecessor_topology",
                           self.network.status(ENTRANT, 2)["sources"] == {"1": "peer-sync", "2": "peer-sync"})
                for name in list(network.members):
                    network.stop(name)
                active = self.active
                network.prepare(active, original)
                root_anchor = self.ledger.tip
                proof = network.root / survivor / "seals" / "00000002.json"
                shutil.copyfile(proof, stale_role / "seals" / proof.name)
                (stale_role / "seals" / proof.name).chmod(0o600)

                def attempt(state, topology, guard, genesis_possession=possession):
                    leaf = network.transport.credentials[survivor]
                    credentials = topology.credentials_for(survivor, leaf.ca, leaf.certificate, leaf.key,
                                                           ca_pem=guard.ca_pem if guard else None)
                    with open_operator(survivor, state, self.genesis, genesis_possession, self.crypto, topology,
                                       credentials, _unexpected_listener(), restart=guard):
                        raise AssertionError("invalid restart unexpectedly entered peer operation")

                topology, guard = network.restore(survivor)
                self.check("active_topology_requires_the_explicit_independent_restart_mode", _rejects(
                    lambda: attempt(network.root, topology, None), "genesis peers differ"))
                self.check("genesis_possession_remains_a_separate_prerequisite", _rejects(
                    lambda: attempt(network.root, topology, guard, {**possession, "validators": {}}),
                    "must cover every enrolled identity"))
                _, stale_guard = network.restore(survivor, root=stale_root)
                self.check("valid_round_seals_cannot_repair_below_the_trusted_native_floor", _rejects(
                    lambda: attempt(stale_root, topology, stale_guard), "does not reach the exact trusted roster checkpoint"))
                manifest = read_json(network.manifest_path)
                bad = root / "changed.json"
                write_json(bad, {**manifest, "checkpoint": {"height": 2, "block_id": earlier}})
                self.check("untrusted_manifest_bytes_cannot_replace_the_independent_pin", _rejects(
                    lambda: network.restore(survivor, manifest=bad, pin=network.manifest_pin), "independent SHA-256 pin"))
                _, wrong = network.restore(survivor, manifest=bad)
                self.check("wrong_block_at_the_trusted_height_refuses_before_listening", _rejects(
                    lambda: attempt(network.root, topology, wrong), "does not reach the exact trusted roster checkpoint"))
                write_json(bad, {**manifest, "checkpoint": {"height": 1, "block_id": earlier}}, replace=True)
                _, pre_replacement = network.restore(survivor, manifest=bad)
                self.check("a_valid_pre_replacement_height_does_not_activate_the_future_roster", _rejects(
                    lambda: attempt(network.root, topology, pre_replacement), "must equal the certified validator roster"))

                retired_leaf = network.transport.credentials[original]
                retired_pin = certificate_pin(retired_leaf.certificate)
                redirected = replace(topology, observer_pins=(*topology.observer_pins, retired_pin))
                self.check("retired_leaf_cannot_reenter_as_an_observer", _rejects(
                    lambda: guard.check_topology(redirected), "reintroduces a retired role or leaf"))
                overlap = dict(topology.endpoints)
                overlap[survivor] = replace(overlap[survivor], alternate_pins=(retired_pin,))
                self.check("retired_leaf_cannot_reenter_through_transport_overlap", _rejects(
                    lambda: guard.check_topology(replace(topology, endpoints=overlap)), "reintroduces a retired role or leaf"))
                self.check("retired_leaf_cannot_start_under_a_surviving_role", _rejects(
                    lambda: topology.credentials_for(survivor, retired_leaf.ca, retired_leaf.certificate,
                                                     retired_leaf.key), "pinned peer identity"))

                network.start(active)
                self.check("every_current_validator_reopened_its_exact_durable_checkpoint",
                           all(network.status(name, 2)["initial_height"] == 2
                               and network.status(name, 2)["tip"] == root_anchor for name in active))
                self.check("the_retired_same_ca_leaf_is_rejected_by_every_running_current_validator",
                           all(PeerClient(retired_leaf).fetch(endpoint, "/messages") is None
                               for endpoint in topology.endpoints.values())
                           and all(type(network.fetch(name, "/messages")) is list for name in active))
                self.check("dropping_restart_flags_cannot_reopen_the_predecessor_topology", _rejects(
                    lambda: read_restart(network.root / survivor, None, None, None,
                                         chain_id=self.ledger.chain_id, topology_pin=_pin(network.prior_path),
                                         ca=network.ca, topology=topology), "must supply its independent active roster"))
                self.check("retained_restart_refuses_a_new_pin_for_a_lower_floor", _rejects(
                    lambda: network.restore(survivor, manifest=bad), "cannot roll back its checkpoint"))

                quorum = tuple(active[:self.ledger.quorum])
                sleeping = tuple(name for name in active if name not in quorum)
                for name in sleeping:
                    network.stop(name)
                resumed = self.certify_live(self.transfer(7), quorum, ingress=ENTRANT)
                self.check("resumed_finality_required_the_new_seat", ENTRANT in resumed["precommits"]["signatures"]
                           and set(resumed["precommits"]["signatures"]) == set(quorum))
                network.start(sleeping)
                self.check("reopened_validators_sync_new_history_from_the_active_only_peers",
                           all(network.status(name, 3)["sources"]["3"] == "peer-sync" for name in sleeping))
                network.stop(survivor)
                network.start((survivor,))
                self.check("restart_floor_remains_valid_as_an_ancestor_after_progress",
                           network.status(survivor, 3)["initial_height"] == 3)
                self.certify_live(self.transfer(11), active)
                self.check("final_balances_and_current_roster_match_at_every_live_peer",
                           all(network.status(name, 4)["balances"] == {"alice": 977, "bob": 23}
                               and network.status(name, 4)["active"] for name in active))
                write_archive(self.output / "ledger.jsonl", self.genesis.genesis,
                              [seal["native_block"] for seal in network.seals], crypto=self.crypto,
                              ledger_type=UnifiedLedger)
                chain, tip, pin = self.ledger.chain_id, self.ledger.tip, network.manifest_pin
        result = verify(self.output, self.crypto, chain, tip, pin)
        result.update(checks=self.checks, elapsed_milliseconds=round(1000 * (monotonic() - started)),
                      scope="real two-family native signatures and mutual TLS 1.3 on loopback, disposable assets")
        write_json(self.output / "report.json", result)
        return result


def verify(output, crypto, chain, tip, manifest_pin):
    """Replay both certificate layers, the roster boundary, and final ownership."""
    seals = []

    def retain(_, block):
        if block is not None:
            seals.append(block)

    final = verify_archive(output / "ledger.jsonl", crypto=crypto, ledger_type=UnifiedLedger,
                           expected_chain_id=chain, expected_tip=tip, observe_state=retain)
    ledger = UnifiedLedger(read_json(output / "genesis.json"), crypto)
    ledger.verify_genesis_possession(read_json(output / "genesis-possession.json"))
    if ledger.chain_id != chain or len(seals) != 4:
        raise LedgerError("the roster rehearsal needs its pinned genesis and all four certificates")
    topology_path = output / "active-topology.json"
    topology_pin = _pin(topology_path)
    topology = read_topology(topology_path, topology_pin, chain)
    with TemporaryDirectory() as check:
        manifest = read_restart(Path(check), output / "restart.json", manifest_pin, output / "predecessor-topology.json",
                                chain_id=chain, topology_pin=topology_pin, ca=output / "transport-ca.pem", topology=topology)
    events = []
    for height, (expected, native) in enumerate(zip(("transfer", "replace_validator", "transfer", "transfer"), seals,
                                                    strict=True), 1):
        seal = read_json(seal_path(output, height))
        ledger = verify_certified(ledger, seal)
        txs = native["body"]["transactions"]
        if seal["native_block"] != native or len(txs) != 1 or txs[0]["body"]["kind"] != expected:
            raise LedgerError("archived native and round certificates do not agree with the restart sequence")
        if height == 2:
            manifest.check_roster(ledger, topology.endpoints)
            if manifest.floors != ((height, ledger.tip),):
                raise LedgerError("replayed replacement does not match the independent restart pin")
        if height == 3 and ENTRANT not in seal["precommits"]["signatures"]:
            raise LedgerError("resumed finality did not use the new validator")
        events.append({"height": height, "tip": ledger.tip, "kind": expected, "round": seal["precommits"]["round"],
                       "signers": sorted(seal["precommits"]["signatures"])})
    manifest.check_roster(ledger, topology.endpoints)
    if ledger.state != final.state or ledger.tip != tip or balances(ledger) != {"alice": 977, "bob": 23}:
        raise LedgerError("proofs do not establish the same terminal ownership state")
    retired = ledger.state["retired_validators"]
    if certificate_pin(output / "retired-leaf.pem") not in manifest.document["retired_leaves"][retired[0]]:
        raise LedgerError("retired public leaf differs from the authenticated manifest")
    return {"schema": SCHEMA, "passed": True, "chain_id": chain, "tip": tip, "restart_sha256": manifest_pin,
            "topology_sha256": topology_pin, "height": ledger.height, "validators": sorted(topology.endpoints),
            "retired_validators": retired, "balances": balances(ledger), "events": events,
            "quorum": ledger.quorum, "replayed_round_and_archive_certificates": len(events)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--faest-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    parser.add_argument("--restart-sha256")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    if args.verify and not all((args.chain_id, args.tip, args.restart_sha256)):
        parser.error("verification requires independent genesis, terminal and restart manifest pins")
    try:
        with ExitStack() as stack:
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest(args.faest_archive))
            crypto = CachedCrypto(sqisign, faest)
            if args.verify:
                result = verify(args.verify, crypto, args.chain_id, args.tip, args.restart_sha256)
            else:
                args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
                result = RestartCampaign(args.output, crypto, "lattice", "hash-based", args.validators).exercise()
    except (ValueError, OSError) as error:
        parser.exit(1, f"native roster restart qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
