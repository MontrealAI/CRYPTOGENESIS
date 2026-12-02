"""Qualify staged leaf renewal with live peers and public native round certificates."""

from argparse import ArgumentParser
from contextlib import ExitStack
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from cryptogenesis import wallet
from cryptogenesis.archive import write_archive
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.history import _check_no_role_overlap
from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS
from cryptogenesis.peer_tls import PeerClient, certificate_pin, read_topology
from cryptogenesis.transport_renewal import (
    AUTHORITY, JOURNAL, approve, assemble, create_statement, install, operator_topology,
    read_authority, resolve, statement_id,
)

from .faest_bridge import _open_bridges as open_faest_builds
from .live_admission import submit
from .live_admission_campaign import LiveNetwork, verify_live_history
from .peer_tls_fixture import OBSERVER, RoleTransport, lab_transport
from .restored_pq import RestoredCrypto
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_campaign import Campaign
from .unified_rules import UnifiedLedger


TARGET = "v2"
SCHEMA = "cryptogenesis.transport-renewal-qualification.v1"


def sha_file(path):
    return sha256(path.read_bytes()).hexdigest()


def rejects(operation, phrase):
    try:
        operation()
    except ValueError as error:
        if phrase not in str(error):
            raise
        return True
    return False


class RenewalNetwork(LiveNetwork):
    def __init__(self, root, ledger, wallets, output):
        super().__init__(root, ledger, wallets)
        self.transport = lab_transport(root / "transport", self.endpoints, renew=(TARGET,))
        self.client = self.transport.client(OBSERVER)
        self.certificate_role = self.transport.replacement_credentials[TARGET]
        self.ca = output / "transport-ca.pem"
        self.ca.write_bytes(self.certificate_role.ca.read_bytes())
        self.policy_path = output / "transport-authority.json"
        self.topology_path = output / "transport-topology.json"
        self.heads = {}
        self.switched = False
        peers = {}
        for name, endpoint in self.transport.endpoints.items():
            entry = asdict(endpoint)
            del entry["alternate_pins"]
            peers[name] = entry
        wallet.write_json(self.topology_path, {"format": "cryptogenesis.peer-topology.v1", "chain_id": ledger.chain_id,
                                             "peers": peers,
                                             "observer_pins": [certificate_pin(self.transport.credentials[OBSERVER].certificate)]})
        self.topology_pin = sha_file(self.topology_path)
        self.base = read_topology(self.topology_path, self.topology_pin, ledger.chain_id)
        self.observed = self.base
        approval_ids = [f"transport-approver-{number}" for number in range(1, ledger.validator_count + 1)]
        backend = OpenSSLCrypto()
        self.approvers = {identity: wallet.new_keys(backend, PQ_ONLY_ALGORITHMS) for identity in approval_ids}
        wallet.write_json(self.policy_path, {"format": AUTHORITY, "chain_id": ledger.chain_id,
                                           "topology_sha256": self.topology_pin, "ca_sha256": sha_file(self.ca),
                                           "quorum": ledger.quorum,
                                           "approvers": {identity: {name: key.public_key for name, key in keys.items()}
                                                         for identity, keys in self.approvers.items()}})
        self.authority_pin = sha_file(self.policy_path)
        self.authority = read_authority(self.policy_path, self.authority_pin, ledger.chain_id, self.topology_pin, self.ca)
        _check_no_role_overlap(ledger.state, self.authority.keyset)

    @property
    def now(self):
        return int(time())

    def transport_for(self, identity):
        expected = self.heads.get(identity)
        config = {"authority_file": self.policy_path, "authority_pin": self.authority_pin, "expected_head": expected}
        topology, authority = operator_topology(
            self.base, self.root / identity, chain_id=self.ledger.chain_id, topology_pin=self.topology_pin,
            ca=self.ca, at_unix=self.now, **(config if expected is not None else {}),
        )
        selected = self.certificate_role if self.switched and identity == TARGET else self.transport.credentials[identity]
        credentials = topology.credentials_for(identity, self.ca, selected.certificate, selected.key,
                                               ca_pem=authority.ca_pem if authority is not None else None)
        return RoleTransport(credentials, dict(topology.endpoints), topology.allowed_clients())

    def fetch(self, identity, path):
        return self.client.fetch(self.observed.endpoints[identity], path)

    def install_role(self, name, bundle, expected):
        prior = self.heads.get(name, self.topology_pin)
        view = install(self.root / name, self.base, self.authority, bundle, current_head=prior,
                       next_head=expected, at_unix=self.now)
        self.heads[name] = expected
        self.observed = view.topology
        return view

    def statement(self, view, phase):
        return create_statement(view, self.authority, TARGET, certificate_pin(self.certificate_role.certificate),
                                phase=phase, at_unix=self.now, expires_at=self.now + 300)

    def fragments(self, statement):
        return [approve(self.authority, name, self.approvers[name], statement, at_unix=self.now)
                for name in tuple(self.approvers)[:self.ledger.quorum]]


