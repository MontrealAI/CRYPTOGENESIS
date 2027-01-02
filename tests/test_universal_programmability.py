from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification import universal_compute
from sovereign_compute import evm
from sovereign_compute.prague_rpc import CheckpointView, RpcError, address, quantity


class UniversalProgrammabilityTests(unittest.TestCase):
    def test_finite_programs_use_independent_sparse_reference(self):
        beaver, growth = universal_compute.programs()
        result = list(universal_compute.reference(beaver))[-1]
        self.assertEqual((result["state"], result["steps"], sum(result["cells"])), (0, 6, 4))
        pages = [step["pages"] for step in universal_compute.reference(growth)]
        self.assertEqual(pages, [1, 2, 4, 5])

    def test_prague_rpc_boundary_rejects_writes_and_unbounded_requests(self):
        view = CheckpointView.__new__(CheckpointView)
        for name in ("eth_sendRawTransaction", "eth_sendTransaction", "personal_sign", "eth_sign"):
            request = canonical({"jsonrpc": "2.0", "id": 11, "method": name, "params": []})
            result = view.dispatch(request)
            self.assertEqual((result["id"], result["error"]["code"]), (11, -32601))
        self.assertEqual(view.dispatch(b"[{}]")[0]["error"]["code"], -32600)
        self.assertEqual(view.dispatch(b"[]")["error"]["code"], -32600)
        self.assertEqual(view.dispatch(b"{")["error"]["code"], -32700)
        self.assertEqual(view.dispatch(b" " * (128 * 1024 + 1))["error"]["code"], -32600)

    def test_rpc_quantities_and_addresses_are_exact(self):
        self.assertEqual(quantity("0x0"), 0)
        self.assertEqual(address("0x" + "Aa" * 20), "aa" * 20)
        for value in (0, "0x00", "-0x1", "0x" + "f" * 65):
            with self.assertRaises(RpcError):
                quantity(value)
        for value in (1, "aa" * 20, "0x" + "a" * 41):
            with self.assertRaises(RpcError):
                address(value)

    def test_prague_rpc_transaction_count_reads_only_the_certified_checkpoint(self):
        view = CheckpointView.__new__(CheckpointView)
        alias, contract, missing = (digit * 40 for digit in "123")
        view.chain = SimpleNamespace(height=12, _state={"accounts": {"alice": {"nonce": 7, "balance": 41}}})
        view.accounts = {alias: "alice"}
        view.records = {contract: {"nonce": 2, "balance": 9}}

        def call(target, tag="latest", method="eth_getTransactionCount"):
            return view.dispatch(canonical({"jsonrpc": "2.0", "id": 13, "method": method,
                                            "params": ["0x" + target, tag]}))

        self.assertEqual(call(alias)["result"], "0x7")
        self.assertEqual(call(contract, "0xc")["result"], "0x2")
        self.assertEqual(call(missing)["result"], "0x0")
        self.assertEqual(call(alias, "0xb")["error"]["code"], -32001)
        self.assertEqual(call(alias, "pending")["error"]["code"], -32602)
        self.assertEqual(call(alias, method="eth_getBalance")["result"], "0x29")

    def test_prague_call_accepts_only_matching_foundry_metadata(self):
        view = CheckpointView.__new__(CheckpointView)
        actor, target = "1" * 40, "2" * 40
        # The historical checkpoint fixture explicitly selects the pre-v6 profile.
        # Actual ledger views always expose compute_config; do not bypass the
        # authenticated capacity check in production for incomplete fixtures.
        view.chain = SimpleNamespace(height=12, compute_config=lambda: {})
        view.chain_id = 42
        view.accounts = {actor: "alice"}
        view.records = {target: {"code": "00"}}
        message = {"from": "0x" + actor, "to": "0x" + target, "chainId": "0x2a", "gasPrice": "0x0",
                   "gas": "0x10", "input": "0xab", "data": "0xab"}

        def call(**fields):
            return view.dispatch(canonical({"jsonrpc": "2.0", "id": 14, "method": "eth_call",
                                            "params": [{**message, **fields}, "latest"]}))

        with patch(
            "sovereign_compute.prague_rpc.prague_client.query",
            return_value={"outcome": "success", "output": "42"},
        ) as query:
            self.assertEqual(call()["result"], "0x42")
            self.assertEqual(call(chainId="0x2b")["error"]["code"], -32602)
            self.assertEqual(call(gasPrice="0x1")["error"]["code"], -32602)
            self.assertEqual(call(data="0xcd")["error"]["code"], -32602)
            self.assertEqual(call(value="0x1")["error"]["code"], -32602)
            self.assertEqual(call(nonce="0x1")["error"]["code"], -32602)
            query.assert_called_once_with(view.chain, "alice", target, evm.code_commitment("00"), "ab", gas=16)

    def test_register_includes_all_obligations_and_resolvable_evidence(self):
        root = Path(__file__).resolve().parents[1]
        register = read_json(root / "qualification/universal-programmability.json")
        rows = register["obligations"]
        self.assertEqual([row["id"] for row in rows], [f"UP-{i:02d}" for i in range(1, 13)])
        for path in [register["mandate"], *register["retained_requirements"],
                     *(p for row in rows for p in row["evidence"])]:
            self.assertTrue((root / path).is_file(), path)
