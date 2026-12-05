from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import state_pages
from cryptogenesis.submission import transaction_id
from qualification.agijobmanager_transcendence.durable_archive import CompressedSeals, Journal
from qualification.agijobmanager_transcendence.durable_campaign import storage_reservation
from qualification.agijobmanager_transcendence.native_adapter import enrolled_batch_material
from sovereign_compute import batch_campaign


class DurableAGIJobCampaign(unittest.TestCase):
    def test_enrolled_provider_reconstructs_the_stock_genesis(self):
        crypto, seats, keys, expected = batch_campaign.material()
        self.assertEqual(enrolled_batch_material(crypto, keys.__getitem__), (crypto, seats, keys, expected))

    def test_intent_packet_and_outcome_are_reopened_and_cannot_change(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "journal"
            journal = Journal(path)
            body = {"actor": "employer", "nonce": 7}
            intent = {"body": body, "timestamp": 1800000044}
            packet = {"body": body, "signatures": {"example": "signature"}}
            journal.prepare(1, intent)
            journal.bind_packet(1, packet)
            interrupted = Journal(path, create=False)
            self.assertEqual(interrupted.count(), 1)
            self.assertEqual(interrupted.get(1), (intent, packet, None))
            with self.assertRaisesRegex(ValueError, "immutable durable record differs"):
                interrupted.bind_packet(1, {**packet, "signatures": {"example": "different"}})
            outcome = {"transaction": transaction_id(packet), "height": 44, "status": "committed"}
            interrupted.complete(1, outcome)
            self.assertEqual(journal.get(1), (intent, packet, outcome))
            with self.assertRaisesRegex(ValueError, "durable signed packet"):
                journal.complete(1, {**outcome, "transaction": "different"})

    def test_gap_and_multiple_unresolved_intents_refuse(self):
        with TemporaryDirectory() as work:
            journal = Journal(Path(work) / "journal")
            journal.prepare(2, {"body": {"actor": "employer", "nonce": 8}})
            with self.assertRaisesRegex(ValueError, "contiguous order"):
                journal.count()
            journal.prepare(1, {"body": {"actor": "employer", "nonce": 7}})
            with self.assertRaisesRegex(ValueError, "multiple unresolved"):
                journal.count()

    def test_seal_is_lossless_immutable_and_physically_bounded(self):
        with TemporaryDirectory() as work:
            archive = CompressedSeals(Path(work))
            seal = {"native_block": {"body": {"height": 44}}, "padding": "x" * 10000}
            archive.append(44, seal)
            self.assertEqual(archive.count(), 1)
            self.assertEqual(archive(44), seal)
            self.assertLess(archive.path(44).stat().st_size, 1000)
            with self.assertRaises(FileExistsError):
                archive.append(44, {**seal, "padding": "different"})
            self.assertEqual(archive(44), seal)
            self.assertIsNone(storage_reservation(False))
            self.assertEqual(storage_reservation(True)["reserved_bytes"], 21_299_200)
            state_pages.validate_storage(storage_reservation(True))
