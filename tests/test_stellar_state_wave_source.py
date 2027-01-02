from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification.native_account_expansion import REVIEWED
from qualification.stellar_state_wave_source import (
    MACHINE_READER_FILES, FORK_STATE_READER_FILES, V7_STATE_PROFILE, V7_STATE_READER_FILES,
    COMBINED_STATE_PROFILE, CAPACITY_WALLET_RPC_SOURCE, CAPACITY_WALLET_RPC_STATE_CLOSURE,
    EXTENDED_READER_PROFILES, HISTORICAL_PRODUCER, REPOSITORY_ADMISSION_READER_FILES, WALLET_HANDOFF_CODEC,
    SUCCESSOR_QUALIFICATION_READER_FILES, SUCCESSOR_ROSTER_READER_FILES, SUCCESSION_READER_FILES, verify_source,
)
from qualification.stellar_state_waves import Waves


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs/evidence/stellar-ordinary-integration/original-state-writer.json"
NAMES = REVIEWED + Waves.reviewed


class StateWaveSource(TestCase):
    def test_combined_state_enrollment_preserves_both_exact_closures(self):
        self.assertEqual(EXTENDED_READER_PROFILES[COMBINED_STATE_PROFILE][0], {
            "a8c7ff30d7f571665142852babecf8c7167d3689f0b518a94aec527be1d79058",
            "97e4a20159699b78c10a81b904bc22377f8e7023667c304997d48759995d18f8",
        })
        self.assertEqual(CAPACITY_WALLET_RPC_STATE_CLOSURE, "fb13203309ca35acdd122854a760b4c4730518775fc3a616dccaa01e918a0dd0")

    def test_historical_producer_and_reviewed_reader_have_distinct_immutable_inputs(self):
        historical = wallet.read_json(SAMPLE)["files"]
        installed = {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in NAMES}
        verify_source(HISTORICAL_PRODUCER, historical, NAMES, ROOT)
        self.assertNotEqual(historical, installed)
        with self.assertRaisesRegex(ValueError, "historical state producer source"):
            verify_source(HISTORICAL_PRODUCER, installed, NAMES, ROOT)
        with self.assertRaisesRegex(ValueError, "installed writer source differs"):
            verify_source("028a1b95df45d8bc2de7025cec5fa8162a96ca09", historical, NAMES, ROOT)

    def test_unqualified_installed_state_pages_fail_with_the_exact_historical_trace(self):
        historical = wallet.read_json(SAMPLE)["files"]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in NAMES:
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                copyfile(ROOT / name, root / name)
            path = root / "cryptogenesis/state_pages.py"
            with path.open("ab") as stream:
                stream.write(b"\n# altered reader storage code\n")
            with self.assertRaisesRegex(ValueError, "installed state reader source"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)

    def test_new_reader_digests_enroll_exact_transitive_code(self):
        historical = wallet.read_json(SAMPLE)["files"]
        installed = {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in NAMES}
        profile = EXTENDED_READER_PROFILES.get(sha256(canonical(installed)).hexdigest())
        self.assertIsNotNone(profile)
        _, extra_files = profile
        if sha256(canonical(installed)).hexdigest() == COMBINED_STATE_PROFILE:
            extra_files += (CAPACITY_WALLET_RPC_SOURCE,)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (NAMES + extra_files + (WALLET_HANDOFF_CODEC, "cryptogenesis/chartered_procedure.py", *MACHINE_READER_FILES)
                         + REPOSITORY_ADMISSION_READER_FILES
                         + SUCCESSOR_QUALIFICATION_READER_FILES + SUCCESSOR_ROSTER_READER_FILES):
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                copyfile(ROOT / name, path)
            verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            # Check every enrolled successor member, including selector inputs.
            selected = sha256(canonical(installed)).hexdigest()
            expected = {V7_STATE_PROFILE: 117, COMBINED_STATE_PROFILE: 178}
            if selected in expected:
                complete = tuple(dict.fromkeys(NAMES + extra_files))
                self.assertEqual(len(complete), expected[selected])
                for name in complete:
                    with self.subTest(complete_input=name):
                        member = root / name
                        original = member.read_bytes()
                        try:
                            member.write_bytes(original + b"\n")
                            with self.assertRaises(ValueError):
                                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
                            member.unlink()
                            with self.assertRaises((ValueError, FileNotFoundError)):
                                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
                        finally:
                            member.write_bytes(original)
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            for name in (*FORK_STATE_READER_FILES, *V7_STATE_READER_FILES, "qualification/versioned_seals.py",
                         "qualification/repository_distribution.py", "qualification/repository_release_identity.py",
                         *SUCCESSOR_QUALIFICATION_READER_FILES,
                         *SUCCESSOR_ROSTER_READER_FILES, *SUCCESSION_READER_FILES, "cryptogenesis/atomic_continuity.py",
                         "cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py",
                         "cryptogenesis/chartered_procedure.py", *MACHINE_READER_FILES):
                with self.subTest(input=name):
                    member = root / name
                    original = member.read_bytes()
                    member.unlink()
                    with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                        verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
                    member.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                        verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
                    member.write_bytes(original)
            network = root / "qualification/unified_network.py"
            network.write_bytes(network.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "installed state reader source"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            copyfile(ROOT / "qualification/unified_network.py", network)
            journey = root / "qualification/wallet_journey.py"
            original_journey = journey.read_bytes()
            journey.write_bytes(original_journey + b"\n")
            with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            journey.write_bytes(original_journey)
            detached = root / "qualification/repository_financial_admission.py"
            detached_bytes = detached.read_bytes()
            detached.unlink()
            with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            detached.write_bytes(detached_bytes)
            # A change outside the original writer's source list still fails
            # exact enrollment when it affects a newly introduced runtime.
            with (root / extra_files[-1]).open("ab") as stream:
                stream.write(b"\n# unreviewed dependency change\n")
            with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            copyfile(ROOT / extra_files[-1], root / extra_files[-1])
            codec = root / WALLET_HANDOFF_CODEC
            with codec.open("ab") as stream:
                stream.write(b"\n# unreviewed wallet handoff codec\n")
            with self.assertRaisesRegex(ValueError, "installed state reader dependency closure"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
            codec.unlink()
            with self.assertRaisesRegex(ValueError, "wallet handoff codec is missing"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
