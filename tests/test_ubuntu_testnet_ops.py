"""Valueless operator setup must refuse unsafe changes before touching the host."""
import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.name == "posix", "Linux/POSIX operator tools")
class UbuntuOperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "deploy/install-ubuntu-testnet.py"
        spec = importlib.util.spec_from_file_location("testnet_installer", source)
        cls.installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.installer)

    def test_public_files_are_idempotent_and_preserve_conflicting_content(self):
        ops = self.installer
        with TemporaryDirectory() as root:
            root = Path(root)
            path = ops.same_or_new(root, "etc/testnet/genesis.json", b"reviewed")
            ops.install_public(path, b"reviewed")
            inode = path.stat().st_ino
            ops.install_public(ops.same_or_new(root, "etc/testnet/genesis.json", b"reviewed"), b"reviewed")
            self.assertEqual(path.stat().st_ino, inode)
            with self.assertRaisesRegex(ValueError, "existing installation differs"):
                ops.same_or_new(root, "etc/testnet/genesis.json", b"other")
            self.assertEqual(path.read_bytes(), b"reviewed")
            (root / "substitute").symlink_to(path.parent)
            with self.assertRaisesRegex(ValueError, "symbolic"):
                ops.same_or_new(root, "substitute/genesis.json", b"other")

    def test_archive_rejects_lower_or_conflicting_independent_head_before_issuing_a_snapshot(self):
        from cryptogenesis.ledger import LedgerError
        from qualification import testnet_history_ops as ops

        with TemporaryDirectory() as folder:
            root = Path(folder)
            pin = {"chain_id": "independent-chain", "height": 5, "tip": "independent-tip"}
            target = ops.snapshot(root, pin)
            target.mkdir()
            ops.write(target / "checkpoint.json", pin)
            for changed in ({"height": 4}, {"chain_id": "foreign"}, {"tip": "fork"}):
                other = {**pin, **changed}
                with self.subTest(changed=changed), self.assertRaises(LedgerError):
                    ops.backup({}, lambda n: self.fail("must refuse the wrong floor first"), other, root)
            self.assertEqual([p.name for p in root.glob("height-*")], [target.name])
            self.assertEqual(ops.load_pin(target / "checkpoint.json"), pin)
            with self.assertRaisesRegex(LedgerError, "valueless"):
                ops.native({"financial_authority": {}}, pin, None)

    def test_dynamic_user_backup_uses_its_real_state_directory_and_refuses_aliases(self):
        from configparser import ConfigParser
        from shlex import split
        from cryptogenesis.ledger import LedgerError
        from qualification import testnet_history_ops as ops
        from qualification.unified_rules import StandardNativeLedger
        from sovereign_compute.batch_campaign import material

        template = Path(__file__).resolve().parents[1] / "deploy/sovereign-testnet-backup@.service.in"
        unit = ConfigParser(interpolation=None)
        unit.read_string(template.read_text().replace("%i", "validator-1"))
        service = unit["Service"]
        self.assertTrue(service.getboolean("DynamicUser"))
        command = split(service["ExecStart"])
        archive = Path(command[command.index("--archive-root") + 1])
        state = service["StateDirectory"]
        self.assertEqual(archive, Path("/var/lib/private") / state)
        backend, _, _, genesis = material()
        chain = StandardNativeLedger(genesis, backend)
        pin = {"chain_id": chain.chain_id, "height": 0, "tip": chain.tip}

        def no_seals(height):
            self.fail(f"genesis has no certificate at height {height}")

        with TemporaryDirectory() as folder:
            root = Path(folder)
            real = root / archive.relative_to("/")
            real.mkdir(parents=True)
            alias = root / "var/lib" / state
            alias.symlink_to(Path("private") / state)
            snapshot = ops.backup(genesis, no_seals, pin, real)
            self.assertEqual(ops.backup(genesis, no_seals, pin, real), snapshot)
            self.assertEqual(ops.load_pin(snapshot / "checkpoint.json"), pin)
            with self.assertRaisesRegex(LedgerError, "choose a real backup directory"):
                ops.backup(genesis, no_seals, pin, alias)

    def test_keyless_restore_streams_and_rejects_a_wrong_terminal_pin(self):
        from cryptogenesis import ledger, wallet
        from cryptogenesis.codec import digest
        from cryptogenesis.node import Store
        from qualification import native_history
        from qualification.unified_rules import StandardNativeLedger
        from qualification.wallet_journey import SealingFixture
        from sovereign_compute.batch_campaign import material

        backend, roles, keys, genesis = material()
        original = StandardNativeLedger(genesis, backend)
        fixture = SealingFixture(original, roles, keys)
        actor = "sponsor-0"
        for _ in range(3):
            body = fixture.ledger.transaction("transfer", actor, {"to": "worker-0", "amount": 1})
            signature = wallet.sign_message(backend, keys[actor], ledger.tx_message(body))
            fixture.include(ledger.envelope(body, signature))

        events = []

        def read(height):
            events.append(("read", height))
            return fixture.seals[height - 1]

        class RecordingStore(Store):
            def commit(self, block):
                events.append(("write", block["body"]["height"]))
                return super().commit(block)

        observer = native_history.NativeHistory(genesis, original.chain_id, read, retain_blocks=False)
        with TemporaryDirectory() as folder, patch.object(native_history, "Store", RecordingStore):
            dest = Path(folder) / "observer"
            with self.assertRaisesRegex(ledger.LedgerError, "required terminal commitment"):
                native_history.restore(observer, 3, digest("other-head", 3), dest)
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(folder).iterdir()), [])
            self.assertEqual((observer.ledger.height, len(observer.blocks)), (0, 0))
            expected = [(action, height) for height in range(1, 4) for action in ("read", "write")]
            self.assertEqual(events, expected)

            events.clear()
            native_history.restore(observer, 3, fixture.ledger.tip, dest)
            self.assertEqual(events, expected)
            with_store = Store(dest, genesis, crypto=backend)
            try:
                self.assertIsNone(with_store.validator)
                self.assertEqual(with_store.ledger.state, fixture.ledger.state)
            finally:
                with_store.close()
            self.assertEqual((observer.ledger.tip, len(observer.blocks)), (fixture.ledger.tip, 3))

            self.addCleanup(observer.close)
            self.assertEqual(observer.tip_at(1), ledger.block_id(fixture.seals[0]["native_block"]["body"]))
            self.assertEqual(observer.blocks[-1], fixture.seals[-1]["native_block"])
            # A matching body alone cannot authenticate a re-read of its certificate.
            from copy import deepcopy
            altered = deepcopy(fixture.seals[0])
            altered["native_block"]["certificate"] = {}
            with patch.object(observer.blocks, "fetch", return_value=altered):
                with self.assertRaisesRegex(ledger.LedgerError, "changed after verification"):
                    observer.blocks[0]

            # Refusal leaves the previously accepted prefix readable and callbacks untouched.
            compact = native_history.NativeHistory(genesis, original.chain_id, read, retain_blocks=False)
            self.addCleanup(compact.close)
            first = observer.tip_at(1)
            compact.advance(1, first)
            applied = []
            wrong = {"chain_id": original.chain_id, "height": 2, "block_id": first}
            with self.assertRaisesRegex(ledger.LedgerError, "witness checkpoint"):
                compact.advance(3, fixture.ledger.tip, checkpoint=wrong, apply=applied.append)
            self.assertEqual((compact.tip_at(1), len(compact.blocks), applied), (first, 1, []))
            with self.assertRaisesRegex(RuntimeError, "consumer interrupted"):
                def interrupt(_block):
                    raise RuntimeError("consumer interrupted")
                compact.advance(3, fixture.ledger.tip, apply=interrupt)
            self.assertEqual((compact.ledger.tip, len(compact.blocks)), (first, 1))
            correct = dict(wrong, block_id=observer.tip_at(2))
            compact.advance(3, fixture.ledger.tip, checkpoint=correct, apply=applied.append)
            self.assertEqual(applied, [s["native_block"] for s in fixture.seals[1:]])
            self.assertEqual(list(compact.blocks), [s["native_block"] for s in fixture.seals])

    def test_compact_tip_index_has_fixed_disk_cost_per_certified_position(self):
        from cryptogenesis.codec import digest
        from qualification.native_history import _SealedPrefix

        # Isolate the historical index from ledger state and signature verification.
        tip = digest("index-storage-profile", 0)
        block = {"certificate": {}, "body": {}}
        prefix = _SealedPrefix(lambda height: {"native_block": block}, tip)
        self.addCleanup(prefix.close)
        for offset in range(8192):
            prefix.stage(offset, tip, block)
        prefix.file.flush()
        prefix.count = 8192
        self.assertEqual(os.fstat(prefix.file.fileno()).st_size, len(tip) * 2 * len(prefix))
        for position in (0, 4096, 8191):
            self.assertEqual(prefix.tip(position), tip)
