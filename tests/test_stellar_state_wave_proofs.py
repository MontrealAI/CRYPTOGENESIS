"""Check published native membership, authority and settlement proofs against external roots."""

from os import environ
from pathlib import Path
from sysconfig import get_config_var
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from cryptogenesis import wallet
from qualification.stellar_state_wave_archive import META, safe_names
from qualification.stellar_state_wave_proofs import inspect
from qualification.unified_network import StandardCrypto


SAMPLE = Path(__file__).resolve().parents[1] / "docs/evidence/stellar-state-waves"
TARGETS = (32776, 40960, 49152)


class NativeCohortProofs(TestCase):
    @classmethod
    def setUpClass(cls):
        provider = environ.get("CRYPTOGENESIS_LIBCRYPTO")
        library = (
            Path(provider)
            if provider
            else Path("/usr/lib") / str(get_config_var("MULTIARCH")) / "libcrypto.so.3"
        )
        if not library.is_file():
            from unittest import SkipTest

            raise SkipTest("select the OpenSSL 3.5+ library with CRYPTOGENESIS_LIBCRYPTO")
        cls.backend = StandardCrypto(memory_library=str(library))
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        with ZipFile(SAMPLE / "proofs.zip") as archive:
            archive.extractall(cls.folder)
        cls.pins = wallet.read_json(SAMPLE / "proof-pins.json")

    def test_three_authenticated_counts_and_enrolled_native_job(self):
        result = inspect(self.folder, self.pins, TARGETS, self.backend)
        self.assertEqual([result["selected"][str(c)]["count"] for c in TARGETS], list(TARGETS))
        self.assertEqual([result["selected"][str(c)]["job_escrow"] for c in TARGETS], [15, 15, 15])
        self.assertEqual(
            (result["native_payout"], result["worker_settlement_net"], result["settlement_fee"]), (15, 12, 3)
        )

    def test_reused_or_substituted_state_head_is_refused(self):
        wrong = {**self.pins, "40960": self.pins["32776"]}
        with self.assertRaisesRegex(ValueError, "selected head"):
            inspect(self.folder, wrong, TARGETS, self.backend)

    def test_native_validator_quorum_is_required(self):
        path = self.folder / "32776.json"
        original = wallet.read_json(path)
        changed = wallet.read_json(path)
        votes = changed["seal"]["native_block"]["certificate"]
        del votes[next(iter(votes))]
        wallet.write_json(path, changed, replace=True)
        try:
            with self.assertRaisesRegex(ValueError, "quorum"):
                inspect(self.folder, self.pins, TARGETS, self.backend)
        finally:
            wallet.write_json(path, original, replace=True)


class NativeArchiveShape(TestCase):
    def test_accepts_only_the_complete_named_public_inventory(self):
        names = [
            *META,
            *(f"waves/{i}.json" for i in range(1, 4)),
            *(f"refusals/{i:02}.json" for i in range(1, 9)),
            "seals/00000.jsonl.gz",
            "snapshot/pages/" + "a" * 96 + "-" + "b" * 96 + ".json",
        ]
        safe_names(names)
        for different in (
            names + ["unregistered.json"],
            names + [names[0]],
            names + ["seals/00002.jsonl.gz"],
            [n for n in names if n != "head.json"],
        ):
            with self.subTest(), self.assertRaises(ValueError):
                safe_names(different)
