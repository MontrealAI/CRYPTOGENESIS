from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.research_storage import sha256
from cryptogenesis.wallet import write_json
from qualification.roster_restart import FORMAT, read_restart


CHAIN = "a" * 96 + ":" + "b" * 96
TIP = "c" * 96 + ":" + "d" * 96


class RosterRestartTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name)
        self.role = self.path / "v3"
        self.role.mkdir(mode=0o700)
        self.ca = self.path / "ca.pem"
        self.ca.write_bytes(b"fixture CA identity")
        self.genesis = self.topology("genesis", range(1, 5))
        self.active = self.topology("active", (2, 3, 4, 5))
        self.manifest = self.manifest_file("restart", self.genesis, self.active, {1})

    @staticmethod
    def fingerprint(number):
        return format(number, "064x")

    def topology(self, name, roles, *, observer=()):
        path = self.path / (name + ".json")
        write_json(path, {
            "format": "cryptogenesis.peer-topology.v1", "chain_id": CHAIN,
            "peers": {f"v{number}": {"address": "127.0.0.1", "port": 9000 + number, "name": f"v{number}.test",
                                     "pin": self.fingerprint(number)} for number in roles},
            "observer_pins": [self.fingerprint(number) for number in observer],
        })
        return path

    def manifest_file(self, name, previous, current, retired, *, height=2):
        path = self.path / (name + ".json")
        write_json(path, {
            "format": FORMAT, "chain_id": CHAIN, "checkpoint": {"height": height, "block_id": TIP},
            "topology_sha256": sha256(current.read_bytes()), "previous_topology_sha256": sha256(previous.read_bytes()),
            "ca_sha256": sha256(self.ca.read_bytes()),
            "retired_leaves": {f"v{number}": [self.fingerprint(number)] for number in retired},
        })
        return path

    def read(self, manifest, previous, topology_path):
        topology_pin = sha256(topology_path.read_bytes())
        topology = read_topology(topology_path, topology_pin, CHAIN)
        return read_restart(self.role, manifest, sha256(manifest.read_bytes()), previous, chain_id=CHAIN,
                            topology_pin=topology_pin, ca=self.ca, topology=topology)

    def test_retired_endpoint_and_observer_are_ineligible(self):
        with self.assertRaisesRegex(LedgerError, "reintroduces a retired role or leaf"):
            bad = self.manifest_file("same", self.genesis, self.genesis, {1})
            self.read(bad, self.genesis, self.genesis)
        observer = self.topology("observer", (2, 3, 4, 5), observer=(1,))
        with self.assertRaisesRegex(LedgerError, "reintroduces a retired role or leaf"):
            bad = self.manifest_file("changed", self.genesis, observer, {1})
            self.read(bad, self.genesis, observer)

    def test_manifest_binds_predecessor_and_requires_its_removed_leaves(self):
        with self.assertRaisesRegex(ValueError, "differs from its independent SHA-256 pin"):
            self.read(self.manifest, self.active, self.active)
        with self.assertRaisesRegex(ValueError, "inventory does not cover"):
            bad = self.manifest_file("missing", self.genesis, self.active, {2})
            self.read(bad, self.genesis, self.active)

    def test_forward_floor_preserves_retired_leaves_and_legacy_flags_cannot_omit_it(self):
        current = self.read(self.manifest, self.genesis, self.active)
        current.persist(self.role)
        with self.assertRaisesRegex(LedgerError, "must supply its independent active roster"):
            read_restart(self.role, None, None, None, chain_id=CHAIN, topology_pin=None, ca=self.ca, topology=None)
        second = self.topology("second", (3, 4, 5, 6))
        revoked = self.manifest_file("revoked", self.active, second, {2}, height=3)
        with self.assertRaisesRegex(LedgerError, "cannot roll back"):
            self.read(revoked, self.active, second)
        advanced = self.manifest_file("advanced", self.active, second, {1, 2}, height=3)
        next_guard = self.read(advanced, self.active, second)
        self.assertEqual(next_guard.floors, ((3, TIP), (2, TIP)))
        next_guard.persist(self.role)
        with self.assertRaisesRegex(LedgerError, "cannot roll back"):
            self.read(self.manifest, self.genesis, self.active)


if __name__ == "__main__":
    unittest.main()
