from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import genesis_ceremony as ceremony, multihost, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import make_policy


class GenesisConsentTests(unittest.TestCase):
    def test_signers_attest_explicit_parameters_and_allocations(self):
        backend = OpenSSLCrypto()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            keys = wallet.new_keys(backend)
            paths = []
            for i in range(4):
                path = root / f"v{i}"
                multihost.prepare_validator(path, path.name, 8010 + i)
                paths.append(path / "registration.json")
            spec = {"network": "Consent qualification", "profile": "hybrid-survivors",
                    "native_asset": {"symbol": "TEST", "decimals": 3},
                    "accounts": {"owner": {"balance": 1234, "policy": make_policy(keys.values())}}}
            candidate = ceremony.prepare(spec, paths)
            pin = candidate["chain_id"]
            approvals = []
            for path in paths:
                role = path.parent.name
                validator = wallet.load_wallet(path.parent / "wallets" / f"{role}.wallet.json", backend)
                approvals.append(ceremony.approve(candidate, pin, "validator", role, validator))
            target = root / "result"
            with self.assertRaisesRegex(ValueError, "funded owner"):
                ceremony.seal(candidate, pin, approvals, target)
            for alg, key in list(keys.items())[:2]:
                approvals.append(ceremony.approve(candidate, pin, "owner", "owner", {alg: key}))
            result = ceremony.seal(candidate, pin, approvals, target)
            self.assertEqual(result["supply_base_units"], "1234")
            self.assertEqual(result["approved_roles"], 5)
            self.assertEqual(set(p.name for p in target.iterdir()), {"genesis.json", "ceremony.json", "consents.json"})
            spec["native_asset"]["decimals"] = 4
            modified = ceremony.prepare(spec, paths)
            self.assertNotEqual(modified["chain_id"], pin)
            with self.assertRaisesRegex(ValueError, "approval does not match"):
                ceremony.seal(modified, modified["chain_id"], approvals, root / "changed")
