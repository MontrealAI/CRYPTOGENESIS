from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.peer_tls import certificate_pin, read_topology
from cryptogenesis.transport_renewal import (
    AUTHORITY, JOURNAL, approve, assemble, create_statement, install, operator_topology,
    read_authority, resolve, statement_id,
)
from qualification.peer_tls_fixture import OBSERVER, lab_transport


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


class TransportRenewalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        root = Path(temporary.name)
        cls.now = 1000
        cls.chain = f"{'a' * 96}:{'b' * 96}"
        cls.fixture = lab_transport(root / "leaves", {"peer": 441, "other": 442}, renew=("peer",))
        cls.ca = cls.fixture.credentials["peer"].ca
        cls.base_path = root / "topology.json"
        peers = {}
        for identity, endpoint in cls.fixture.endpoints.items():
            fields = asdict(endpoint)
            del fields["alternate_pins"]
            peers[identity] = fields
        wallet.write_json(cls.base_path, {"format": "cryptogenesis.peer-topology.v1", "chain_id": cls.chain,
                                         "peers": peers,
                                         "observer_pins": [certificate_pin(cls.fixture.credentials[OBSERVER].certificate)]})
        cls.base_pin = pin(cls.base_path)
        cls.topology = read_topology(cls.base_path, cls.base_pin, cls.chain)
        cls.policy_path = root / "authority.json"
        cls.approvers = {f"offline-{i}": wallet.new_keys(OpenSSLCrypto(), PQ_ONLY_ALGORITHMS) for i in range(4)}
        wallet.write_json(cls.policy_path, {"format": AUTHORITY, "chain_id": cls.chain,
                                           "topology_sha256": cls.base_pin, "ca_sha256": pin(cls.ca), "quorum": 3,
                                           "approvers": {role: {suite: key.public_key for suite, key in keys.items()}
                                                         for role, keys in cls.approvers.items()}})
        cls.policy_pin = pin(cls.policy_path)
        cls.authority = read_authority(cls.policy_path, cls.policy_pin, cls.chain, cls.base_pin, cls.ca)
        cls.leaf = cls.fixture.replacement_credentials["peer"]

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name)

    def signed(self, view, phase):
        statement = create_statement(view, self.authority, "peer", certificate_pin(self.leaf.certificate),
                                     phase=phase, at_unix=self.now, expires_at=self.now + 10)
        fragments = [approve(self.authority, role, self.approvers[role], statement, at_unix=self.now)
                     for role in sorted(self.approvers)[:3]]
        return statement, fragments

    def advance(self, view, phase):
        statement, fragments = self.signed(view, phase)
        bundle = assemble(self.authority, statement, fragments, at_unix=self.now)
        return install(self.state, self.topology, self.authority, bundle, current_head=view.head,
                       next_head=statement_id(statement), at_unix=self.now)

    def test_signed_overlap_retirement_and_rollback_floor(self):
        base = resolve(self.state, self.topology, self.authority, self.base_pin, at_unix=self.now)
        overlap = self.advance(base, "overlap")
        old_view = wallet.read_json(self.state / JOURNAL)
        pin_old = self.topology.endpoints["peer"].pin
        pin_new = certificate_pin(self.leaf.certificate)
        self.assertEqual(overlap.topology.endpoints["peer"].pins(), (pin_old, pin_new))
        self.assertEqual(set(overlap.topology.allowed_clients()), set(self.topology.allowed_clients()) | {pin_new})
        stable = self.advance(overlap, "retire")
        stable_later = resolve(self.state, self.topology, self.authority, stable.head, at_unix=self.now + 15)
        self.assertEqual(stable_later.revision, 2)
        self.assertEqual(stable_later.topology.endpoints["peer"].pins(), (pin_new,))
        self.assertNotIn(pin_old, stable_later.topology.allowed_clients())
        with self.assertRaisesRegex(ValueError, "independent transport renewal policy"):
            operator_topology(self.topology, self.state, chain_id=self.chain, topology_pin=self.base_pin,
                              ca=self.ca, at_unix=self.now)
        self.assertEqual(operator_topology(
            self.topology, self.state, chain_id=self.chain, topology_pin=self.base_pin, ca=self.ca,
            authority_file=self.policy_path, authority_pin=self.policy_pin, expected_head=stable.head,
            at_unix=self.now,
        )[0].endpoints["peer"].pin, pin_new)
        with self.assertRaisesRegex(ValueError, "retained transport clock"):
            resolve(self.state, self.topology, self.authority, stable.head, at_unix=self.now - 1)
        wallet.write_json(self.state / JOURNAL, old_view, replace=True)
        with self.assertRaisesRegex(ValueError, "independently required head"):
            resolve(self.state, self.topology, self.authority, stable.head, at_unix=self.now)

    def test_failed_approval_or_interrupted_write_never_advance_the_journal(self):
        base = resolve(self.state, self.topology, self.authority, self.base_pin, at_unix=self.now)
        statement, fragments = self.signed(base, "overlap")
        head = statement_id(statement)
        with self.assertRaisesRegex(ValueError, "independent witness quorum"):
            assemble(self.authority, statement, fragments[:-1], at_unix=self.now)
        with self.assertRaisesRegex(ValueError, "duplicate approver"):
            assemble(self.authority, statement, [*fragments, fragments[0]], at_unix=self.now)
        bundle = assemble(self.authority, statement, fragments, at_unix=self.now)
        with self.assertRaisesRegex(ValueError, "authorized window"):
            install(self.state, self.topology, self.authority, bundle, current_head=base.head,
                    next_head=head, at_unix=self.now + 10)
        with patch("cryptogenesis.transport_renewal.wallet.write_json", side_effect=OSError("interrupted")):
            with self.assertRaisesRegex(OSError, "interrupted"):
                install(self.state, self.topology, self.authority, bundle, current_head=base.head,
                        next_head=head, at_unix=self.now)
        self.assertEqual(resolve(self.state, self.topology, self.authority, base.head, at_unix=self.now).revision, 0)
        self.assertFalse((self.state / JOURNAL).exists())

    def test_authority_cannot_substitute_the_same_certificate_bundle_under_another_ca_pin(self):
        changed = self.state / "ca.pem"
        changed.write_bytes(self.ca.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "transport CA differs"):
            read_authority(self.policy_path, self.policy_pin, self.chain, self.base_pin, changed)
        with self.assertRaisesRegex(ValueError, "genesis and topology"):
            read_authority(self.policy_path, self.policy_pin, self.chain, "0" * 64, self.ca)
