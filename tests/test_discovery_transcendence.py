"""Security and continuity controls for the discovery application journal."""

from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from wasmtime import wat2wasm

from cryptogenesis.crypto import OpenSSLCrypto
from qualification.discovery_transcendence import contract as api
from qualification.discovery_transcendence.campaign import (
    RESERVE, call, descriptor, install, lab_policy, module, signed, vectors,
)
from qualification.discovery_transcendence.registry import Registry


class DiscoveryTranscendenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys, cls.policy = lab_policy(cls.crypto)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "registry.sqlite"
        self.journal = Registry(self.path, self.policy, crypto=self.crypto)
        self.addCleanup(self.journal.__exit__)
        self.candidate = descriptor(RESERVE, self.journal.store(module("reserve_v1")))
        self.pin = api.descriptor_pin(self.candidate)

    def append(self, action, detail, *, journal=None):
        journal = self.journal if journal is None else journal
        return journal.append(signed(journal, self.keys, action, detail))

    def test_registration_batch_rejects_missing_and_forward_edges_atomically(self):
        follower = descriptor("continuity.new-service", self.candidate["module"], dependencies=[self.pin])
        origin = self.journal.head
        with self.assertRaisesRegex(api.DiscoveryError, "not been registered"):
            self.append("register", {"descriptors": [self.candidate, follower]})
        self.assertEqual(self.journal.height, 0)
        self.assertEqual(self.journal.head, origin)
        self.append("register", {"descriptors": [self.candidate]})
        self.append("register", {"descriptors": [follower]})
        self.assertEqual(self.journal.describe(api.descriptor_pin(follower))["status"], "registered")
        with self.assertRaisesRegex(api.DiscoveryError, "already registered"):
            self.append("register", {"descriptors": [self.candidate]})

    def test_policy_and_schema_refuse_injected_authority(self):
        for field, value in (("authority", "monetary-activation"), ("schema", "sovereign.discovery-engine.v9")):
            with self.subTest(field=field), self.assertRaisesRegex(api.DiscoveryError, "unsupported descriptor"):
                self.append("register", {"descriptors": [self.candidate | {field: value}]})
        duplicate = deepcopy(self.policy)
        duplicate["keys"]["operator"] = duplicate["keys"]["reviewer"]
        with self.assertRaisesRegex(api.DiscoveryError, "distinct keys"):
            api.policy_pin(duplicate, self.crypto)
        other = self.policy | {"realm": "other.authority"}
        with Registry(self.path, other, crypto=self.crypto) as rival:
            misplaced = signed(rival, self.keys, "register", {"descriptors": [self.candidate]})
            with self.assertRaisesRegex(api.DiscoveryError, "exact policy and checkpoint"):
                self.journal.append(misplaced)
        self.assertEqual(self.journal.height, 0)

    def test_admission_and_compatibility_fail_closed(self):
        self.append("register", {"descriptors": [self.candidate]})
        with self.assertRaisesRegex(api.DiscoveryError, "unavailable"):
            self.append("activate", {"engine": self.pin})
        proof = self.append("qualify", {"engine": self.pin, "vectors": vectors()})
        with self.assertRaisesRegex(api.DiscoveryError, "exact qualification event"):
            self.append("admit", {"engine": self.pin, "qualification": self.journal.policy})
        self.append("admit", {"engine": self.pin, "qualification": proof})
        self.append("activate", {"engine": self.pin})
        wrong = descriptor(RESERVE, self.journal.store(module("readiness")), version=2, previous=self.pin)
        self.append("register", {"descriptors": [wrong]})
        # The replacement passes its own proposed zero case. The incumbent's vectors detect the drift.
        with self.assertRaisesRegex(api.DiscoveryError, "signed qualification vector"):
            self.append("qualify", {"engine": api.descriptor_pin(wrong), "vectors": [{"words": [], "args": [0],
                                                                                   "expected": 1}]})
        different_abi = descriptor(RESERVE, self.candidate["module"], version=3, previous=self.pin, words=9)
        self.append("register", {"descriptors": [different_abi]})
        with self.assertRaisesRegex(api.DiscoveryError, "qualified interface"):
            self.append("qualify", {"engine": api.descriptor_pin(different_abi), "vectors": vectors()})

    def test_concurrent_writer_cannot_fork_signed_journal(self):
        alternate = self.candidate | {"id": "continuity.alternate"}
        third = self.candidate | {"id": "continuity.another"}
        with Registry(self.path, self.policy, crypto=self.crypto) as stale:
            event = signed(stale, self.keys, "register", {"descriptors": [alternate]})
            self.append("register", {"descriptors": [self.candidate]})
            with self.assertRaisesRegex(api.DiscoveryError, "advanced concurrently"):
                stale.append(event)
        with Registry(self.path, self.policy, crypto=self.crypto) as fresh:
            self.append("register", {"descriptors": [third]}, journal=fresh)
            self.assertEqual(fresh.height, 2)
            self.assertEqual(fresh.describe(api.descriptor_pin(third))["status"], "registered")
            with self.assertRaisesRegex(api.DiscoveryError, "not been registered"):
                fresh.describe(api.descriptor_pin(alternate))

    def test_preserves_pins_and_refuses_corrupted_or_truncated_backups(self):
        install(self.journal, self.keys, self.candidate, vectors())
        backup = self.path.with_name("backup.sqlite")
        self.journal.backup(backup)
        with Registry(backup, self.policy, readonly=True, trusted_head=self.journal.head) as restored:
            self.assertEqual(restored.execute(call(self.pin, [0, 7], [7]))["result"], 1)
        with sqlite3.connect(backup) as mutation:
            mutation.execute("DELETE FROM events WHERE sequence = 4")
        with self.assertRaisesRegex(api.DiscoveryError, "independently trusted checkpoint"):
            Registry(backup, self.policy, readonly=True, trusted_head=self.journal.head)
        other = backup.with_name("changed-module.sqlite")
        self.journal.backup(other)
        with sqlite3.connect(other) as mutation:
            mutation.execute("UPDATE modules SET code = ?", (b"bad",))
        with self.assertRaisesRegex(api.DiscoveryError, "corrupted engine artifact"):
            Registry(other, self.policy, readonly=True, trusted_head=self.journal.head)

    def test_worker_budget_and_single_scope_apply_during_qualification(self):
        modules = {
            "readonly": """(module
                (import "sovereign" "write" (func $write (param i64 i64)))
                (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) unreachable)
                (func (export "query") (param i64 i64 i64 i64 i64) (result i64)
                    (call $write (i64.const 1) (i64.const 1)) (i64.const 0)))""",
            "fuel": """(module
                (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) unreachable)
                (func (export "query") (param i64 i64 i64 i64 i64) (result i64)
                    (loop $again (br $again)) (i64.const 0)))""",
        }
        for label, wat in modules.items():
            with self.subTest(label=label):
                pin = self.journal.store(bytes(wat2wasm(wat)))
                candidate = descriptor(f"controls.{label}", pin)
                self.append("register", {"descriptors": [candidate]})
                with self.assertRaisesRegex(api.DiscoveryError, "reverted during qualification"):
                    self.append("qualify", {"engine": api.descriptor_pin(candidate), "vectors": vectors()})
                self.assertEqual(self.journal.describe(api.descriptor_pin(candidate))["status"], "registered")
