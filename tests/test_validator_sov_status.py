"""Exercise the operator entrypoint against locally witnessed sealed roster history."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
from time import time
import json
import sqlite3
import unittest

from cryptogenesis import history, history_renewal, ledger, validator_sov_status, validator_status, wallet
from tests import test_dynamic_sov_roster


class ValidatorSovStatusTests(unittest.TestCase):
    NOW = 1_900_000_000

    @classmethod
    def setUpClass(cls):
        test_dynamic_sov_roster.DynamicSovRosterTests.setUpClass()

    def setUp(self):
        self.fixture = test_dynamic_sov_roster.DynamicSovRosterTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.folder = self.fixture.fixture.root / "public-review"
        self.folder.mkdir()
        (self.folder / "seals").mkdir()
        wallet.write_json(self.folder / "genesis.json", self.fixture.genesis)
        chain = self.fixture.chain
        self.policy, self.keys = history_renewal._fixture_policy(
            chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.fixture.fixture.crypto,
        )
        self.pin = history.policy_digest(self.policy)
        wallet.write_json(self.folder / "current-witness-policy.json", self.policy)

    def witness(self, *, now=None):
        now = int(time()) if now is None else now
        chain = self.fixture.chain
        for number, seal in enumerate(self.fixture.seals, 1):
            path = self.folder / "seals" / f"{number:08d}.json"
            if not path.exists():
                path.write_bytes(seal + b"\n")
        statement = {
            "schema": history.STATEMENT, "chain_id": chain.chain_id, "policy_digest": self.pin,
            "policy_version": 1, "height": chain.height, "block_id": chain.tip,
            "state_root": chain.state_commitment(), "issued_at": now - 1, "valid_until": now + 180,
        }
        bundle = history.assemble([
            history._sign(name, keys, statement, self.policy, self.fixture.fixture.crypto)
            for name, keys in list(self.keys.items())[:self.policy["witness_threshold"]]
        ])
        path = self.folder / "current-checkpoint.json"
        wallet.write_json(path, bundle, replace=path.exists())
        return bundle

    def add(self):
        self.fixture.change(self.fixture.add_scope(), incoming="entrant", payee="new-payee")

    def attest(self, role, action="join", **options):
        return validator_sov_status.verify(
            self.folder, self.fixture.chain.chain_id, self.pin, role, action=action,
            clock=lambda: self.NOW, **options,
        )

    def test_join_retire_replace_and_keyless_recovery(self):
        self.add()
        earlier = self.witness(now=self.NOW)
        joined = self.attest("entrant")
        self.assertEqual((joined["status"], joined["roster_status"]), ("action_needed", "assigned"))
        self.assertEqual(joined["transition"]["kind"], "add")
        self.assertIsNone(joined["last_cosigned_height"])
        self.assertFalse(joined["production_voting_authorized"])
        self.assertFalse(joined["physical_signer_verified"])
        self.assertFalse(joined["live_transport_verified"])
        continuity = joined["signature_continuity"]
        self.assertEqual(continuity["scope"], "modeled-family-loss-at-witnessed-checkpoint")
        self.assertFalse(continuity["owner_backup_verified"])
        self.assertFalse(continuity["operator_pause_verified"])
        self.assertFalse(continuity["qualified_recovery_verified"])
        self.assertEqual(set(continuity["scenarios"]), set(ledger.PQ_ONLY_ALGORITHMS))
        for scenario in continuity["scenarios"].values():
            self.assertEqual((scenario["eligible_validators"], scenario["validator_quorum"]), (0, 4))
            self.assertEqual((scenario["eligible_governors"], scenario["governor_quorum"]), (0, 3))
            self.assertTrue(scenario["safe_halt_required"])
        self.assertEqual(self.attest("unenrolled")["status"], "pending")

        def remaining(departing):
            return [name for name in self.fixture.chain.state["validators"] if name != departing]

        scope = self.fixture.scope({"kind": "retire", "operator": "validator-3"}, remaining("validator-3"))
        self.fixture.change(scope)
        self.witness(now=self.NOW + 1)
        retired = self.attest("validator-3", action="retire", previous=joined["checkpoint"])
        self.assertEqual((retired["status"], retired["roster_status"]), ("action_needed", "retired"))
        self.assertEqual(retired["transition"]["kind"], "retire")
        self.assertEqual(retired["transition"]["block"], retired["checkpoint"]["block_id"])
        wallet.write_json(self.folder / "current-checkpoint.json", earlier, replace=True)
        with self.assertRaisesRegex(history.HistoryError, "rolls back"):
            self.attest("entrant", previous=retired["checkpoint"])

        change = {"kind": "replace", "operator": "validator-2", "incoming": "successor",
                  "policy": self.fixture.policy("successor"), "payee": "alternate-payee"}
        scope = self.fixture.scope(change, [*remaining("validator-2"), "successor"])
        self.fixture.change(scope, incoming="successor", payee="alternate-payee")
        self.witness(now=self.NOW + 1)
        outgoing = self.attest("validator-2", action="replace", previous=retired["checkpoint"])
        self.assertEqual(outgoing["transition"]["kind"], "replacement_out")
        self.assertIsNone(self.attest("validator-2", action="retire")["transition"])
        incoming = self.attest("successor", action="replace")
        self.assertEqual(incoming["transition"]["kind"], "replacement_in")
        self.assertEqual(incoming["checkpoint"]["chain_id"], joined["checkpoint"]["chain_id"])
        self.assertFalse(incoming["production_voting_authorized"])

        destination = self.folder.parent / "recovered-observer"
        recovery = self.attest("successor", action="recover", destination=destination)
        self.assertTrue(recovery["public_state_restored"])
        self.assertFalse(recovery["production_voting_authorized"])
        with closing(sqlite3.connect(destination / "ledger.sqlite3")) as database:
            self.assertEqual(database.execute("SELECT count(*) FROM votes").fetchone()[0], 0)
            self.assertIsNone(database.execute("SELECT value FROM metadata WHERE key='validator'").fetchone())
        with self.assertRaisesRegex(ledger.LedgerError, "new observer destination"):
            self.attest("successor", action="recover", destination=destination)

    def test_refuses_test_wrong_pin_expired_and_unverified_archive(self):
        self.add()
        self.witness(now=self.NOW)
        chain_id = self.fixture.chain.chain_id
        with self.assertRaisesRegex(history.HistoryError, "independently trusted digest"):
            validator_sov_status.verify(self.folder, chain_id, "0" * 96 + ":" + "0" * 96,
                                        "entrant", clock=lambda: self.NOW)
        with self.assertRaisesRegex(history.HistoryError, "expired"):
            validator_sov_status.verify(self.folder, chain_id, self.pin, "entrant", clock=lambda: self.NOW + 200)
        with self.assertRaisesRegex(ledger.LedgerError, "outside the public evidence"):
            self.attest("entrant", action="recover", destination=self.folder / "untrusted-destination")
        (self.folder / "seals/00000002.json").unlink()
        destination = self.folder.parent / "observer"
        with self.assertRaisesRegex(wallet.WalletError, "cannot open"):
            self.attest("entrant", action="recover", destination=destination)
        self.assertFalse(destination.exists())
        genesis_path = self.folder / "genesis.json"
        genesis = self.fixture.genesis.copy()
        genesis["native_asset"] = {"symbol": "TEST", "decimals": 0}
        wallet.write_json(genesis_path, genesis, replace=True)
        with self.assertRaisesRegex(ledger.LedgerError, "distinct dynamic native SOV profile"):
            self.attest("entrant")

    def test_cli_reports_only_public_verified_evidence(self):
        self.add()
        self.witness()
        output = StringIO()
        arguments = ["--dynamic-sov", "--evidence", str(self.folder), "--role", "entrant",
                     "--chain-id", self.fixture.chain.chain_id, "--witness-pin", self.pin, "--action", "join"]
        with redirect_stdout(output):
            validator_status.main(arguments)
        report = json.loads(output.getvalue())
        self.assertEqual((report["scope"], report["transition"]["kind"]), ("witnessed-roster-readback", "add"))
        self.assertFalse(report["production_voting_authorized"])
        self.assertNotIn("private", output.getvalue())
        null_anchor = self.folder.parent / "null-anchor.json"
        wallet.write_json(null_anchor, None)
        with redirect_stderr(StringIO()) as error:
            with self.assertRaises(SystemExit) as rejected:
                validator_status.main(arguments + ["--previous", str(null_anchor)])
        self.assertEqual(rejected.exception.code, 2)
        self.assertIn("checkpoint object", error.getvalue())

    def test_policy_staging_and_cancellation_are_not_role_events(self):
        from cryptogenesis import validator_sov_status

        for change in ({"kind": "stage_policy", "policy": {}, "effective_height": 6, "effective_epoch": 1},
                       {"kind": "cancel_policy", "version": 2, "effective_epoch": 1}):
            with self.subTest(kind=change["kind"]):
                self.assertIsNone(validator_sov_status._role_change(change, "entrant"))
