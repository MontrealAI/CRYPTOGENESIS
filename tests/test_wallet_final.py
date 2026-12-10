"""Wallet and new-profile policy controls exercised with disposable production algorithms."""

from base64 import b64decode, b64encode
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cryptogenesis import backup, custody, extensions, history, ledger, ledger_adapter, wallet, wallet_update
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import CheckpointWalletHistory, WalletApplication, WalletHandler
from cryptogenesis.wallet_network import PROFILE, inspect_profile, profile_pin
from cryptogenesis.wallet_sdk import (TRANSFER_HANDOFF, Gateway, Vault, address, parse_display_amount,
                                      prepare_transfer_handoff, recipient, sign_with_device)
from qualification.checkpoint_sync import Follower, page_name, publish
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger, live_intents

from . import test_sovereign_completion as prior


class FinalWalletControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.CompletionTests.setUpClass()
        cls.fixture = prior.CompletionTests()
        cls.backend = cls.fixture.backend

    def test_native_display_units_round_trip_without_floating_point(self):
        self.assertEqual(parse_display_amount("9007199.254740993", 9), 9_007_199_254_740_993)
        self.assertEqual(parse_display_amount("0.000000000000000001", 18), 1)
        for value in ("0.0001", "1e2", "02.0", "1,0", "9223372036854775808"):
            with self.assertRaises(ValueError):
                parse_display_amount(value, 3)

    def test_wallet_disconnected_browser_closes_response_without_writing_again(self):
        for during, error in (("headers", BrokenPipeError), ("body", ConnectionResetError)):
            with self.subTest(during=during):
                response = SimpleNamespace(send_response=Mock(), send_header=Mock(), end_headers=Mock(),
                                           wfile=SimpleNamespace(write=Mock()))
                broken = response.end_headers if during == "headers" else response.wfile.write
                broken.side_effect = error
                WalletHandler._send(response, 200, b"{}", "application/json")
                self.assertTrue(response.close_connection)
                response.send_response.assert_called_once_with(200)
                broken.assert_called_once()
                if during == "headers":
                    response.wfile.write.assert_not_called()

    def test_wrong_fee_substituted_recipient_stale_request_and_invalid_signature(self):
        chain = self.fixture.chain()
        prepared = custody.prepare_request(chain, "transfer", "alice", {"to": "bob", "amount": 32})
        fingerprint = custody.inspect_request(chain, prepared)["request_id"]
        changed = deepcopy(prepared)
        changed["transaction"]["payload"]["to"] = "treasury"
        with self.assertRaisesRegex(ValueError, "approved commitment"):
            custody._resolve(chain, changed, fingerprint)
        changed = deepcopy(prepared)
        changed["transaction"]["payload"]["fee"] += 1
        with self.assertRaisesRegex(ValueError, "fee"):
            custody.inspect_request(chain, changed)
        updated = verify_certified(chain, self.fixture.seal(chain, self.fixture.transfer(chain)))
        with self.assertRaisesRegex(ValueError, "pinned archive head"):
            custody._resolve(updated, prepared, fingerprint)
        unsigned = self.fixture.transfer(chain)
        unsigned["signatures"]["ml-dsa-65"] = b64encode(bytes(3309)).decode("ascii")
        with self.assertRaisesRegex(ValueError, "signature"):
            chain.prepare_block([unsigned])

    def test_wallet_gateway_can_report_neither_finality_nor_another_id(self):
        chain = self.fixture.chain()
        view = SimpleNamespace(ledger=lambda: chain, receipt=lambda _: None)
        item = self.fixture.transfer(chain)
        identity = transaction_id(item)
        claimed = {"id": identity, "state": "certified", "admitted_height": 0, "included_height": 1,
                   "included_block": chain.chain_id}
        with TemporaryDirectory() as root:
            gateway = Gateway("https://localhost")
            application = WalletApplication(view, Vault(root, self.backend), gateway)
            with patch.object(gateway, "_request", return_value={**claimed, "id": "0" * 64}):
                sent = application.submit({"envelope": canonical(item).decode("ascii")})
                self.assertEqual(sent, {"id": identity, "delivery": "unknown"})
            self.assertEqual(application.local.pending(chain.chain_id, identity), item)
            with patch.object(gateway, "_request", return_value=claimed):
                self.assertIsNone(application.verify({"id": identity})["certificate"])
                self.assertEqual(application.retry({"id": identity})["gateway_report"], "certified")
            with self.assertRaisesRegex(ValueError, "different network"):
                recipient(address("0" * 96 + ":" + "1" * 96, "bob"), chain.chain_id)
            for source in ("https://example.local@attacker.local", " https://example.local", "http://example.local"):
                with self.assertRaises(ValueError):
                    Gateway(source)

    def test_receipt_lookup_does_not_follow_a_network_switch_in_another_window(self):
        chain = self.fixture.chain()
        identity = transaction_id(self.fixture.transfer(chain))
        lookup = {"id": identity, "chain_id": chain.chain_id}
        view = SimpleNamespace(chain_id=chain.chain_id, receipt=Mock(return_value=None))
        network = SimpleNamespace(describe=Mock(return_value={"chain_id": chain.chain_id}), gateway=None)
        with TemporaryDirectory() as root:
            app = WalletApplication(view, Vault(root, self.backend), network=network)
            self.assertIsNone(app.verify(lookup)["certificate"])
            network.describe.return_value = {"chain_id": chain.chain_id[::-1]}
            with self.assertRaisesRegex(ValueError, "selected network changed"):
                app.verify(lookup)
            with self.assertRaisesRegex(ValueError, "unexpected fields"):
                app.verify({**lookup, "extra": True})
            view.receipt.assert_called_once_with(identity)
            app.network = None
            self.assertIsNone(app.verify(lookup)["certificate"])
            with self.assertRaisesRegex(ValueError, "selected network changed"):
                app.verify({**lookup, "chain_id": None})

    def test_transfer_handoff_rebuilds_a_bounded_unsigned_request(self):
        chain = self.fixture.chain()
        fee = chain.genesis["native_fees"]["transfer"]
        proposal = {"schema": TRANSFER_HANDOFF, "chain_id": chain.chain_id, "actor": "alice",
                    "recipient": address(chain.chain_id, "bob"), "amount": "42", "fee": str(fee)}
        planned = prepare_transfer_handoff(chain, proposal, "alice")
        self.assertEqual(planned["review"]["transaction"]["payload"], {"to": "bob", "amount": 42, "fee": fee})
        for change in ({"actor": "bob"}, {"chain_id": chain.chain_id[::-1]}, {"fee": str(fee + 1)},
                       {"amount": 42}, {"signature": "untrusted"}, {"schema": "other"}):
            with self.assertRaises(ValueError):
                prepare_transfer_handoff(chain, {**proposal, **change}, "alice")

    def test_backup_check_authenticates_both_keys_without_writing_or_exposing_them(self):
        chain = self.fixture.chain()
        phrase = "disposable test-only wallet passphrase"
        keys = self.fixture.keys["alice"]
        encrypted = backup._seal(canonical(wallet.wallet_document(keys)), phrase)
        data = {"backup": canonical(encrypted).decode("ascii"), "password": b64encode(phrase.encode()).decode(),
                "account": "alice", "chain_id": chain.chain_id}
        tip = chain.tip
        with TemporaryDirectory() as directory:
            vault = Vault(Path(directory) / "vault", self.backend)
            app = WalletApplication(SimpleNamespace(ledger=lambda: chain), vault)
            self.assertEqual(vault.check_backup(encrypted, phrase),
                             {kind: key.public_key for kind, key in keys.items()})
            self.assertEqual(app.check_backup(data), {"status": "spending", "account": "alice",
                                                     "height": str(chain.height), "tip": tip})
            self.assertEqual(app.check_backup({**data, "account": "bob"})["status"], "mismatch")
            self.assertEqual(app.check_backup({**data, "account": None, "chain_id": None}), {"status": "local"})
            self.assertEqual(app.check_backup({**data, "chain_id": chain.chain_id[::-1]}), {"status": "unavailable"})
            changed = bytearray(b64decode(encrypted["ciphertext"]))
            changed[-1] ^= 1
            corrupted = {**encrypted, "ciphertext": b64encode(changed).decode("ascii")}
            for bad_input in ({"password": b64encode(b"incorrect backup passphrase").decode("ascii")},
                              {"backup": canonical(corrupted).decode("ascii")}):
                with self.assertRaisesRegex(ValueError, "backup authentication failed"):
                    app.check_backup({**data, **bad_input})
            self.assertEqual(vault.list(), [])
            self.assertEqual(chain.tip, tip)

    def test_independent_profile_and_renewal_preserve_certified_wallet_activity(self):
        chain = self.fixture.chain()
        seal = self.fixture.seal(chain, self.fixture.transfer(chain))
        first = verify_certified(chain, seal)
        second_seal = self.fixture.seal(first, self.fixture.transfer(first, 3))
        second = verify_certified(first, second_seal)
        policy, keys = self.fixture.witnesses(chain)
        pin = history.policy_digest(policy)
        profile = {"schema": PROFILE, "chain_id": chain.chain_id, "genesis": chain.genesis,
                   "witness_policy": policy, "witness_pin": pin, "minimum_height": 1}
        self.assertEqual(inspect_profile(profile, profile_pin(profile)), "research")
        with self.assertRaisesRegex(ValueError, "differs from the pin"):
            inspect_profile({**profile, "minimum_height": 2}, profile_pin(profile))
        now = int(time())
        with TemporaryDirectory() as root:
            snapshot, follower_store = Path(root) / "snapshot", Path(root) / "follower"
            manifest = publish(first, snapshot)
            with Follower(follower_store, chain.genesis, chain.chain_id, policy, pin) as follower:
                follower.bootstrap(self.fixture.witness_bundle(first, policy, keys, now - 2), manifest,
                    lambda value: wallet.read_json(snapshot / "pages" / page_name(value)), at_unix=now - 2)
                follower.apply(second_seal)
                with self.assertRaises(ValueError):
                    follower.renew(self.fixture.witness_bundle(first, policy, keys, now), at_unix=now)
                follower.renew(self.fixture.witness_bundle(second, policy, keys, now), at_unix=now)
            view = CheckpointWalletHistory(chain.genesis, chain.chain_id, follower_store, policy, pin)
            recent = view.activity("alice", None)
            self.assertEqual(recent["retained_from"], 2)
            self.assertEqual([(entry["amount"], entry["to"]) for entry in recent["entries"]], [("3", "bob")])
            self.assertEqual(view.ledger().tip, second.tip)

    def test_checkpoint_archive_accepts_only_exact_ancestry_and_commits_complete_pages(self):
        chain = self.fixture.chain()
        seal1 = self.fixture.seal(chain, self.fixture.transfer(chain, 2))
        first = verify_certified(chain, seal1)
        seal2 = self.fixture.seal(first, self.fixture.transfer(first, 3))
        second = verify_certified(first, seal2)
        bodies = {1: seal1["native_block"]["body"], 2: seal2["native_block"]["body"]}
        identity = transaction_id(bodies[1]["transactions"][0])
        policy, keys = self.fixture.witnesses(chain)
        pin, now = history.policy_digest(policy), int(time())
        with TemporaryDirectory() as root:
            snapshot, store = Path(root) / "snapshot", Path(root) / "follower"
            manifest = publish(second, snapshot)
            with Follower(store, chain.genesis, chain.chain_id, policy, pin) as follower:
                follower.bootstrap(self.fixture.witness_bundle(second, policy, keys, now), manifest,
                    lambda key: wallet.read_json(snapshot / "pages" / page_name(key)), at_unix=now)
                with self.assertRaisesRegex(ValueError, "checkpoint-linked commitment"):
                    follower.backfill(lambda height: bodies[2], limit=2)
                self.assertEqual(follower.archive_status(), (2, second.tip))
                self.assertEqual(follower.backfill(bodies.__getitem__, limit=1), 2)
            view = CheckpointWalletHistory(chain.genesis, chain.chain_id, store, policy, pin)
            self.assertIsNone(view.receipt(identity))
            self.assertEqual(view.activity("alice", None)["retained_from"], 2)
            with Follower(store, chain.genesis, chain.chain_id, policy, pin) as follower:
                self.assertEqual(follower.backfill(bodies.__getitem__, limit=1), 1)
                self.assertEqual(follower.archive_status(), (0, chain.chain_id))
                self.assertEqual(view.receipt(identity)["block_id"], first.tip)
                result = view.activity("alice", None)
                self.assertEqual(result["retained_from"], 1)
                self.assertEqual([entry["amount"] for entry in result["entries"]], ["3", "2"])
                follower.db.execute("UPDATE archive SET content=? WHERE height=1", (canonical(bodies[2]),))
                with self.assertRaisesRegex(ValueError, "checkpoint-linked commitment"):
                    view.receipt(identity)
            self.assertEqual(view.ledger().tip, second.tip)

    def test_batch_is_signed_genesis_opt_in_with_one_sender_per_slot(self):
        original = self.fixture.chain()
        chain = StandardNativeLedger({**original.genesis, "native_batch": {"max_transfers": 4, "collect_ms": 500}},
                                     self.backend)
        first = self.fixture.transfer(chain, 3)
        second = self.fixture.transfer(chain, 2)
        with self.assertRaisesRegex(ValueError, "distinct senders"):
            chain.prepare_block([first, second])
        with self.assertRaisesRegex(ValueError, "signed native batch policy"):
            live_intents(original, {"transactions": [first, second]}, standard=True, governed=True)
        with self.assertRaisesRegex(ValueError, "sustained rounds"):
            StandardNativeLedger({**chain.genesis, "round_protocol": ledger.NATIVE_ROUND_PROFILE}, self.backend)
        body = chain.transaction("rotate_governor", "governance", {"governor": "governor-0",
                                                                   "policy": self.fixture.policy("app")})
        with self.assertRaisesRegex(ValueError, "distinct senders"):
            chain.prepare_block([first, ledger.envelope(body)])

    def test_wallet_updates_reject_unapproved_packages_and_rollback(self):
        keys = {f"release-{index}": wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for index in range(3)}
        authority = {"schema": wallet_update.POLICY, "minimum_sequence": 1, "threshold": 3,
                     "signers": {name: {suite: key.public_key for suite, key in pairs.items()}
                                 for name, pairs in keys.items()}}
        pin = wallet_update.policy_pin(authority)
        now = int(time())
        with TemporaryDirectory() as root:
            data = b"disposable exact installation file"
            commit = "a" * 40
            package = Path(root) / f"SOVEREIGN-WALLET-{commit[:12]}.tar.gz"
            package.write_bytes(data)
            manifest = {"schema": wallet_update.RELEASE, "sequence": 3, "commit": commit, "issued_at": now,
                        "expires_at": now + 60, "filename": package.name, "size": len(data),
                        "sha256": sha256(data).hexdigest()}

            def approved(statement):
                return {"manifest": statement, "signatures": {
                    name: wallet.sign_message(self.backend, items, wallet_update.message(statement))
                    for name, items in keys.items()}}

            signed = approved(manifest)
            floor = wallet_update.verify(authority, pin, signed, package, now=now, backend=self.backend)
            with self.assertRaisesRegex(ValueError, "roll back"):
                wallet_update.verify(authority, pin, approved({**manifest, "sequence": 2}), package,
                                     now=now, retained=floor, backend=self.backend)
            with self.assertRaisesRegex(ValueError, "expired"):
                wallet_update.verify(authority, pin, signed, package, now=now + 60, backend=self.backend)
            insufficient = {**signed, "signatures": dict(list(signed["signatures"].items())[:2])}
            with self.assertRaisesRegex(ValueError, "quorum"):
                wallet_update.verify(authority, pin, insufficient, package, now=now, backend=self.backend)
            package.write_bytes(data[:-1] + b"X")
            with self.assertRaisesRegex(ValueError, "signed digest"):
                wallet_update.verify(authority, pin, signed, package, now=now, backend=self.backend)

            desktop_manifest = {**manifest, "filename": f"SOVEREIGN-WALLET-{commit[:12]}-macos-arm64.dmg"}
            desktop_signed = approved(desktop_manifest)
            first_package = Path(root) / desktop_manifest["filename"]
            first_package.write_bytes(data)
            policy_file, approval_file = Path(root) / "policy.json", Path(root) / "approval.json"
            wallet.write_json(policy_file, authority)
            wallet.write_json(approval_file, desktop_signed)
            args = ["--policy", str(policy_file), "--policy-pin", pin, "--approval", str(approval_file),
                    "--package", str(first_package), "--platform"]
            output = StringIO()
            files = set(Path(root).iterdir())
            with (patch.object(wallet_update, "time", return_value=now),
                  patch.object(wallet_update, "_response") as requested_first_install,
                  patch.object(wallet_update.DesktopUpdates, "_open_installer") as executed,
                  redirect_stdout(output)):
                wallet_update.main([*args, "macos-arm64"])
                receipt = loads(output.getvalue().encode())
                self.assertEqual((receipt["platform"], receipt["release"], receipt["sha256"]),
                                 ("macos-arm64", commit, sha256(data).hexdigest()))
                for arguments, error_text in (([*args, "macos-x64"], "different platform"),
                                              ([*args[:3], "0" * 96 + ":" + "0" * 96, *args[4:], "macos-arm64"],
                                               "differs from the trusted policy")):
                    errors = StringIO()
                    with redirect_stderr(errors), self.assertRaises(SystemExit) as refused:
                        wallet_update.main(arguments)
                    self.assertEqual(refused.exception.code, 2)
                    self.assertIn(error_text, errors.getvalue())
                requested_first_install.assert_not_called()
                executed.assert_not_called()
            self.assertEqual(set(Path(root).iterdir()), files)
            updates = wallet_update.DesktopUpdates(Path(root) / "desktop", authority, pin, "macos-arm64", installed=1)
            requested = []

            def response(url, hosts):
                requested.append(url)
                return BytesIO(canonical(desktop_signed)) if url.startswith(wallet_update._METADATA) else BytesIO(data)

            with patch.object(wallet_update, "_response", side_effect=response), patch.object(updates, "_open_installer") as open_package:
                first = updates.check({})["update"]
                self.assertEqual(first["sequence"], 3)
                with self.assertRaisesRegex(ValueError, "review"):
                    updates.install({"approval": "wrong approval"})
                open_package.assert_not_called()
                result = updates.install({"approval": first["approval"]})
                self.assertEqual(result["sequence"], 3)
                open_package.assert_called_once_with(updates.directory / desktop_manifest["filename"])
                self.assertEqual(wallet.read_json(updates.floor)["sequence"], 3)
                self.assertEqual(requested[-1], wallet_update._RELEASES
                                 + "sovereign-wallet-desktop-3/" + desktop_manifest["filename"])
                wrong_target = wallet_update.DesktopUpdates(Path(root) / "intel", authority, pin, "macos-x64", installed=1)
                with self.assertRaisesRegex(ValueError, "different platform"):
                    wrong_target.check({})

    def test_independent_update_mirror_preserves_quorum_exact_bytes_and_rollback(self):
        from urllib.error import URLError
        from urllib.parse import urlsplit

        keys = {f"release-{i}": wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for i in range(3)}
        policy = {"schema": wallet_update.POLICY, "minimum_sequence": 1, "threshold": 3,
                  "signers": {name: {suite: key.public_key for suite, key in pairs.items()}
                              for name, pairs in keys.items()}}
        chosen = "https://releases.example.org/sovereign/"
        second = "https://continuity.example.net/"
        package = b"exact verified TEST package"
        now = int(time())
        target = {"schema": wallet_update.RELEASE, "sequence": 3, "commit": "a" * 40,
                  "issued_at": now, "expires_at": now + 120, "filename": "SOVEREIGN-WALLET-aaaaaaaaaaaa-linux-amd64.deb",
                  "size": len(package), "sha256": sha256(package).hexdigest()}

        def signed(manifest):
            return {"manifest": manifest, "signatures": {
                name: wallet.sign_message(self.backend, pairs, wallet_update.message(manifest))
                for name, pairs in keys.items()}}

        genuine, stale = signed(target), signed({**target, "sequence": 2})
        payload, metadata = package[:-1] + b"X", genuine
        requests = []

        def respond(url, hosts):
            requests.append(url)
            host = urlsplit(url).hostname
            self.assertEqual(hosts, {host})
            if host == "raw.githubusercontent.com":
                raise URLError("official publisher transport unavailable")
            if url.endswith(".json"):
                return BytesIO(canonical(metadata))
            return BytesIO(payload)

        with TemporaryDirectory() as root:
            update = wallet_update.DesktopUpdates(Path(root) / "updates", policy, wallet_update.policy_pin(policy),
                                                  "linux-amd64", installed=1)
            with patch.object(wallet_update, "_response", side_effect=respond), patch.object(update, "_open_installer") as opened:
                with self.assertRaises(URLError):
                    update.check({})
                verified = update.check({"mirror": chosen.rstrip("/")})["update"]
                self.assertEqual(verified["mirror"], chosen)
                with self.assertRaisesRegex(ValueError, "review the current"):
                    update.install({"mirror": second, "approval": verified["approval"]})
                with self.assertRaisesRegex(ValueError, "signed digest"):
                    update.install({"mirror": chosen, "approval": verified["approval"]})
                self.assertFalse(update.floor.exists())
                opened.assert_not_called()
                payload = package
                verified = update.check({"mirror": second})["update"]
                update.install({"mirror": second, "approval": verified["approval"]})
                installer = update.directory / target["filename"]
                opened.assert_called_once_with(installer)
                self.assertEqual(installer.read_bytes(), package)
                self.assertEqual(requests[-1], second + "sovereign-wallet-desktop-3/" + target["filename"])
                metadata = stale
                with self.assertRaisesRegex(ValueError, "roll back"):
                    update.check({"mirror": chosen})
                metadata = {**genuine, "signatures": {}}
                with self.assertRaisesRegex(ValueError, "quorum"):
                    update.check({"mirror": second})
                request_count = len(requests)
                for bad in ("http://example.org/", "https://id@example.org/", "https://example.org/../",
                            "https://example.org:0/", "https://example.org/#x", "https://example.org/%2e%2e/"):
                    with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "HTTPS wallet mirror"):
                        update.check({"mirror": bad})
                self.assertEqual(len(requests), request_count)

    def test_named_extensions_cannot_get_wallet_permissions(self):
        chain = self.fixture.chain()
        name, capability = "agi-fleet", extensions.VERSION_TWO_LANES["agi-fleet"]
        registry = {"schema": extensions.REGISTRY, "version": 2, "chain_id": chain.chain_id,
                    "extensions": {name: {"capabilities": [capability], "policy": self.fixture.policy("app")}}}
        self.assertIn(name, extensions.validate_registry(chain, registry, extensions.registry_pin(registry)))
        registry["extensions"][name]["capabilities"].append("wallet-signing")
        with self.assertRaisesRegex(ValueError, "evidence scopes"):
            extensions.validate_registry(chain, registry, extensions.registry_pin(registry))
        registry["extensions"][name] = {"capabilities": [capability], "policy": self.fixture.policy("alice")}
        with self.assertRaises(ValueError):
            extensions.validate_registry(chain, registry, extensions.registry_pin(registry))

    def test_ledger_adapter_chunks_exact_transcripts_and_checks_returned_signatures(self):
        chain = self.fixture.chain()
        sender = self.fixture.keys["alice"]["ml-dsa-65"]
        request = custody.prepare_request(chain, "transfer", "alice", {"to": "bob", "amount": 19})
        approved = custody.inspect_request(chain, request)["request_id"]
        staged = bytearray()
        approval_stages = []
        binding = None
        signed = b""

        def device(apdu):
            nonlocal binding, signed
            prefix, command, upper, lower, length, *data = apdu
            position = upper * 256 + lower
            self.assertEqual((prefix, length), (0xE0, len(data)))
            data = bytes(data)
            result = b""
            if command == ledger_adapter.INFO:
                result = canonical({"schema": ledger_adapter.DEVICE_PROTOCOL, "device_review": True,
                                    "suites": [sender.algorithm]})
            elif command == ledger_adapter.BEGIN:
                staged.clear()
                binding = data
            elif command == ledger_adapter.WRITE:
                self.assertEqual(position * ledger_adapter.CHUNK, len(staged))
                staged.extend(data)
            elif command == ledger_adapter.APPROVE:
                self.assertEqual(binding, len(staged).to_bytes(4, "big") + sha256(staged).digest())
                document = loads(bytes(staged))
                self.assertEqual(document["transaction"], request["transaction"])
                exchange = document["transcript"]
                approval_stages.append(exchange["stage"])
                signed = b64decode(self.backend.sign(sender, b64decode(exchange["message_base64"])))
                result = len(signed).to_bytes(4, "big")
            elif command == ledger_adapter.READ:
                start = position * ledger_adapter.CHUNK
                result = signed[start:start + ledger_adapter.CHUNK]
            return result + b"\x90\x00"

        adapter = ledger_adapter.LedgerTranscriptAdapter(device)
        fragment = sign_with_device(chain, request, approved, sender.algorithm, "authorize", adapter)
        self.assertEqual(approval_stages, ["signature", "receipt"])
        self.assertEqual(fragment["request_id"], approved)
        with TemporaryDirectory() as root:
            application = WalletApplication(SimpleNamespace(ledger=lambda: chain), Vault(Path(root)/"vault"),
                                            device=lambda: nullcontext(adapter))
            result = application.sign_device({"request":canonical(request).decode("ascii"),"approval":approved,
                                              "algorithm":sender.algorithm,"purpose":"authorize"})
            self.assertEqual(loads(result["fragments"])[0]["request_id"], approved)
            self.assertEqual(approval_stages, ["signature", "receipt", "signature", "receipt"])
        with self.assertRaisesRegex(ValueError, "refused"):
            ledger_adapter.LedgerTranscriptAdapter(lambda _: b"\x69\x85")
