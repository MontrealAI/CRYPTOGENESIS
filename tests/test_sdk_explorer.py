from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis import archive, public_explorer
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, make_genesis, make_policy
from cryptogenesis.sdk import WitnessedClient
from cryptogenesis.wallet import new_keys


class PublicClientTests(unittest.TestCase):
    def test_current_pin_required_for_queries_and_offline_transfer(self):
        crypto = OpenSSLCrypto()
        owners = {name: {"balance": 83 if name == "alice" else 17, "policy": make_policy(new_keys(crypto).values())}
                  for name in ("alice", "bob")}
        validators = {f"v{i}": make_policy(new_keys(crypto).values()) for i in range(4)}
        genesis = make_genesis(owners, validators, native_asset={"symbol": "TEST", "decimals": 2})
        chain = Ledger(genesis)
        pin = {"schema": 1, "chain_id": chain.chain_id, "height": 0, "block_id": chain.tip}
        with tempfile.TemporaryDirectory() as tmp, patch("cryptogenesis.sdk.retained_checkpoint", return_value=pin) as trusted:
            path = Path(tmp) / "ledger.jsonl"
            archive.write_archive(path, genesis, [])
            client = WitnessedClient(path, Path(tmp) / "client")
            self.assertEqual(client.head()["native_asset"], genesis["native_asset"])
            self.assertEqual(client.balance("alice"), 83)
            request = client.transfer_request("alice", "bob", 7)
            self.assertEqual(request["transaction"]["payload"], {"to": "bob", "amount": 7})
            self.assertTrue(client.review(request))
            trusted.return_value = dict(pin, height=1)
            with self.assertRaisesRegex(ValueError, "advanced"):
                client.balance("alice")

    def test_static_render_escapes_network_identity_and_keeps_large_amounts_exact(self):
        data = {"network": "<test>", "chain_id": "genesis", "tip": "tip", "height": 1, "quorum": 3,
                "validator_count": 4, "supply": str(2**61), "verified_at": "2026-11-30T18:00:00+00:00",
                "retired_families": ["elliptic-curve"], "active_algorithms": ["ml-dsa-65"],
                "accounts": [{"id": "alice", "balance": str(2**61), "policy_version": 2}],
                "retirements": [{"height": 1, "family": "elliptic-curve", "retained_accounts": 1,
                                 "prior_accounts": 1, "unchanged_balances": 1}],
                "events": [{"kind": "retire_family", "actor": "governance", "height": 1, "family": "elliptic-curve"}],
                "resilience": {"incidents": {"module-lattice-compromise": {"ownership_bound": True,
                                                                            "available_validator_count": 0}}}}
        for lang in ("en", "fr"):
            html = public_explorer.render(data, lang)
            self.assertIn("&lt;test&gt;", html)
            self.assertIn(str(2**61), html)
            self.assertIn('1/1', html)
            self.assertIn("0 / 3", html)
            self.assertIn("Modeled resilience" if lang == "en" else "Résilience modélisée", html)
            self.assertNotIn("<script", html)