class RenewalCampaign(Campaign):
    def transfer_at(self, network, amount, *, roles):
        envelope = self.transfer(amount)
        receipt = submit(network.root / roles[-1], envelope)
        if not receipt["accepted"] or receipt["duplicate"]:
            raise LedgerError("live transfer was not freshly admitted during transport rollout")
        height = network.ledger.height + 1
        seal = network.collect(height, roles)
        if seal["native_block"]["body"]["transactions"] != [envelope]:
            raise LedgerError("native transfer during transport rollout differs from the submitted authorization")
        write = self.output / f"seal-{height:03d}.json"
        wallet.write_json(write, seal)
        return seal

    def exercise(self):
        self.genesis_evidence()
        start = monotonic()
        with TemporaryDirectory(prefix="cryptogenesis-transport-renewal-") as temporary:
            root = Path(temporary)
            with RenewalNetwork(root, self.genesis, self.validators, self.output) as network:
                self.network = network
                roles = self.active
                network.start(roles)
                self.transfer_at(network, 5, roles=roles)
                self.check("unchanged_static_peers_certify_the_base_history", network.ledger.height == 1)
                base = resolve(root / TARGET, network.base, network.authority, network.topology_pin, at_unix=network.now)
                original = network.transport.credentials[TARGET]
                replacement = network.certificate_role
                self.check("static_topology_still_rejects_a_new_local_leaf",
                           rejects(lambda: base.topology.credentials_for(
                               TARGET, network.ca, replacement.certificate, replacement.key), "pinned peer identity"))
                overlap = network.statement(base, "overlap")
                fragments = network.fragments(overlap)
                self.check("subquorum_cannot_prepare_overlap",
                           rejects(lambda: assemble(network.authority, overlap, fragments[:-1],
                                                    at_unix=network.now), "independent witness quorum"))
                bundle = assemble(network.authority, overlap, fragments, at_unix=network.now)
                overlap_head = statement_id(overlap)
                wallet.write_json(self.output / "overlap.json", bundle)
                ledger_keys = next(iter(self.validators.values()))
                self.check("ledger_keys_cannot_authorize_a_transport_revision", rejects(
                    lambda: approve(network.authority, fragments[0]["approver"], ledger_keys, overlap,
                                    at_unix=network.now), "both independently authorized PQ keys"))
                changed = {"statement": {**overlap, "new_pin": "0" * 64}, "approvals": bundle["approvals"]}
                self.check("changing_the_authorized_leaf_invalidates_the_bundle", rejects(
                    lambda: install(root / TARGET, network.base, network.authority, changed,
                                    current_head=base.head, next_head=statement_id(changed["statement"]),
                                    at_unix=network.now), "signature verification failed"))
                self.check("expired_approval_cannot_advance_the_journal", rejects(
                    lambda: install(root / TARGET, network.base, network.authority, bundle,
                                    current_head=base.head, next_head=overlap_head,
                                    at_unix=overlap["expires_at"]), "authorized window"))
                for index, name in enumerate(roles):
                    network.stop(name)
                    staged = network.install_role(name, bundle, overlap_head)
                    network.start((name,))
                    if index == 0:
                        self.transfer_at(network, 7, roles=roles)
                        self.check("partly_staged_peers_interoperate_with_unmodified_static_peers",
                                   len(network.heads) == 1 and network.ledger.height == 2)
                old_state = wallet.read_json(root / TARGET / JOURNAL)
                network.stop(TARGET)
                network.switched = True
                network.start((TARGET,))
                self.check("renewed_leaf_works_only_with_an_authorized_overlap_pin",
                           network.client.fetch(network.base.endpoints[TARGET], "/messages") is None
                           and isinstance(network.fetch(TARGET, "/messages"), list))
                old_client = PeerClient(original)
                self.check("old_client_remains_usable_during_controlled_overlap",
                           isinstance(old_client.fetch(staged.topology.endpoints[roles[0]], "/messages"), list))

                # Wide enough to retain quorum and small enough to require the switched role.
                overlap_quorum = tuple(roles[:network.ledger.quorum])
                withheld = tuple(name for name in roles if name not in overlap_quorum)
                for name in withheld:
                    network.stop(name)
                seal = self.transfer_at(network, 11, roles=overlap_quorum)
                self.check("mixed_leaf_quorum_includes_the_renewed_validator",
                           TARGET in seal["precommits"]["signatures"] and network.ledger.height == 3)
                network.start(withheld)
                self.check("returning_old_leaf_peer_catches_up_through_the_overlap",
                           all(network.status(name, 3)["tip"] == network.ledger.tip for name in withheld))

                retirement = network.statement(staged, "retire")
                retirement_fragments = network.fragments(retirement)
                self.check("overlap_approvals_cannot_be_reused_to_retire_the_old_leaf",
                           rejects(lambda: assemble(network.authority, retirement, fragments,
                                                    at_unix=network.now), "different statement"))
                retire = assemble(network.authority, retirement, retirement_fragments, at_unix=network.now)
                final_head = statement_id(retirement)
                wallet.write_json(self.output / "retire.json", retire)
                for name in roles:
                    network.stop(name)
                    stable = network.install_role(name, retire, final_head)
                    network.start((name,))
                self.check("retired_leaf_is_rejected_as_both_client_and_startup_credential",
                           all(old_client.fetch(endpoint, "/messages") is None
                               for endpoint in stable.topology.endpoints.values())
                           and rejects(lambda: stable.topology.credentials_for(
                               TARGET, network.ca, original.certificate, original.key), "pinned peer identity"))
                new_client = PeerClient(replacement)
                self.check("new_leaf_retains_both_server_and_client_access",
                           all(isinstance(new_client.fetch(endpoint, "/messages"), list)
                               for endpoint in stable.topology.endpoints.values()))
                self.check("legacy_flags_cannot_reset_an_operator_with_a_retained_revision", rejects(
                    lambda: operator_topology(network.base, root / TARGET, chain_id=network.ledger.chain_id,
                                              topology_pin=network.topology_pin, ca=network.ca, at_unix=network.now),
                    "independent transport renewal policy and head"))
                restored = root / "restored"
                restored.mkdir(mode=0o700)
                wallet.write_json(restored / JOURNAL, old_state)
                self.check("restored_overlap_state_fails_the_independently_retained_head", rejects(
                    lambda: resolve(restored, network.base, network.authority, final_head, at_unix=network.now),
                    "independently required head"))
                self.check("retirement_cannot_be_undone_by_reapplying_overlap", rejects(
                    lambda: install(root / TARGET, network.base, network.authority, bundle,
                                    current_head=overlap_head, next_head=overlap_head, at_unix=network.now),
                    "independently required head"))
                self.transfer_at(network, 13, roles=roles)
                self.check("native_certificates_continue_after_the_retired_leaf_is_removed",
                           network.ledger.height == 4 and network.ledger.state["accounts"]["bob"]["balance"] == 36)
                (self.output / "transport-old-leaf.pem").write_bytes(original.certificate.read_bytes())
                (self.output / "transport-new-leaf.pem").write_bytes(replacement.certificate.read_bytes())
                wallet.write_json(self.output / "transport-events.json", wallet.read_json(root / TARGET / JOURNAL))
                write_archive(self.output / "ledger.jsonl", self.genesis.genesis,
                              [seal["native_block"] for seal in network.seals], crypto=self.crypto,
                              ledger_type=UnifiedLedger)
                chain_id, tip = network.ledger.chain_id, network.ledger.tip
                pins = {"genesis": chain_id, "topology": network.topology_pin, "authority": network.authority_pin,
                        "overlap": overlap_head, "retirement": final_head}
        result = verify_live_history(self.output, self.crypto, chain_id, tip)
        result.update(schema=SCHEMA, checks=self.checks, pins=pins, renewed_role=TARGET,
                      elapsed_milliseconds=int((monotonic() - start) * 1000),
                      scope="local valueless native peers, classical mTLS and a separate trusted TLS issuer")
        wallet.write_json(self.output / "report.json", result)
        return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--faest-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        with ExitStack() as stack:
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest_builds(args.faest_archive, ("reference",)))["reference"]
            crypto = RestoredCrypto(sqisign, faest)
            args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
            result = RenewalCampaign(args.output, crypto, "lattice", "hash-based", args.validators).exercise()
    except (OSError, ValueError) as error:
        parser.exit(1, f"transport renewal qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
