"""Restart an isolated participant with a real 25-seat TEST round and retained proofs."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import codec, ledger, wallet
from qualification import versioned_seals
from qualification.distributed_peer import leader, signed_message
from qualification.live_admission import LiveRoutes
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, StandardCrypto, _Node
from qualification.unified_rules import StandardNativeLedger


def certified_round():
    """Round one carries the preceding quorum's timeout and prevote proof."""
    crypto = StandardCrypto()
    roles = tuple(f"validator-{i:02}" for i in range(25))
    governors = tuple(f"governor-{i}" for i in range(4))
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*roles, *governors, "alice", "bob")}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    def sign(name, message):
        return wallet.sign_message(crypto, keys[name], message)

    genesis = ledger.make_genesis(
        {"alice": {"balance": 1000, "policy": policy("alice")}, "bob": {"balance": 0, "policy": policy("bob")}},
        {name: policy(name) for name in roles}, "Expanded TEST peer recovery",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policy(name) for name in governors}, native_asset={"symbol": "TEST", "decimals": 0},
        validator_capacity=ledger.EXPANDED_TEST_PROFILE,
    )
    parent = StandardNativeLedger(genesis, crypto)
    intent = parent.transaction("transfer", "alice", {"to": "bob", "amount": 7})
    body = parent.prepare_block([ledger.envelope(intent, sign("alice", ledger.tx_message(intent)))])
    rules = LiveRoutes(parent, governed=True)
    proposal = rules.add(body)
    quorum = roles[:parent.quorum]

    def packet(name, kind, number, **fields):
        row = {"validator": name, "kind": kind, "round": number, **fields}
        return {**row, "signatures": sign(name, signed_message(rules, row))}

    def votes(kind, number):
        return {"round": number, "phase": kind, "proposal": proposal,
                "signatures": {name: packet(name, kind, number, proposal=proposal)["signatures"] for name in quorum}}

    seal = {
        "format": SUSTAINED_SEAL_FORMAT, "anchor": rules.anchor, "candidates": [body], "lock_observations": [],
        "proposal": packet(leader(roles, 1), "proposal", 1, proposal=proposal, prior=0),
        "timeouts": [[packet(name, "timeout", 0) for name in quorum]],
        "prior_prevotes": votes("prevote", 0), "prevotes": votes("prevote", 1), "precommits": votes("precommit", 1),
        "native_block": {"body": body, "certificate": {name: sign(name, parent.finality_message(body)) for name in quorum}},
    }
    return genesis, roles[0], keys[roles[0]], seal


class ExpandedPeerRecoveryTests(TestCase):
    def test_restart_replays_certified_expanded_round_with_native_store(self):
        genesis, role, keys, seal = certified_round()
        root = Path(self.enterContext(TemporaryDirectory()))
        wallet.save_wallet(root / role / "wallet-1.json", keys)
        with closing(_Node(role, root, genesis, StandardCrypto(), SimpleNamespace(), {})) as peer:
            self.assertEqual((peer.ledger.validator_count, peer.ledger.quorum), (25, 17))
            peer._install(seal, "peer-sync")
            tip = peer.ledger.tip
        directory = root / role / "seals"
        size = (directory / "00000001.json").stat().st_size
        self.assertGreater(size, codec.MAX_BYTES)
        self.assertLessEqual(size, ledger.EXPANDED_TEST_ROUND_BYTES)
        with self.assertRaises(wallet.WalletError):
            versioned_seals.read(directory, 1)
        # Exercise the full file budget including the newline. The content remains valid JSON.
        path = directory / "00000001.json"
        with path.open("ab") as stream:
            stream.write(b" " * (ledger.EXPANDED_TEST_ROUND_BYTES - size))
        with closing(_Node(role, root, genesis, StandardCrypto(), SimpleNamespace(), {})) as recovered:
            self.assertEqual(recovered.initial_height, 1)
            self.assertEqual((recovered.ledger.tip, recovered.store.ledger.tip), (tip, tip))
            self.assertEqual(recovered.ledger.state["accounts"]["bob"]["balance"], 7)
            self.assertEqual(recovered.sources, {"1": "peer-sync"})
        with path.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaises(wallet.WalletError):
            with closing(_Node(role, root, genesis, StandardCrypto(), SimpleNamespace(), {})):
                self.fail("expanded recovery accepted a file one byte beyond its budget")

    def test_compact_history_still_requires_the_matching_storage_era(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        record = {"source": "local-quorum", "seal": {"native_block": {"body": {
            "height": 1, "chain_id": codec.digest("fixture", "chain"), "parent_hash": codec.digest("fixture", "tip"),
        }}}}
        versioned_seals.write(directory, 1, record)
        self.assertEqual(versioned_seals.read(directory, 1, expected_compressed=True), (record, True))
        with self.assertRaisesRegex(ledger.LedgerError, "storage era"):
            versioned_seals.read(directory, 1, expected_compressed=False)
        wallet.write_json(directory / "00000001.json", record)
        with self.assertRaisesRegex(ledger.LedgerError, "storage era"):
            versioned_seals.read(directory, 1)
        expanded = SimpleNamespace(ledger=SimpleNamespace(round_envelope_budget=ledger.EXPANDED_TEST_ROUND_BYTES),
                                   _compact_storage=lambda: False)
        with self.assertRaisesRegex(ledger.LedgerError, "storage era"):
            _Node._read_recovery(expanded, directory, 1)
        wallet.write_json(directory / "00000002.json", record)
        with self.assertRaisesRegex(ledger.LedgerError, "admitted storage backend"):
            versioned_seals.read(directory, 2, expected_compressed=True)
        with self.assertRaisesRegex(ledger.LedgerError, "wire budget"):
            versioned_seals.decode(b"", codec.MAX_BYTES + 1, b"")
