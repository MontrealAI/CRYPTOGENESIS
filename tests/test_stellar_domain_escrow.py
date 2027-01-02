from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from os import environ
from pathlib import Path
from shutil import copyfile
from sysconfig import get_config_var
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification.stellar_domain_campaign import FILES, next_phase, reconcile
from qualification.stellar_domain_escrow import C, QUEUE_LIMIT, pin, verify_intent
from qualification.stellar_domain_reader import (
    MACHINE_READER_FILES,
    AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES, FORK_REPLAY_FILES, V6_REPLAY_FILES, V7_REPLAY_FILES,
    COMBINED_REPLAY_FILES, COMBINED_WALLET_PROFILE, WIDE_WALLET_REPLAY_PROFILES,
    CAPACITY_WALLET_RPC_SOURCE, CAPACITY_WALLET_RPC_DOMAIN_CLOSURE,
    BROWSER_ACCESS_SOURCE,
    REPOSITORY_ADMISSION_REPLAY_FILES,
    SUCCESSOR_QUALIFICATION_REPLAY_FILES,
    SUCCESSOR_ROSTER_REPLAY_FILES, SUCCESSION_REPLAY_FILES,
    BROWSER_SUBMISSION_SOURCE,
    COMPENSATION_SOURCE,
    DYNASTY_REPLAY_EXTRA_FILES,
    EXPANDED_TEST_REPLAY_EXTRA_FILES,
    FEDERATION_REPLAY_EXTRA_FILES,
    TRANSCENDENCE_REPLAY_EXTRA_FILES,
    TRANSCENDENCE_COMMITTEE_FILES, TRANSCENDENCE_CONTINUITY_FILES, TRANSCENDENCE_DELIVERY_FILES,
    TRANSCENDENCE_MANAGED_FILES, TRANSCENDENCE_RUNTIME_FILES,
    DIRECT_TIMED_REPLAY_EXTRA_FILES, READER_EXTRA_FILES, RESOURCE_REPLAY_EXTRA_FILES, TEMPORAL_REPLAY_EXTRA_FILES,
    DESKTOP_WALLET_EXTRA_FILES, PAYMENT_WALLET_EXTRA_FILES, WALLET_HANDOFF_CODEC, WIDE_WALLET_EXTRA_FILES,
    verify, verify_source_files,
)
from qualification.stellar_domain_transport import Wire


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs/evidence/stellar-domain-escrow"
PRODUCER = "ae5d545bee21252937edf42cbe92ed00aa8cbf03"
SUCCESSOR = "fa59052194132d47290bc587a0adcbc917cdd053"


class DomainAccounting(TestCase):
    def test_combined_domain_enrollment_preserves_both_exact_closures(self):
        self.assertEqual(WIDE_WALLET_REPLAY_PROFILES[COMBINED_WALLET_PROFILE], {
            "974b84d478f187555fe168e575c9c8db9004fd43f4835649c802bdc12d915eca",
            "ac2f542b8f13497d8cfc79118f2fd695e117d3c31b1aec2389357f79fefad925",
        })
        self.assertEqual(CAPACITY_WALLET_RPC_DOMAIN_CLOSURE, "00ca3e16c36e89ef5ac43671bc7e0516220398c0ad6258ba1a01dfc3cc5ea94a")

    def test_only_an_exclusive_held_decision_can_be_closed(self):
        for wrong in ("pay", "refund", "grant"):
            with self.assertRaises(ValueError):
                next_phase({}, wrong, "op")
        for local, terminal in (("use", "pay"), ("return", "refund")):
            state = {}
            for event in ("fund", "grant", local, terminal):
                next_phase(state, event, "op")
            with self.assertRaises(ValueError):
                next_phase(state, terminal, "op")

    def test_fee_reserve_and_principal_are_counted_once(self):
        owner = {"accounts": {"one": 7}, "vaults": {"op": 13}, "supply": {"accounts": "20", "total": "20"}}
        lots = [{"id": "op", "principal": 11, "fee": 2}]
        view = reconcile(owner, {"op": "grant"}, lots)["exclusive"]
        self.assertEqual(
            (view["remote_available"], view["release_fee_reserve"], sum(view.values())), (11, 2, 20)
        )
        with self.assertRaises(ValueError):
            reconcile(owner, {"op": "refund"}, lots)

    def test_no_timeout_or_wrong_recipient_custody_intent(self):
        authority = {"chain_id": "chain"}
        lot = {"sponsor": "s", "beneficiary": "b", "vault": "v", "principal": 10, "fee": 2}
        tx = {
            "chain_id": "chain",
            "actor": "v",
            "kind": "transfer",
            "nonce": 0,
            "policy_version": 1,
            "payload": {"to": "b", "amount": 10, "fee": 2},
        }
        verify_intent(authority, lot, "use", tx)
        for decision in ("timeout", "return"):
            with self.assertRaises(ValueError):
                verify_intent(authority, lot, decision, tx)
        with self.assertRaises(ValueError):
            verify_intent(authority, lot, "use", {**tx, "nonce": 1})

    def test_exact_store_forward_and_exhaustion(self):
        raw = canonical({"a": "exact"})
        with TemporaryDirectory() as tmp, closing(Wire(Path(tmp) / "spool", lambda *a, **kw: None)) as wire:
            wire.send("one", raw, distance=C + 1)
            wire.advance(1)
            self.assertEqual(wire.deliveries(), [])
            wire.advance(10, isolated=True)
            self.assertEqual(wire.deliveries(), [])
            before = wire.reopen()
            self.assertEqual(before["reopened"], before["before"])
            wire.advance(10)
            self.assertEqual(wire.deliveries(), [("one", {"a": "exact"})])
            for i in range(QUEUE_LIMIT):
                wire.send(str(i), raw, distance=C)
            with self.assertRaisesRegex(ValueError, "queue is full"):
                wire.send("overflow", raw, distance=C)
            self.assertEqual(wire.snapshot()["bytes"], QUEUE_LIMIT * len(raw))


class PublicDomainEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.captured = Path(tmp.name)
        with ZipFile(SAMPLE / "history.zip") as sample:
            sample.extractall(cls.captured)
        cls.head, cls.authority, cls.trace = [
            wallet.read_json(SAMPLE / (k + ".json")) for k in ("head", "authority-pin", "trace-pin")
        ]
        cls.library = Path(
            environ.get("CRYPTOGENESIS_LIBCRYPTO", "")
            or (Path("/usr/lib") / str(get_config_var("MULTIARCH")) / "libcrypto.so.3")
        )

    def replay(self, **options):
        args = {
            "head": self.head,
            "trusted_authority": self.authority,
            "trusted_trace": self.trace,
            "source": PRODUCER,
        }
        return verify(self.captured, crypto_path=self.library, **(args | options))

    def test_external_pins_are_mandatory(self):
        for options in (
            {"source": "0" * 40},
            {"source": SUCCESSOR},
            {"trusted_authority": "other"},
            {"trusted_trace": "other"},
            {"head": self.head | {"height": 4}},
        ):
            with self.subTest(**options), self.assertRaisesRegex(ValueError, "independently selected"):
                self.replay(**options)

    def test_exact_signed_history_and_public_sqlite_replay(self):
        if not self.library.is_file():
            self.skipTest("select the OpenSSL 3.5+ library with CRYPTOGENESIS_LIBCRYPTO")
        result = self.replay()
        expected = wallet.read_json(SAMPLE / "cold-readback.json")
        self.assertGreater(result.pop("cold_elapsed_ns"), 0)
        expected.pop("cold_elapsed_ns")
        self.assertEqual(result, expected)

    def test_claimed_successor_files_cannot_replace_the_original_producer(self):
        path = self.captured / "trace.json"
        original = wallet.read_json(path)
        changed = deepcopy(original)
        changed["source_files"]["qualification/native_account_expansion.py"] = (
            "12ea9785adeb32fce4ad913f2bd79596134c7044a32160efdda233ea7bf5eea6"
        )
        wallet.write_json(path, changed, replace=True)
        try:
            with self.assertRaisesRegex(ValueError, "enrolled historical Git tree"):
                self.replay(trusted_trace=pin("execution-trace", changed))
        finally:
            wallet.write_json(path, original, replace=True)

    def test_unreviewed_reader_dependencies_and_wrong_fresh_manifest_are_refused(self):
        historical = wallet.read_json(self.captured / "trace.json")["source_files"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            closure = FILES + READER_EXTRA_FILES + RESOURCE_REPLAY_EXTRA_FILES + TEMPORAL_REPLAY_EXTRA_FILES
            successor = (FORK_REPLAY_FILES + V6_REPLAY_FILES + V7_REPLAY_FILES + COMBINED_REPLAY_FILES
                         + (CAPACITY_WALLET_RPC_SOURCE,)
                         + DESKTOP_WALLET_EXTRA_FILES + WIDE_WALLET_EXTRA_FILES
                         + (BROWSER_SUBMISSION_SOURCE, BROWSER_ACCESS_SOURCE)
                         + DYNASTY_REPLAY_EXTRA_FILES + REPOSITORY_ADMISSION_REPLAY_FILES
                         + EXPANDED_TEST_REPLAY_EXTRA_FILES + FEDERATION_REPLAY_EXTRA_FILES
                         + TRANSCENDENCE_REPLAY_EXTRA_FILES + TRANSCENDENCE_DELIVERY_FILES
                         + TRANSCENDENCE_CONTINUITY_FILES + TRANSCENDENCE_COMMITTEE_FILES
                         + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
                         + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
                         + ("cryptogenesis/atomic_continuity.py", "cryptogenesis/chartered_test.py",
                            "cryptogenesis/panel_recovery_test.py", "cryptogenesis/chartered_procedure.py", *MACHINE_READER_FILES))
            for name in (closure + DIRECT_TIMED_REPLAY_EXTRA_FILES + AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES
                         + (WALLET_HANDOFF_CODEC, COMPENSATION_SOURCE) + PAYMENT_WALLET_EXTRA_FILES
                         + successor):
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                copyfile(ROOT / name, root / name)
            current = {n: sha256((root / n).read_bytes()).hexdigest() for n in FILES}
            verify_source_files(PRODUCER, historical, root)
            verify_source_files(SUCCESSOR, current, root)
            # Every member of the exact 135-file enrolled combined closure must remain
            # necessary. No checksum from the received archive grants a waiver.
            complete = tuple(dict.fromkeys(
                closure + DIRECT_TIMED_REPLAY_EXTRA_FILES + AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES
                + (WALLET_HANDOFF_CODEC, COMPENSATION_SOURCE) + PAYMENT_WALLET_EXTRA_FILES
                + successor
            ))
            self.assertEqual(len(complete), 135)
            for name in complete:
                with self.subTest(closure_member=name):
                    member = root / name
                    original = member.read_bytes()
                    try:
                        member.write_bytes(original + b"\n")
                        with self.assertRaises(ValueError):
                            verify_source_files(PRODUCER, historical, root)
                        member.unlink()
                        with self.assertRaises((ValueError, FileNotFoundError)):
                            verify_source_files(PRODUCER, historical, root)
                    finally:
                        member.write_bytes(original)
            verify_source_files(PRODUCER, historical, root)
            for name in (*V6_REPLAY_FILES, *V7_REPLAY_FILES, "qualification/versioned_seals.py",
                         "qualification/repository_distribution.py", *SUCCESSOR_QUALIFICATION_REPLAY_FILES,
                         *SUCCESSOR_ROSTER_REPLAY_FILES, *SUCCESSION_REPLAY_FILES, "cryptogenesis/atomic_continuity.py",
                         "cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py",
                         "cryptogenesis/chartered_procedure.py", *MACHINE_READER_FILES):
                with self.subTest(missing=name):
                    member = root / name
                    member.unlink()
                    with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                        verify_source_files(PRODUCER, historical, root)
                    copyfile(ROOT / name, member)
            for name in ("qualification/repository_distribution.py", "qualification/repository_release_identity.py",
                         *SUCCESSOR_QUALIFICATION_REPLAY_FILES,
                         *SUCCESSOR_ROSTER_REPLAY_FILES,
                         "qualification/unified_network.py", "qualification/wallet_journey.py",
                         "cryptogenesis/wallet_app.py", "cryptogenesis/chartered_procedure.py", *MACHINE_READER_FILES,
                         *TRANSCENDENCE_CONTINUITY_FILES, *TRANSCENDENCE_COMMITTEE_FILES,
                         *TRANSCENDENCE_MANAGED_FILES, *TRANSCENDENCE_RUNTIME_FILES):
                with self.subTest(input=name):
                    member = root / name
                    original = member.read_bytes()
                    member.write_bytes(original + b"\n")
                    with self.assertRaises(ValueError):
                        verify_source_files(PRODUCER, historical, root)
                    member.write_bytes(original)
            sdk = root / "sovereign_compute/native_sdk.py"
            original_sdk = sdk.read_bytes()
            sdk.write_bytes(original_sdk + b"\n# substituted an unenrolled installed wallet SDK\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            sdk.write_bytes(original_sdk)
            codec = root / WALLET_HANDOFF_CODEC
            original_codec = codec.read_bytes()
            codec.write_bytes(original_codec + b"\n# substituted an unenrolled wallet codec\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            codec.unlink()
            with self.assertRaisesRegex(ValueError, "wallet handoff codec is missing"):
                verify_source_files(PRODUCER, historical, root)
            codec.write_bytes(original_codec)
            worker = root / "sovereign_compute/prague_resource_worker.py"
            original_worker = worker.read_bytes()
            worker.write_bytes(original_worker + b"\n# substituted unreviewed resource execution code\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            worker.write_bytes(original_worker)
            clock = root / "cryptogenesis/certified_time.py"
            original_clock = clock.read_bytes()
            clock.write_bytes(original_clock + b"\n# substituted unreviewed clock code\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            clock.write_bytes(original_clock)
            adapter = root / "qualification/direct_timed_round.py"
            original_adapter = adapter.read_bytes()
            adapter.write_bytes(original_adapter + b"\n# substituted unreviewed timed proposer\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            adapter.write_bytes(original_adapter)
            storage_tree = root / "cryptogenesis/evm_storage_tree.py"
            original_storage_tree = storage_tree.read_bytes()
            storage_tree.write_bytes(original_storage_tree + b"\n# substituted unreviewed contract storage code\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            storage_tree.write_bytes(original_storage_tree)
            compensation = root / COMPENSATION_SOURCE
            source = compensation.read_bytes()
            compensation.write_bytes(source + b"\n# substituted an unenrolled compensation module\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            compensation.unlink()
            with self.assertRaisesRegex(ValueError, "compensation source is missing"):
                verify_source_files(PRODUCER, historical, root)
            compensation.write_bytes(source)
            payment = root / "cryptogenesis/wallet_evm_address.py"
            original_payment = payment.read_bytes()
            payment.write_bytes(original_payment + b"\n# substituted payment resolver\n")
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            payment.write_bytes(original_payment)
            for name in ("index.html", "wallet.js"):
                asset = root / "cryptogenesis/wallet_web" / name
                original_asset = asset.read_bytes()
                asset.write_bytes(original_asset + b"\n")
                with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                    verify_source_files(PRODUCER, historical, root)
                asset.write_bytes(original_asset)
            for name in successor:
                member = root / name
                original = member.read_bytes()
                member.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                    verify_source_files(PRODUCER, historical, root)
                member.write_bytes(original)
            admission = root / BROWSER_ACCESS_SOURCE
            source = admission.read_bytes()
            admission.unlink()
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            admission.write_bytes(source)
            detached = root / "qualification/repository_financial_admission.py"
            detached_bytes = detached.read_bytes()
            detached.unlink()
            with self.assertRaisesRegex(ValueError, "wallet and native inspection dependencies"):
                verify_source_files(PRODUCER, historical, root)
            detached.write_bytes(detached_bytes)
            verify_source_files(PRODUCER, historical, root)
            with (root / "cryptogenesis/ledger.py").open("ab") as writer:
                writer.write(b"\n# changed installed source\n")
            with self.assertRaisesRegex(ValueError, "enrolled historical replay profiles"):
                verify_source_files(PRODUCER, historical, root)
            with self.assertRaisesRegex(ValueError, "installed producer dependencies"):
                verify_source_files(SUCCESSOR, current, root)

    def test_rewritten_journal_receipt_is_refused_even_with_fresh_observation_pin(self):
        if not self.library.is_file():
            self.skipTest("select the OpenSSL 3.5+ library with CRYPTOGENESIS_LIBCRYPTO")
        path = self.captured / "trace.json"
        original = wallet.read_json(path)
        changed = deepcopy(original)
        changed["process_faults"]["destination"]["before"]["lots"]["lot-a"]["decision"] = None
        wallet.write_json(path, changed, replace=True)
        try:
            with self.assertRaisesRegex(ValueError, "restoration differs"):
                self.replay(trusted_trace=pin("execution-trace", changed))
        finally:
            wallet.write_json(path, original, replace=True)
