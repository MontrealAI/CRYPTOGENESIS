"""Valueless operator setup must refuse unsafe changes before touching the host."""
import importlib.util
import os
from pathlib import Path
import socket
from concurrent.futures import ThreadPoolExecutor
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch


@unittest.skipUnless(os.name == "posix", "Linux/POSIX operator tools")
class UbuntuOperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "deploy/install-ubuntu-testnet.py"
        spec = importlib.util.spec_from_file_location("testnet_installer", source)
        cls.installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.installer)

    def test_supervisor_waits_for_the_operator_loop_and_stops_pinging_on_a_stall(self):
        from qualification.service_supervision import poll_operator

        first_poll, stalled, release, stopping = Event(), Event(), Event(), Event()

        def poll():
            if first_poll.is_set():
                stalled.set()
                if not release.wait(3):
                    raise TimeoutError("test did not release the operator loop")
            first_poll.set()

        try:
            supervisor = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        except PermissionError:
            self.skipTest("Unix datagram sockets are restricted by the execution environment")
        with TemporaryDirectory() as root, supervisor:
            address = str(Path(root) / "notify.sock")
            supervisor.bind(address)
            supervisor.settimeout(2)
            env = {"NOTIFY_SOCKET": address, "WATCHDOG_PID": str(os.getpid()), "WATCHDOG_USEC": "100000"}
            with patch.dict(os.environ, env), ThreadPoolExecutor(max_workers=1) as worker:
                result = worker.submit(poll_operator, SimpleNamespace(poll=poll), stopping)
                try:
                    self.assertEqual(supervisor.recv(128), b"READY=1")
                    self.assertTrue(first_poll.is_set())
                    self.assertTrue(stalled.wait(2))
                    supervisor.settimeout(0.2)
                    with self.assertRaises(TimeoutError):
                        supervisor.recv(128)
                    release.set()
                    supervisor.settimeout(2)
                    self.assertEqual(supervisor.recv(128), b"WATCHDOG=1")
                finally:
                    stopping.set()
                    release.set()
                    result.result(timeout=3)

    def test_supervisor_readiness_and_watchdog_track_successful_polls(self):
        from qualification import service_supervision as supervision

        env = {"NOTIFY_SOCKET": "@notify", "WATCHDOG_PID": str(os.getpid()), "WATCHDOG_USEC": "400000"}
        stopping = Mock()
        stopping.wait.side_effect = (False, False, False, False, True)
        stopping.is_set.return_value = False
        peer = Mock()
        with patch.dict(os.environ, env), patch.object(supervision.socket, "socket") as channel:
            peer.poll.side_effect = (None, None, None, RuntimeError("operator loop failed"))
            with self.assertRaisesRegex(RuntimeError, "operator loop failed"):
                supervision.poll_operator(peer, stopping)
            self.assertEqual(channel.return_value.__enter__.return_value.sendto.call_args_list,
                             [call(b"READY=1", "\0notify"), call(b"WATCHDOG=1", "\0notify"),
                              call(b"WATCHDOG=1", "\0notify")])

    def test_adaptive_discovery_respects_the_watchdog_interval(self):
        from qualification import service_supervision as supervision

        env = {"NOTIFY_SOCKET": "@notify", "WATCHDOG_PID": str(os.getpid()), "WATCHDOG_USEC": "400000"}
        stopping = Mock()
        stopping.wait.side_effect = (False, False, True)
        stopping.is_set.return_value = False
        with patch.dict(os.environ, env), patch.object(supervision.socket, "socket"):
            supervision.poll_operator(Mock(), stopping, wait_interval=lambda: 0.64)
        self.assertEqual(stopping.wait.call_args_list, [call(0.04), call(0.2), call(0.2)])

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

    def test_validator_status_distinguishes_assignment_from_certified_participation(self):
        from cryptogenesis import ledger, validator_status, wallet
        from cryptogenesis.codec import digest
        from qualification.unified_rules import StandardNativeLedger
        from qualification.wallet_journey import SealingFixture
        from sovereign_compute.batch_campaign import material

        backend, roles, keys, genesis = material()
        fixture = SealingFixture(StandardNativeLedger(genesis, backend), roles, keys)
        body = fixture.ledger.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 1})
        signature = wallet.sign_message(backend, keys["sponsor-0"], ledger.tx_message(body))
        fixture.include(ledger.envelope(body, signature))
        seal = fixture.seals[0]
        voters = set(seal["native_block"]["certificate"])
        signed, unsigned = min(voters), min(set(roles) - voters)
        chain = fixture.ledger
        pin = {"chain_id": chain.chain_id, "block_id": chain.tip, "height": 1,
               "state_root": chain.state_commitment()}

        with TemporaryDirectory() as folder:
            root = Path(folder)
            public = root / "public"
            seals = public / "seals"
            seals.mkdir(parents=True)
            wallet.write_json(public / "genesis.json", genesis)
            wallet.write_json(seals / "00000001.json", seal)
            checkpoint = root / "checkpoint.json"
            wallet.write_json(checkpoint, pin)

            signed_report = validator_status.verify(public, checkpoint, signed, destination=root / "restore")
            self.assertEqual(signed_report["roster_status"], "assigned")
            self.assertEqual(signed_report["blocks_cosigned"], 1)
            self.assertEqual(signed_report["last_cosigned_height"], 1)
            self.assertTrue(signed_report["public_state_restored"])
            self.assertFalse(signed_report["live_connection_verified"])
            self.assertFalse(signed_report["real_value_rewards_active"])
            unsigned_report = validator_status.verify(public, checkpoint, unsigned)
            self.assertEqual(unsigned_report["roster_status"], "assigned")
            self.assertEqual(unsigned_report["blocks_cosigned"], 0)
            self.assertIsNone(unsigned_report["last_cosigned_height"])

            for wrong in ({"state_root": digest("other-state", 1)}, {"block_id": digest("other-tip", 1)}):
                wrong_checkpoint = root / f"wrong-{next(iter(wrong))}.json"
                wallet.write_json(wrong_checkpoint, {**pin, **wrong})
                destination = root / "refused"
                with self.subTest(wrong=wrong), self.assertRaises(ledger.LedgerError):
                    validator_status.verify(public, wrong_checkpoint, signed, destination=destination)
                self.assertFalse(destination.exists())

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

    def test_operator_readiness_checks_service_state_and_clock(self):
        from cryptogenesis.ledger import LedgerError
        from qualification import testnet_history_ops as ops

        def states(command, **_kwargs):
            if command[0] == "timedatectl":
                return CompletedProcess(command, 0, "yes\n")
            substate = "waiting" if command[-1].endswith(".timer") else "running"
            return CompletedProcess(command, 0, f"LoadState=loaded\nActiveState=active\nSubState={substate}\n")

        with patch.object(ops.subprocess, "run", side_effect=states) as run:
            self.assertEqual(ops.service_readiness("validator-1"), [
                "cryptogenesis-native-peer@validator-1.service",
                "sovereign-testnet-watch@validator-1.service",
                "sovereign-testnet-backup@validator-1.timer",
            ])
            with self.assertRaisesRegex(LedgerError, "invalid enrolled service role"):
                ops.service_readiness("--other")
            self.assertEqual(run.call_count, 4)
        with patch.object(ops.subprocess, "run", return_value=CompletedProcess([], 1, "")):
            with self.assertRaisesRegex(LedgerError, "unit is not ready"):
                ops.service_readiness("validator-1")
        with patch.object(ops.subprocess, "run", side_effect=lambda cmd, **kwargs:
                          CompletedProcess(cmd, 0, "no\n") if cmd[0] == "timedatectl" else states(cmd, **kwargs)):
            with self.assertRaisesRegex(LedgerError, "clock synchronization is unverified"):
                ops.service_readiness("validator-1")

    def test_operator_readiness_replays_observer_and_backup_at_independent_pin(self):
        from cryptogenesis import ledger, wallet
        from cryptogenesis.codec import digest
        from qualification import testnet_history_ops as ops
        from qualification.unified_rules import StandardNativeLedger
        from qualification.wallet_journey import SealingFixture
        from sovereign_compute.batch_campaign import material

        backend, roles, keys, genesis = material()
        initial = StandardNativeLedger(genesis, backend)
        fixture = SealingFixture(initial, roles, keys)
        for _ in range(2):
            body = fixture.ledger.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 1})
            signature = wallet.sign_message(backend, keys["sponsor-0"], ledger.tx_message(body))
            fixture.include(ledger.envelope(body, signature))
        pin = {"chain_id": initial.chain_id, "height": 1,
               "tip": ledger.block_id(fixture.seals[0]["native_block"]["body"])}
        poll = {**pin, "height": 2, "tip": fixture.ledger.tip, "observed_unix": 1000}

        with TemporaryDirectory() as folder, patch.object(ops.time, "time", return_value=1010), \
                patch.object(ops, "service_readiness", return_value=["enrolled units"]) as units:
            mirror = Path(folder) / "mirror"
            seals = mirror / "seals"
            seals.mkdir(parents=True)
            archive = Path(folder) / "backup"
            seal = seals / "00000001.json"
            ops.write(seal, fixture.seals[0])
            ops.write(seals / "00000002.json", fixture.seals[1])
            ops.backup(genesis, lambda height: fixture.seals[height - 1], pin, archive)
            health = mirror / "health.json"
            wallet.write_json(health, poll)

            def check():
                return ops.readiness(genesis, mirror, archive, pin, "validator-1", 30)

            report = check()
            self.assertEqual(report["verified_checkpoint"], pin)
            self.assertEqual(report["observer"]["height"], 2)
            self.assertEqual(report["observer_poll_age_seconds"], 10)
            self.assertTrue(report["backup_verified"])
            self.assertFalse(report["financial_authority"])
            units.assert_called_once_with("validator-1")

            for changed, message in (({"observed_unix": 979}, "poll is stale"),
                                     ({"observed_unix": 1011}, "from the future"),
                                     ({"chain_id": "foreign"}, "different chain"),
                                     ({"height": 0}, "invalid observer poll height at retained checkpoint")):
                with self.subTest(changed=changed):
                    wallet.write_json(health, {**poll, **changed}, replace=True)
                    with self.assertRaisesRegex(ledger.LedgerError, message):
                        check()
            wallet.write_json(health, poll, replace=True)
            with self.assertRaisesRegex(ledger.LedgerError, "does not extend the retained witness checkpoint"):
                ops.readiness(genesis, mirror, archive, {**pin, "tip": digest("wrong-pin", 1)}, "validator-1", 30)
            stored_seal = ops.snapshot(archive, pin) / "seals" / seal.name
            stored_seal.unlink()
            with self.assertRaisesRegex(wallet.WalletError, "cannot open a regular local JSON file"):
                check()
            ops.write(stored_seal, fixture.seals[0])
            (mirror / "conflict.json").symlink_to("unavailable-quarantine")
            with self.assertRaises(ops.Quarantined):
                check()
            units.assert_called_once_with("validator-1")
