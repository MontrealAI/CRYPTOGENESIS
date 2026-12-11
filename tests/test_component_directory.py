from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.research_storage import sha256
from cryptogenesis.validator_registry_governance import FIELD
from qualification.committee_test_transport import CommitteeTestTransport, leaf_commitment
from qualification.component_directory import CACHE_PAGES, write_contact_directory
from qualification.component_topology import read_component_topology
from qualification.remote_component_consensus import DISCOVERY_PER_POLL, RemoteComponentNode


CHAIN = "1" * 96 + ":" + "2" * 96
OBSERVER = "0" * 64


def contact(index):
    role = f"role-{index}"
    return role, {"address": "127.0.0.1", "port": 10000 + index, "name": f"{role}.test",
                  "pin": sha256(role.encode("ascii"))}


class PagedContactDirectoryTests(TestCase):
    def test_ten_thousand_contacts_use_bounded_pages_and_certified_tls_fencing(self):
        with TemporaryDirectory() as root:
            output = Path(root) / "directory"
            receipt = write_contact_directory(output, CHAIN, map(contact, range(10_000)), [OBSERVER])
            path = output / "topology.json"
            topology = read_component_topology(path, receipt["sha256"], CHAIN)
            endpoints = topology.endpoints
            self.assertEqual(len(endpoints), 10_000)
            self.assertEqual(endpoints._page.cache_info().currsize, 0)
            visited = set()
            for cursor in range(0, 10_000, 8):
                window, _ = endpoints.window(cursor, 8)
                visited.update(window)
            self.assertEqual(len(visited), 10_000)
            self.assertLessEqual(endpoints._page.cache_info().currsize, CACHE_PAGES)

            role, row = contact(9980)
            self.assertEqual(endpoints[role].pin, row["pin"])
            transport = CommitteeTestTransport(endpoints, ())
            active = {"validators": {role: None}, "retired_validators": [],
                      FIELD: {role: {"transport": leaf_commitment(row["pin"]), "exited": False}}}
            allowed = transport.allowed_at(SimpleNamespace(_state=active))
            self.assertIn(row["pin"], allowed)
            self.assertIn(contact(1)[1]["pin"], allowed)  # A pinned reader has no signer authority.
            self.assertIn(OBSERVER, allowed)
            self.assertNotIn("f" * 64, allowed)
            retired = {"validators": {}, "retired_validators": [],
                       FIELD: {role: {**active[FIELD][role], "exited": True}}}
            allowed = transport.allowed_at(SimpleNamespace(_state=retired))
            self.assertNotIn(row["pin"], allowed)
            self.assertIn(OBSERVER, allowed)

    def test_wrong_chain_wrong_pin_and_tampered_page_fail_closed(self):
        with TemporaryDirectory() as root:
            output = Path(root) / "directory"
            role, row = contact(0)
            receipt = write_contact_directory(output, CHAIN, [(role, row)], [OBSERVER])
            path = output / "topology.json"
            with self.assertRaisesRegex(ValueError, "independent SHA-256 pin"):
                read_component_topology(path, "1" * 64, CHAIN)
            with self.assertRaisesRegex(ValueError, "trusted chain"):
                read_component_topology(path, receipt["sha256"], CHAIN.replace("1", "3"))
            topo = read_component_topology(path, receipt["sha256"], CHAIN)
            for page in (output / "pages").glob("*.json"):
                page.write_text("{}")
            with self.assertRaisesRegex(ValueError, "manifest pin"):
                topo.endpoints[role]
            fence = CommitteeTestTransport(topo.endpoints, ()).allowed_at(
                SimpleNamespace(_state={"validators": {}, "retired_validators": [], FIELD: {}}))
            self.assertNotIn(row["pin"], fence)

    def test_certified_committee_remains_immediately_available_between_fallback_windows(self):
        with TemporaryDirectory() as root:
            output = Path(root) / "directory"
            receipt = write_contact_directory(output, CHAIN, map(contact, range(40)), [OBSERVER])
            endpoints = read_component_topology(output / "topology.json", receipt["sha256"], CHAIN).endpoints
            node = RemoteComponentNode.__new__(RemoteComponentNode)
            node.identity = "role-0"
            node.remote_endpoints = endpoints
            node.committee_transport = CommitteeTestTransport(endpoints, ())
            node.ledger = SimpleNamespace(_state={"validators": {"role-0": None, "role-1": None}})
            node.discovery_offsets = {}
            node.initial_discovery_offset = 0
            node.next_paged_fallback = 0.0
            with patch("qualification.remote_component_consensus.monotonic", side_effect=(10.0, 10.5, 11.0)):
                first = node._discovery_roles(endpoints, "/certified")
                immediate = node._discovery_roles(endpoints, "/certified")
                fallback = node._discovery_roles(endpoints, "/certified")
            self.assertEqual(immediate, ("role-1",))
            for window in (first, fallback):
                self.assertLessEqual(len(window), DISCOVERY_PER_POLL)
                self.assertEqual(window[0], "role-1")
            self.assertNotEqual(first, fallback)

    def test_compiler_refuses_a_duplicate_leaf_and_address(self):
        with TemporaryDirectory() as root:
            output = Path(root) / "directory"
            first, row = contact(0)
            last, other = contact(1)
            for conflict in ({"pin": row["pin"]}, {"port": row["port"]}):
                with self.subTest(conflict=conflict), self.assertRaisesRegex(ValueError, "must be distinct"):
                    write_contact_directory(output, CHAIN, [(first, row), (last, other | conflict)], [OBSERVER])
