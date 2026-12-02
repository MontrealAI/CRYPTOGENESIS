from pathlib import Path
import unittest

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification import universal_compute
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
        self.assertEqual(view.dispatch(b"[{}]")["error"]["code"], -32600)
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

    def test_register_includes_all_obligations_and_resolvable_evidence(self):
        root = Path(__file__).resolve().parents[1]
        register = read_json(root / "qualification/universal-programmability.json")
        rows = register["obligations"]
        self.assertEqual([row["id"] for row in rows], [f"UP-{i:02d}" for i in range(1, 13)])
        for path in [register["mandate"], *register["retained_requirements"],
                     *(p for row in rows for p in row["evidence"])]:
            self.assertTrue((root / path).is_file(), path)
