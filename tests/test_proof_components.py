"""Negative controls for component completeness, bounds and replay scope."""

from base64 import b64encode
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError
from qualification import proof_components as c


class ProofComponents(TestCase):
    def setUp(self):
        self.anchor = {"chain_id": "test-chain", "height": 4, "epoch": 2, "parent": "test-parent", "roster": "test-roster"}

    def signature(self, number):
        return {name: b64encode(bytes([number]) * width).decode("ascii")
                for name, width in zip(c.SUITES, c.WIDTHS, strict=True)}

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
