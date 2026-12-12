"""Offline checks for the W1 Ethereum reader. No peer or chain is contacted."""
import unittest

from web3 import Web3

from research.workload184 import equiv, plan, repro_eth


class EthereumReadback(unittest.TestCase):
    def test_independent_static_encoding_matches_sender_for_all_seeds(self):
        c = Web3().eth.contract(abi=equiv.artifact()["abi"])
        for seed in plan.SEEDS:
            for row in plan.schedule(seed)[-2:]:
                calls = repro_eth.calls(row, {"escrow": "escrow"})
                sent = equiv.steps(c, row["id"], row["amount"], row["spec"], row["evidence"],
                                   row["verdict"], row["kind"] == "refund")
                self.assertEqual([(actor, amount, data) for actor, _, amount, data, _ in calls],
                                 [(plan.ROLES[i], value, fn._encode_transaction_data()) for i, _, fn, value in sent])

    def test_optimistic_or_inconsistent_beacon_receipts_refused(self):
        reader = repro_eth.Reader({})
        reader.final = 44
        cp = dict(root="0x"+"1"*64, epoch=2, slot=64, height=44, execution_hash="h",
                  state_root="s", receipts_root="r")
        payload = dict(block_hash="h", block_number="44", state_root="s", receipts_root="r")
        block = dict(finalized=True, execution_optimistic=False, version="fulu",
                     data=dict(message=dict(slot="64", body=dict(execution_payload=payload))))
        reader.results = {'["eth_getBlockByNumber","0x2c",false]':
                          dict(number="0x2c", hash="h", stateRoot="s", receiptsRoot="r")}
        key = '["beacon","v2/beacon/blocks/' + cp["root"] + '"]'
        reader.results[key] = block
        reader.checkpoint(cp)
        for changes in (dict(finalized=False), dict(execution_optimistic=True), dict(version="other")):
            reader.results[key] = {**block, **changes}
            with self.assertRaises(ValueError):
                reader.checkpoint(cp)
        reader.results[key] = block
        for field in ("state_root", "execution_hash", "receipts_root"):
            with self.assertRaises(ValueError):
                reader.checkpoint({**cp, field:"other"})

    def test_rejects_reverted_foreign_and_duplicate_transfers(self):
        payer, recipient = "0x"+"1"*40, "0x"+"2"*40
        txid = "0x"+"3"*64
        base = dict(blockNumber="0x1", transactionIndex="0x0", blockHash="h")
        tx = dict(base, chainId=hex(184184), hash=txid, value="0x7", to=recipient, input="0x")
        tx["from"] = payer
        rec = dict(base, status="0x1", transactionHash=txid, gasUsed=hex(21000), effectiveGasPrice="0x2")
        reader = repro_eth.Reader({
            '["eth_getBlockByNumber","0x1",false]': dict(number="0x1", hash="h", transactions=[txid]),
            '["eth_getTransactionByHash","'+txid+'"]': tx, '["eth_getTransactionReceipt","'+txid+'"]': rec})
        args = (txid, 1, payer, recipient, 7, "0x")
        reader.seen = set()
        self.assertEqual(reader.check_tx(*args), (0, 42000, 21000))
        with self.assertRaises(ValueError):
            reader.check_tx(*args)
        for row, field, altered in ((tx, "chainId", "0x1"), (rec, "status", "0x0"),
                                    (tx, "value", "0x8"), (rec, "blockHash", "fork")):
            saved, row[field] = row[field], altered
            reader.seen = set()
            with self.assertRaises(ValueError):
                reader.check_tx(*args)
            row[field] = saved


if __name__ == "__main__":
    unittest.main()
