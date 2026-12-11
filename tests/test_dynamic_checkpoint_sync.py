"""Exercise witnessed full-prefix sync with disposable native SOV test identities."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec, history, history_renewal, ledger, wallet
from qualification import checkpoint_sync as sync
from qualification.distributed_peer import signed_message
from qualification.unified_rules import Routes
from tests import test_dynamic_sov_roster


class DynamicCheckpointSyncTests(TestCase):
    NOW = 1_900_000_000

    @classmethod
    def setUpClass(cls):
        test_dynamic_sov_roster.DynamicSovRosterTests.setUpClass()

    def setUp(self):
        self.case = test_dynamic_sov_roster.DynamicSovRosterTests()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.case.change(self.case.add_scope(), incoming="entrant", payee="new-payee")
        self.root = self.case.fixture.root
        self.backend = self.case.fixture.crypto
        self.policy, self.keys = history_renewal._fixture_policy(self.case.chain.chain_id, 1,
                                                              ledger.PQ_ONLY_ALGORITHMS, self.backend)
        self.pin = history.policy_digest(self.policy)
        clock = patch.object(sync.time, "time", return_value=self.NOW)
        self.clock = clock.start()
        self.addCleanup(clock.stop)

    def witness(self, **overrides):
        head = sync.state_head(self.case.chain)
        statement = {**head, "schema": history.STATEMENT, "policy_digest": self.pin, "policy_version": 1,
                     "issued_at": self.NOW - 1, "valid_until": self.NOW + 20, **overrides}
        bundle = history.assemble([
            history._sign(name, keys, statement, self.policy, self.backend)
            for name, keys in list(self.keys.items())[:self.policy["witness_threshold"]]
        ])
        return bundle, history.retained_anchor(statement)

    def follower(self, anchor, name="follower", **options):
        return sync.Follower(self.root / name, self.case.genesis, self.case.chain.chain_id,
                             self.policy, self.pin, backend=self.backend, certified_checkpoint=anchor, **options)

    def read(self, height):
        return codec.loads(self.case.seals[height - 1])

    def test_snapshot_keeps_original_refusal_but_cli_replays_and_reopens(self):
        bundle, anchor = self.witness()
        chain = self.case.chain
        target = self.root / "published-pages"
        manifest = sync.publish(chain, target)
        with self.assertRaisesRegex(ledger.LedgerError, "snapshot state does not match the active native rules"):
            sync.restore_ledger(self.case.genesis, chain.chain_id, self.policy, self.pin, bundle, manifest,
                                lambda digest: wallet.read_json(target / "pages" / sync.page_name(digest)),
                                at_unix=self.NOW, backend=self.backend)
        for name, document in (("genesis", self.case.genesis), ("policy", self.policy),
                               ("anchor", anchor), ("bundle", bundle)):
            wallet.write_json(self.root / f"{name}.json", document)
        seals = self.root / "seals"
        seals.mkdir()
        for height, raw in enumerate(self.case.seals, 1):
            (seals / f"{height:08d}.json").write_bytes(raw + b"\n")
        arguments = ["sync", "--storage", str(self.root / "follower"), "--genesis", str(self.root / "genesis.json"),
                     "--chain-id", chain.chain_id, "--witness-policy", str(self.root / "policy.json"),
                     "--witness-pin", self.pin]
        pinned = [*arguments, "--certified-genesis", str(self.root / "anchor.json")]
        inputs = ["--bundle", str(self.root / "bundle.json"), "--seals", str(seals)]
        for command in ([*pinned, *inputs], [*pinned, *inputs], pinned):
            with redirect_stdout(StringIO()) as result:
                sync.main(command)
            self.assertEqual(codec.loads(result.getvalue()), sync.state_head(chain))
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
            sync.main(arguments)
        self.assertIn("trust configuration differs", error.getvalue())
        with self.follower(anchor, read_snapshot=True) as follower:
            self.assertEqual(chain.state, follower.ledger.state)
            with follower.certified_blocks() as blocks:
                self.assertEqual([block["body"]["height"] for block in blocks], [1, 2])
            tables = {name for name, in follower.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(tables, {"settings", "pages", "seals", "archive"})

    def test_failed_prefix_writes_roll_back_and_retained_marker_is_required(self):
        bundle, anchor = self.witness()
        with self.follower(anchor) as follower:
            with self.assertRaisesRegex(ledger.LedgerError, "current witnessed checkpoint"):
                follower.apply(self.read(1))

            def interrupted(height):
                if height == 2:
                    raise OSError("second seal unavailable")
                return self.read(height)

            with self.assertRaisesRegex(OSError, "second seal unavailable"):
                follower.bootstrap_certified(bundle, interrupted)
            self.assertEqual(follower.db.execute("SELECT count(*) FROM seals").fetchone(), (0,))
            self.assertIsNone(follower.db.execute("SELECT content FROM settings WHERE name='base'").fetchone())
            follower.bootstrap_certified(bundle, self.read)
            follower.db.execute("DELETE FROM settings WHERE name='base'")
        with self.assertRaisesRegex(ledger.LedgerError, "lack the certified Genesis witness"):
            self.follower(anchor)

    def test_current_pin_requires_correct_state_both_families_and_freshness(self):
        bundle, anchor = self.witness()
        other, other_anchor = self.witness(state_root=codec.digest("wrong-checkpoint-fixture", self.case.chain.tip))
        with self.follower(anchor) as follower:
            with self.assertRaisesRegex(ledger.LedgerError, "independently retained current checkpoint"):
                follower.bootstrap_certified(other, self.read)
            incomplete = {**bundle, "approvals": {name: {ledger.PQ_ONLY_ALGORITHMS[0]:
                                                         signatures[ledger.PQ_ONLY_ALGORITHMS[0]]}
                                                  for name, signatures in bundle["approvals"].items()}}
            with self.assertRaisesRegex(history.HistoryError, "family threshold"):
                follower.bootstrap_certified(incomplete, self.read)
            follower.bootstrap_certified(bundle, self.read)
        with self.follower(other_anchor, name="bad-state-claim") as follower:
            with self.assertRaisesRegex(ledger.LedgerError, "differs from the witnessed head"):
                follower.bootstrap_certified(other, self.read)
            self.assertEqual(follower.db.execute("SELECT count(*) FROM seals").fetchone(), (0,))
        self.clock.return_value = bundle["statement"]["valid_until"]
        with self.assertRaisesRegex(history.HistoryError, "expired"):
            self.follower(anchor)
        renewed, new_anchor = self.witness(issued_at=self.NOW + 19, valid_until=self.NOW + 40)
        with self.assertRaisesRegex(ledger.LedgerError, "trust configuration differs"):
            self.follower(new_anchor)
        with self.follower(new_anchor, name="current-replay") as follower:
            follower.bootstrap_certified(renewed, self.read)
            self.assertEqual(sync.state_head(follower.ledger), sync.state_head(self.case.chain))
            with self.assertRaisesRegex(ledger.LedgerError, "separate follower directory"):
                follower.renew(renewed)

    def test_rotated_key_refused_for_late_vote_and_replay_checks_retained_suffix(self):
        case = self.case
        role = "validator-0"
        replacement = "new-validator-0"
        rotate = case.scope({"kind": "rotate", "operator": role, "policy": case.policy(replacement, version=2)},
                            case.chain.state["validators"])
        case.change(rotate, incoming=replacement)
        bundle, anchor = self.witness()
        old_keys = case.keys[role]
        case.keys[role] = case.keys[replacement]
        payee = case.scope({"kind": "set_payee", "operator": role, "payee": "alternate-payee"},
                           case.chain.state["validators"])
        case.authorize(case.request(payee)["transaction"])

        with self.follower(anchor) as follower:
            follower.bootstrap_certified(bundle, self.read)
            self.assertEqual(follower.ledger.height, 4)
            valid = self.read(5)
            stale = self.read(5)
            routes = Routes(follower.ledger, stale["candidates"], prepared_timeouts=True)
            proof = stale["precommits"]
            self.assertIn(role, proof["signatures"])
            proof["signatures"][role] = wallet.sign_message(self.backend, old_keys, signed_message(routes, {
                "kind": "precommit", "validator": role, "round": proof["round"], "proposal": proof["proposal"],
            }))
            with self.assertRaisesRegex(ValueError, "signature|authentication"):
                follower.apply(stale)
            self.assertEqual(follower.ledger.height, 4)
            self.assertEqual(follower.apply(valid), sync.state_head(case.chain))
        with self.follower(anchor) as follower:
            self.assertEqual(follower.ledger.height, 5)
            follower.db.execute("UPDATE seals SET content=? WHERE height=5", (codec.canonical(stale),))
        with self.assertRaisesRegex(ValueError, "signature|authentication"):
            self.follower(anchor)
