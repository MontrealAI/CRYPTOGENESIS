"""Fee credits and the strength of the history used to establish them."""

import tempfile
import unittest
from pathlib import Path

from cryptogenesis import archive, economics, ledger, sdk, state_pages, wallet
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute.batch_campaign import material


class MonetaryFeeTests(unittest.TestCase):
    def test_sponsored_payment_draft_isolates_overlapping_roles_and_failed_batch(self):
        backend, seats, keys, genesis = material()
        genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        genesis["native_batch"] = {"max_transfers": 2, "collect_ms": 100}
        genesis["validator_economics"] = {
            "share_bps": 5_000,
            "payees": dict(zip(seats, (f"reviewer-{i}" for i in range(len(seats))), strict=True)),
        }
        chain = StandardNativeLedger(genesis, backend)
        original = chain.state
        root = chain.state_commitment()
        fork = chain.fork()

        actor, payer = "reviewer-0", "sponsor-0"
        payload = sdk.transfer_payload(chain, payer, 7, fee_sponsor=payer)
        body = chain.transaction("transfer", actor, payload)
        packet = ledger.envelope(body, wallet.sign_message(backend, keys[actor], ledger.tx_message(body)),
            proof=wallet.sign_message(backend, keys[payer], ledger.fee_sponsor_message(body)))
        other = chain.transaction("transfer", "worker-0", {"to": "collector", "amount": 1})
        bad = ledger.envelope(other, wallet.sign_message(backend, keys[actor], ledger.tx_message(other)))
        with self.assertRaises(ledger.LedgerError):
            chain.prepare_block([packet, bad])
        self.assertEqual(chain.state, original)
        self.assertEqual(chain.state_commitment(), root)

        fixture = SealingFixture(chain, seats, keys)
        fixture.include(packet)
        settled = fixture.ledger
        accounts = settled.state["accounts"]
        self.assertEqual((accounts[actor]["balance"], accounts[actor]["nonce"]), (19_994, 1))
        self.assertEqual((accounts[payer]["balance"], accounts[payer]["nonce"]), (20_005, 1))
        self.assertEqual(accounts["collector"]["balance"], 1)
        self.assertEqual(settled.state_commitment(), state_pages.root(state_pages.index(settled.state)))
        self.assertEqual(fork.state, original)
        self.assertEqual(fork.state_commitment(), root)

    def test_sealed_interval_matches_archive_and_separate_account_deltas(self):
        backend, seats, keys, genesis = material()
        payees = [f"reviewer-{index}" for index in range(len(seats))]
        genesis["validator_economics"] = {"share_bps": 5_000, "payees": dict(zip(seats, payees, strict=True))}
        chain = StandardNativeLedger(genesis, backend)
        fixture = SealingFixture(chain, seats, keys)
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            seals = root / "seals"
            seals.mkdir()
            wallet.write_json(root / "genesis.json", genesis)
            for recipient in ("worker-0", "collector", "worker-1"):
                body = fixture.ledger.transaction("transfer", "sponsor-0", {"to": recipient, "amount": 7})
                signature = wallet.sign_message(backend, keys["sponsor-0"], ledger.tx_message(body))
                fixture.include(ledger.envelope(body, signature))
                wallet.write_json(seals / f"{fixture.ledger.height:08d}.json", fixture.seals[-1])
                if fixture.ledger.height == 1:
                    start = fixture.ledger.tip
                    opening = fixture.ledger.state["accounts"]
            closing = fixture.ledger.state["accounts"]
            archive.write_archive(root / "chain.jsonl", genesis, [item["native_block"] for item in fixture.seals])
            pins = {"chain_id": chain.chain_id, "start_tip": start, "end_tip": fixture.ledger.tip}
            old = economics.report(root / "chain.jsonl", **pins)
            native = economics.report(root / "genesis.json", seals=seals, expected_height=3, **pins)
            self.assertEqual(native.pop("finality_evidence"), "native-round-seals")
            self.assertEqual(old, native)
            self.assertEqual(native["certified_operations"]["transfer"], 2)
            self.assertEqual(native["fees_base_units"]["total"], str(2 * genesis["native_fees"]["transfer"]))
            self.assertEqual(native["collector"]["net_non_fee_flows_base_units"], "7")
            expected = {payee: closing[payee]["balance"] - opening[payee]["balance"] for payee in payees}
            expected["collector"] = closing["collector"]["balance"] - opening["collector"]["balance"] - 7
            self.assertEqual({k: int(v) for k, v in native["fee_credits_base_units"].items()}, expected)
            with self.assertRaises(ValueError):
                economics.report(root / "genesis.json", seals=seals, expected_height=2, **pins)
            # Preserve the native block while removing one vote from its round certificate.
            bad = fixture.seals[-1]
            bad["precommits"]["signatures"].pop(seats[0])
            (seals / "00000003.json").unlink()
            wallet.write_json(seals / "00000003.json", bad)
            with self.assertRaises(ValueError):
                economics.report(root / "genesis.json", seals=seals, expected_height=3, **pins)

    def test_collector_receipts_without_protocol_validator_payees(self):
        backend, seats, keys, genesis = material()
        self.assertNotIn("validator_economics", genesis)
        chain = StandardNativeLedger(genesis, backend)
        fixture = SealingFixture(chain, seats, keys)
        body = chain.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 7})
        signed = wallet.sign_message(backend, keys["sponsor-0"], ledger.tx_message(body))
        fixture.include(ledger.envelope(body, signed))
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "chain.jsonl"
            archive.write_archive(path, genesis, [fixture.seals[0]["native_block"]])
            result = economics.report(path, chain_id=chain.chain_id, start_tip=chain.tip,
                                      end_tip=fixture.ledger.tip, costs={"declared": 3})
        costs = result["declared_operator_costs"]
        self.assertEqual(costs["coverage_basis"], "collector fee receipts")
        self.assertEqual(costs["coverage_delta_base_units"], str(genesis["native_fees"]["transfer"] - 3))
        self.assertEqual(costs["validator_fee_credits_base_units"], "0")
        self.assertEqual(costs["validator_fee_credits_minus_declared_costs_base_units"], "-3")
