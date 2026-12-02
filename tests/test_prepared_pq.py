from pathlib import Path
import tempfile
import unittest

from cryptogenesis.archive import verify_archive
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS, make_policy
from cryptogenesis.wallet import new_keys
from qualification.prepared_pq import PreparedCrypto, PreparedLedger, genesis


class PreparedPQBounds(unittest.TestCase):
    def test_regular_archive_verifier_rejects_the_isolated_profile(self):
        initial = genesis({}, {}, "research")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.jsonl"
            path.write_bytes(canonical({"format": "cryptogenesis.archive.v1", "genesis": initial}) + b"\n")
            with self.assertRaisesRegex(LedgerError, "invalid PQ-only valueless genesis profile"):
                verify_archive(path)

    def test_prepared_profile_requires_its_backend_and_fixed_denomination(self):
        initial = genesis({}, {}, "research")
        with self.assertRaisesRegex(LedgerError, "requires the isolated"):
            PreparedLedger(initial)
        with self.assertRaisesRegex(LedgerError, "fixed valueless profile"):
            PreparedLedger({**initial, "native_asset": {"symbol": "TOK", "decimals": 8}}, PreparedCrypto(None))
        with self.assertRaisesRegex(LedgerError, "invalid PQ-only valueless genesis profile"):
            Ledger(initial, PreparedCrypto(None))

    def test_no_incomplete_enrollment_can_use_the_prepared_profile(self):
        crypto = PreparedCrypto(None)
        actors = {name: make_policy(new_keys(crypto, PQ_ONLY_ALGORITHMS).values())
                  for name in ("alice", "v1", "v2", "v3", "v4")}
        initial = genesis({"alice": {"balance": 1, "policy": actors.pop("alice")}}, actors, "research")
        with self.assertRaisesRegex(LedgerError, "requires every active suite"):
            PreparedLedger(initial, crypto)
