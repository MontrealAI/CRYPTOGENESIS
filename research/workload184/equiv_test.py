"""Differential application tests. No networking or consensus claims."""
import unittest

from eth_tester import EthereumTester, PyEVMBackend
from eth_tester.exceptions import TransactionFailed
from web3 import EthereumTesterProvider, Web3

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError
from sovereign_compute import native_jobs
from research.workload184.equiv import (
    ROLES, contract, deployment, job_id, readback, steps, verify_balances, words,
)


def example(job, refund):
    spec = digest("test-spec", [job, "square", 17])
    evidence = digest("test-result", [spec, 17**2])
    verdict = digest("test-review", [evidence, True])
    return (job, 37 if refund else 53, spec, None if refund else evidence, None if refund else verdict, refund)


class Equivalence(unittest.TestCase):
    def setUp(self):
        # Exercise actual compiled bytecode on an in-memory chain with the same
        # private chain ID. eth-tester's block tags have no consensus significance.
        backend = PyEVMBackend()
        backend.chain.chain_id = 184184
        provider = EthereumTesterProvider(EthereumTester(backend))
        provider.api_endpoints = {**provider.api_endpoints, "eth": {
            **provider.api_endpoints["eth"], "chainId": lambda *_: 184184,
        }}
        self.w = Web3(provider)
        self.a = self.w.eth.accounts
        deploy = deployment(self.w, self.a).transact({"from": self.a[0]})
        receipt = self.w.eth.get_transaction_receipt(deploy)
        self.opening = receipt.blockNumber
        self.c = contract(self.w, receipt.contractAddress)
        self.state = {"accounts": {k: {"balance": 1000} for k in ROLES}, "compute": {"jobs": {}}}

    def apply(self, data, action, role):
        job, amount, spec, evidence, verdict, refund = data
        terms = {"job": job}
        if action == "job_commission":
            terms.update(worker="worker", reviewer="reviewer", arbiter="arbiter",
                         amount=amount, expires=10000, spec=spec)
        if action in ("job_submit", "job_review", "job_accept"):
            terms.update(spec=spec, evidence=evidence)
        if action in ("job_review", "job_accept"):
            terms.update(verdict=verdict)
        if action == "job_review":
            terms["approve"] = True

        def credit(actor, value):
            self.state["accounts"][actor]["balance"] += value

        native_jobs.apply(self.state, ROLES[role], action, terms, self.w.eth.block_number, credit)

    def send(self, data):
        receipts = []
        for role, action, fn, value in steps(self.c, *data):
            txid = fn.transact({"from": self.a[role], "value": value})
            receipt = self.w.eth.get_transaction_receipt(txid)
            self.assertEqual(receipt.status, 1)
            receipts.append(receipt)
            self.apply(data, action, role)
            native = self.state["compute"]["jobs"][data[0]]
            app = self.c.functions.read(job_id(data[0])).call()
            self.assertEqual(list(app[:3]), [native[x] for x in ("amount", "escrow", "expires")])
            self.assertEqual(["", "open", "submitted", "approved", "accepted", "settled", "refunded"][app[3]],
                             native["status"])
            for idx, field in enumerate(("spec", "evidence", "verdict"), 4):
                self.assertEqual(list(app[idx]), words(native[field]) if native[field] else [bytes(32)] * 3)
        return receipts

    def refused(self, data, index, bad_role=None):
        role, action, fn, value = steps(self.c, *data)[index]
        actor = role if bad_role is None else bad_role
        with self.assertRaises(TransactionFailed):
            fn.call({"from": self.a[actor], "value": value})
        with self.assertRaises(LedgerError):
            self.apply(data, action, actor)

    def test_payment_and_worker_cancel(self):
        paid, refund = example("paid", False), example("refund", True)
        first, second = self.send(paid), self.send(refund)
        end = self.w.eth.block_number
        rows = [readback(self.w, self.c, self.a, *d, txs, end) for d, txs in ((paid, first), (refund, second))]
        totals = verify_balances(self.w, self.c, self.a, self.opening, end, rows)
        self.assertEqual((totals["completed"], totals["refunded"], totals["transactions"]), (1, 1, 7))
        for n, actor in enumerate(ROLES[:3]):
            delta = totals["balance_deltas_wei"][n] + totals["fees_wei"][n]
            self.assertEqual(self.state["accounts"][actor]["balance"] - 1000, delta)
        for data in (paid, refund):
            self.refused(data, -1)  # second claim
            self.refused(data, 0)   # recommission

    def test_authority_and_order(self):
        data = example("auth", False)
        self.refused(data, 0, bad_role=1)
        role, action, fund, amount = steps(self.c, *data)[0]
        fund.transact({"from": self.a[role], "value": amount})
        self.apply(data, action, role)
        self.refused(data, 1, bad_role=2)
        self.refused(data, 3)  # premature acceptance
        self.refused(data, 4)  # premature settlement
        self.refused(example("auth", True), -1, bad_role=0)
        tamper = list(data)
        tamper[2] = digest("wrong", "spec")
        self.refused(tamper, 1)

    def test_storage_reader(self):
        from copy import deepcopy
        from types import SimpleNamespace

        from eth_utils import keccak
        import rlp
        from trie import HexaryTrie

        from research.workload184.equiv_storage import capture_jobs, verify_jobs
        from research.workload184.plan import schedule, SEEDS

        rows = schedule(SEEDS[0])[-2:]
        for row in rows:
            self.send((row["id"], row["amount"], row["spec"], row["evidence"],
                       row["verdict"], row["kind"] == "refund"))
        chain = self.w.provider.ethereum_tester.backend.chain
        header = chain.get_canonical_head()
        db = chain.chaindb.db
        state = HexaryTrie(db, root_hash=header.state_root)
        encoded = self.w.to_hex

        def path(tree, key):
            return [encoded(rlp.encode(n)) for n in tree.get_proof(key)]

        def account(a):
            key = keccak(hexstr=a)
            nonce, balance, storage, code = rlp.decode(state.get(key))
            return dict(address=a, nonce=hex(int.from_bytes(nonce)), balance=hex(int.from_bytes(balance)),
                        storageHash=encoded(storage), codeHash=encoded(code), storageProof=[],
                        accountProof=path(state, key))

        proof = dict(block_hash=encoded(header.hash), height=header.block_number,
                     header_rlp=encoded(rlp.encode(header)), state_root=encoded(header.state_root),
                     accounts=[account(a) for a in [*self.a[:4], self.c.address]])
        storage = HexaryTrie(db, root_hash=bytes.fromhex(proof["accounts"][-1]["storageHash"][2:]))

        def slot(s):
            key = keccak(hexstr=s)
            v = storage.get(key)
            return {"key": s, "value": hex(int.from_bytes(rlp.decode(v))) if v else "0x0",
                    "proof": path(storage, key)}

        def rpc(method, params):
            self.assertEqual(method, "eth_getProof")
            self.assertEqual(params[0], self.c.address)
            self.assertEqual(params[2], hex(proof["height"]))
            return {"result": {"storageProof": [slot(s) for s in params[1]]}}

        local = SimpleNamespace(eth=self.w.eth, provider=SimpleNamespace(make_request=rpc))
        detail = capture_jobs(local, proof, self.c.address, rows)
        self.assertEqual(verify_jobs(proof, detail, self.c.address, rows),
                         {rows[0]["id"]: "settled", rows[1]["id"]: "refunded"})
        bad = deepcopy(detail)
        bad["storage"][4]["value"] = "0x7"
        with self.assertRaises(ValueError):
            verify_jobs(proof, bad, self.c.address, rows)
        for changed in ({"kind": "refund"}, {"amount": 5}, {"verdict": rows[1]["verdict"]}):
            with self.assertRaises(ValueError):
                verify_jobs(proof, detail, self.c.address, [{**rows[0], **changed}, rows[1]])

    def test_reader(self):
        data = example("readback", False)
        receipts = self.send(data)
        h = self.w.eth.block_number
        row = readback(self.w, self.c, self.a, *data, receipts, h)
        for evidence in (receipts[:-1], list(reversed(receipts)), receipts[:-1]+receipts[:1]):
            with self.assertRaises(ValueError):
                readback(self.w, self.c, self.a, *data, evidence, h)
        for height in (h-1, h+1):
            with self.assertRaises(ValueError):
                readback(self.w, self.c, self.a, *data, receipts, height)
        tamper = list(data)
        tamper[3] = digest("wrong", "evidence")
        with self.assertRaises(ValueError):
            readback(self.w, self.c, self.a, *tamper, receipts, h)
        for rows in ([row, row], [dict(row, amount=row["amount"]+1)], [dict(row, fees_wei=[0]*3)]):
            with self.assertRaises(ValueError):
                verify_balances(self.w, self.c, self.a, self.opening, h, rows)


if __name__ == "__main__":
    unittest.main()
