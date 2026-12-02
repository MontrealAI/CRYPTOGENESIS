from copy import deepcopy
from importlib.util import find_spec
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest
from qualification import public_commerce as stock
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, economic_delegation as mandates, economic_workflow as workflow
from sovereign_compute import mandate_resume, proof_bundle, service_order


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "Linux Wasmtime isolation required")
class MandateResume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crypto, seats, keys, genesis = stock.genesis_material()
        net = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
        jobs = ["ordered-first", "ordered-second"]
        spec, inputs = digest("recovery-test", jobs), digest("inputs", jobs)
        scope = {"kind": "hire", "jobs": jobs, "spec": spec, "input_commitment": inputs,
                 "service": "inspect", "providers": [stock.PROVIDER], "reviewer": stock.CHECKER,
                 "arbiter": stock.ARBITER, "until": 50}
        cls.identity = stock.grant(net, keys, stock.BUYER, stock.PROCUREMENT, "two-stages", scope,
                                   40, 120, 50, max_uses=2, stage_size=1, stage_limit=40)
        cls.heads = []
        for job in jobs:
            cls.heads.append((stock.pins(net.ledger), proof_bundle.create(net.ledger, [["grants", cls.identity]])))
            offer = {"schema": service_order.OFFER, "chain": net.ledger.chain_id, "provider": stock.PROVIDER,
                     "buyer": stock.BUYER, "job": job, "service": "inspect", "spec": spec,
                     "input_commitment": inputs, "amount": 10, "expires": 45}
            signatures = wallet.sign_message(crypto, keys[stock.PROVIDER], service_order.message("offer-v1", offer))
            stock.include(net, keys, mandates.act(net.ledger, stock.PROCUREMENT, cls.identity,
                                                  {"quote": {"offer": offer, "signatures": signatures}}))
        cls.pins = stock.pins(net.ledger)
        cls.proof = proof_bundle.create(net.ledger, [["grants", cls.identity]])
        cls.net = net
        cls.history = NativeHistory(genesis, net.ledger.chain_id, lambda height: net.seals[height-1], retain_blocks=False)
        cls.history.advance(net.ledger.height, net.ledger.tip)

    def resume(self, journal, *, reader=None, head=None, budget=1, after=0):
        pins, proof = head or (self.pins, self.proof)
        reads = []
        def tracked(height):
            reads.append(height)
            return reader(height) if reader else self.net.seals[height-1]
        result = mandate_resume.resume(journal, tracked, pins, self.identity, proof, max_blocks=budget, after=after)
        self.assertEqual(result["block_reads"], len(reads))
        self.assertLessEqual(len(reads), budget)
        return result

    def test_cold_restart_monotone_extension_and_warm_read(self):
        with TemporaryDirectory() as directory:
            for head in [self.heads[0], (self.pins, self.proof)]:
                reports = []
                for _ in range(2 * head[0]["height"] + 1):
                    with agent.Journal(directory, self.pins["chain_id"]) as journal:
                        reports.append(self.resume(journal, head=head))
                    if reports[-1]["status"] == "caught-up":
                        break
                self.assertEqual(reports[-1]["status"], "caught-up")
                self.assertTrue(all("progress" not in r and "stages" not in r for r in reports[:-1]))
            with agent.Journal(directory, self.pins["chain_id"]) as journal:
                warm = self.resume(journal, after=1)
                self.assertEqual(warm["block_reads"], 0)
                self.assertEqual([s["stage"] for s in warm["stages"]], [2])
                self.assertEqual(workflow.recover(journal, self.history, self.identity)["status"], "complete")
                self.assertEqual(warm["progress"]["uses"], 2)
                self.assertEqual(warm["progress"]["spent"], self.net.ledger.state["compute"]["grants"][self.identity]["spent"])
                self.assertEqual(journal.db.execute("SELECT COUNT(*) FROM mandate_links").fetchone()[0], 0)
                with self.assertRaisesRegex(ValueError, "rolls back"):
                    self.resume(journal, head=self.heads[0])

    def test_corrupt_archive_proof_and_out_of_range_budget_preserve_progress(self):
        with TemporaryDirectory() as directory, agent.Journal(directory, self.pins["chain_id"]) as journal:
            self.resume(journal)
            def corrupt(height):
                seal = deepcopy(self.net.seals[height-1])
                seal["native_block"]["body"]["parent_hash"] = self.pins["tip"]
                return seal
            with self.assertRaisesRegex(ValueError, "pinned ancestry"):
                self.resume(journal, reader=corrupt)
            with self.assertRaisesRegex(ValueError, "certified commitment"):
                bad = deepcopy(self.proof)
                bad["witnesses"][0]["page"][0][1]["limit"] = 999
                self.resume(journal, head=(self.pins, bad))
            for budget in (0, agent.LIMIT + 1, True):
                with self.assertRaises(ValueError):
                    self.resume(journal, budget=budget)
            while self.resume(journal, budget=2)["status"] != "caught-up":
                pass
            self.assertEqual(len(workflow.stages(journal, self.history, self.identity)), 2)

    def test_old_journal_rebuilds_from_certified_source_and_fences_conflicts(self):
        with TemporaryDirectory() as directory, agent.Journal(directory, self.pins["chain_id"]) as journal:
            workflow._tables(journal.db)
            data = {"height": 2, "tip": self.history.tip_at(2)}
            with journal.db:
                journal.db.execute("INSERT INTO economic_checkpoints VALUES (?,?)", (self.identity, canonical(data)))
            while self.resume(journal, budget=2)["status"] != "caught-up":
                pass
            self.assertEqual([s["uses"] for s in workflow.stages(journal, self.history, self.identity)], [1, 2])
            with journal.db:
                journal.db.execute("UPDATE economic_checkpoints SET data=?", (canonical({**data, "tip": self.pins["tip"]}),))
            with self.assertRaisesRegex(ValueError, "durable workflow checkpoint"):
                workflow.recover(journal, self.history, self.identity)

    def test_all_stage_receipts_for_a_structural_successor_batch(self):
        # The current native rules forbid batching these two authorizations by the same sender.
        # Model only how a future evaluator consuming an already authenticated batch records both closures.
        blocks = self.history.blocks
        record = self.net.ledger.state["compute"]["grants"][self.identity]
        chain_id = self.pins["chain_id"]
        cursor = workflow._initial(chain_id)
        workflow._advance_cursor(cursor, record, self.identity, chain_id, blocks[0], self.history.tip_at(1))
        body = deepcopy(blocks[1]["body"])
        body["transactions"].extend(blocks[2]["body"]["transactions"])
        with self.assertRaises(ValueError):
            self.net.ledger.validate_native_batch(body["transactions"])
        closures = workflow._advance_cursor(cursor, record, self.identity, chain_id,
                                             {"body": body}, ledger.block_id(body))
        self.assertEqual([s["uses"] for s in closures], [1, 2])
        self.assertEqual(len({s["tip"] for s in closures}), 1)
        self.assertEqual(closures[-1]["trail"], record["trail"])
