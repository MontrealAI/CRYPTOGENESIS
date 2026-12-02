from pathlib import Path
import tempfile
import unittest

from cryptogenesis.archive import verify_archive
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError
from qualification.prepared_pq import PreparedLedger, genesis
from qualification.restored_pq import PROFILE, REPLACEMENT, RestoredCrypto, RestoredLedger


class RestoredPQBoundaryTests(unittest.TestCase):
    def test_standard_and_prior_research_entry_points_refuse_new_genesis(self):
        initial = genesis({}, {}, "restoration rehearsal", profile=PROFILE)
        with self.assertRaisesRegex(LedgerError, "fixed valueless profile"):
            PreparedLedger(initial, RestoredCrypto(None, None))
        with self.assertRaisesRegex(LedgerError, "both isolated PQ backends"):
            RestoredLedger(initial)
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "ledger.jsonl"
            header = {"format": "cryptogenesis.archive.v1", "genesis": initial}
            archive.write_bytes(canonical(header) + b"\n")
            with self.assertRaisesRegex(LedgerError, "invalid PQ-only valueless genesis profile"):
                verify_archive(archive)

    def test_replacement_gate_is_exact_and_only_opens_after_one_standardized_exit(self):
        rules = object.__new__(RestoredLedger)
        before = {"retired_families": ["elliptic-curve"], "admitted_reserves": []}
        after = {**before, "retired_families": ["elliptic-curve", "lattice"]}
        already = {**after, "admitted_reserves": [REPLACEMENT]}
        for state, suite in ((before, REPLACEMENT), (already, REPLACEMENT), (after, "rsa-pss-3072-sha384")):
            with self.assertRaisesRegex(LedgerError, "requires one retired standardized incumbent"):
                rules._governance_policy(state, "admit_reserve", {"algorithm": suite})
        self.assertEqual(rules._governance_policy(after, "admit_reserve", {"algorithm": REPLACEMENT}), (None, None))
