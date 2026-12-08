"""Negative controls for component completeness, bounds and replay scope."""

from base64 import b64encode
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical
from cryptogenesis import ledger, wallet
from cryptogenesis.ledger import LedgerError
from qualification.live_admission import LiveRoutes
from qualification import proof_components as c
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


class ProofComponents(TestCase):
    def setUp(self):
        self.anchor = {"chain_id": "test-chain", "height": 4, "epoch": 2, "parent": "test-parent", "roster": "test-roster"}

    def signature(self, number):
        return {name: b64encode(bytes([number]) * width).decode("ascii")
                for name, width in zip(c.SUITES, c.WIDTHS, strict=True)}

    def test_round_scope_matches_the_native_packet_verifier(self):
        crypto = StandardCrypto()

        def policy():
            return ledger.make_policy(wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS).values())

        genesis = ledger.make_genesis({"account": {"balance": 1000, "policy": policy()}},
            {f"seat-{i}": policy() for i in range(4)}, pq_only=True, native_rounds=True,
            sustained_rounds=True, validator_replacement=True,
            governors={f"governor-{i}": policy() for i in range(4)}, native_asset={"symbol": "TEST", "decimals": 0},
            validator_capacity=ledger.COMPONENT_TEST_PROFILE)
        parent = StandardNativeLedger(genesis, crypto)
        self.assertEqual(c.anchor(parent), LiveRoutes(parent, governed=True).anchor)

    def test_complete_components_preserve_exact_payload(self):
        pack = {"anchor": self.anchor, "votes": [self.signature(n) for n in range(33)]}
        pack["repeated"] = pack["votes"][0]
        pack["announced_policy"] = {suite: "public-key" for suite in c.SUITES}
        value = c.prepare(pack, "progress", self.anchor)
        self.assertEqual([part["pairs"] for part in value.manifest["parts"]], [16, 16, 1])
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            c.publish(directory, value)
            self.assertEqual(c.load(directory, "progress", self.anchor), pack)
            identities = list(value.pages)
            page = directory / "parts" / (identities[0] + ".bin")
            page.unlink()
            with self.assertRaises(FileNotFoundError):
                c.load(directory, "progress", self.anchor)
            page.write_bytes(bytes(len(value.pages[identities[0]])))
            with self.assertRaisesRegex(LedgerError, "corrupt"):
                c.load(directory, "progress", self.anchor)

    def test_manifest_refusals_precede_native_acceptance(self):
        pack = {"votes": [self.signature(n) for n in range(18)]}
        value = c.prepare(pack, "decision", self.anchor)
        raw = canonical(value.manifest)
        fetch = lambda identity, _: value.pages[identity]
        for scope, kind in (({**self.anchor, "chain_id": "other-chain"}, "decision"),
                            ({**self.anchor, "height": 5}, "decision"), (self.anchor, "seal")):
            with self.assertRaisesRegex(LedgerError, "different profile"):
                c.reconstruct(raw, fetch, kind, scope)

        def modified(change):
            manifest = deepcopy(value.manifest)
            del manifest["root"]
            change(manifest)
            return canonical({**manifest, "root": c.root(manifest)})

        for change in (lambda m: m["parts"].append(m["parts"][0]),
                       lambda m: m["parts"][0].update(pairs=c.PAGE_PAIRS + 1),
                       lambda m: m["references"].append(m["references"][0]),
                       lambda m: m["references"].pop()):
            with self.assertRaises(LedgerError):
                c.reconstruct(modified(change), fetch, "decision", self.anchor)

    def test_public_pool_reuses_physical_bytes_with_separate_manifests(self):
        pack = {"vote": self.signature(4)}
        evidence = c.prepare(pack, "seal", self.anchor)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("source", "replica"):
                c.publish(root / name, evidence, public_pool=root / "pool")
                self.assertEqual(c.load(root / name, "seal", self.anchor), pack)
            identity = evidence.manifest["parts"][0]["id"]
            left, right = (root / name / "parts" / (identity + ".bin") for name in ("source", "replica"))
            self.assertEqual(left.stat().st_ino, right.stat().st_ino)
