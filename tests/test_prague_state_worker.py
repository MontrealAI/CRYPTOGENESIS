"""Check the sparse worker's EELS state and compact execution effects."""

from importlib.util import find_spec
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("ethereum") is not None, "run the pinned Prague environment")
class PragueStateWorkerTests(unittest.TestCase):
    def setUp(self):
        from ethereum_types.bytes import Bytes32
        from sovereign_compute import evm, prague_state_worker as worker

        self.worker = worker
        self.origin = evm.native_address(1)
        self.contract = "42" * 20
        self.target = Bytes32(bytes(32))
        self.reads = []
        self.slots = {}
        self.rows = {self.origin: {"balance": 10_000, "nonce": 0}}

    def configure(self, code, storage):
        self.rows[self.contract] = {"balance": 0, "nonce": 1, "code": code, "storage_count": len(storage)}
        self.slots[self.contract] = {f"{key:064x}": f"{word:064x}" for key, word in storage.items()}

    def slot(self, address, key):
        self.reads.append((address, key))
        return self.slots.get(address, {}).get(key)

    def run_message(self, *, static=False, data="", create=False):
        message = {"data": data, "gas": 350_000, "value": 0}
        if not create:
            message["to"] = self.contract
        request = {"actor": 1, "chain": "11" * 48 + ":" + "22" * 48, "tip": None, "height": 3,
                   "timestamp": 1_780_000_456, "static": static, "message": message}
        return self.worker.transition(request, self.rows.get, self.slot)

    def test_dense_read_loads_only_requested_original_words(self):
        self.configure("5f545f5260205ff3", {i: i+1 for i in range(1000)})
        response = self.run_message(static=True)
        self.assertEqual(response["receipt"]["output"], f"{1:064x}")
        self.assertEqual(response["records"], {})
        self.assertEqual(self.reads, [(self.contract, self.target.hex())])

    def test_net_update_has_exact_predecessor_keys(self):
        # Replace slot 0 twice, erase slot 1, and create slot 2.
        self.configure("600a5f55600a5f555f600155600b60025500", {0: 4, 1: 2, 8: 9})
        response = self.run_message()
        self.assertEqual(response["receipt"]["outcome"], "success")
        self.assertEqual(response["records"][self.contract]["slots"],
                         {f"{0:064x}":f"{10:064x}",f"{1:064x}":None,f"{2:064x}":f"{11:064x}"})
        self.assertEqual(self.reads, [(self.contract, f"{i:064x}") for i in (0,1,2)])

    def test_clear_all_then_write_rebuilds_precise_sparse_delta(self):
        self.configure("5f5f555f600155600b60025500", {0: 4, 1: 2})
        result = self.run_message()
        self.assertEqual(result["records"][self.contract]["slots"],
                         {f"{0:064x}":None,f"{1:064x}":None,f"{2:064x}":f"{11:064x}"})
        self.assertEqual(self.reads, [(self.contract, f"{i:064x}") for i in (0,1,2)])

    def test_noop_revert_and_limits(self):
        self.configure("600a5f555f5ffd", {0: 4})
        result = self.run_message()
        self.assertEqual((result["receipt"]["outcome"], result["records"]), ("reverted", {}))
        self.configure("60045f5500", {0: 4})
        self.assertEqual(self.run_message()["records"], {})
        self.configure("600a5f55600b60015500", {0: 4, 1: 2})
        with patch.object(self.worker, "MAX_SLOT_READS", 1):
            with self.assertRaises(self.worker.StateLimit):
                self.run_message()
        with patch.object(self.worker, "MAX_SLOT_WRITES", 1):
            with self.assertRaises(self.worker.StateLimit):
                self.run_message()

    def test_nested_snapshots_keep_original_storage_and_rollback(self):
        from ethereum.prague import state as world
        from ethereum.prague.fork_types import Address
        from ethereum_types.numeric import U256

        self.configure("00", {0: 4, 1: 2})
        address = Address(bytes.fromhex(self.contract))
        state = self.worker.SparseMessageState(self.rows.get, self.slot)
        transient = world.TransientStorage()
        world.begin_transaction(state, transient)
        world.get_account(state, address)
        world.set_storage(state, address, self.target, U256(10))
        world.begin_transaction(state, transient)
        world.set_storage(state, address, self.target, U256(0))
        self.assertEqual(world.get_storage_original(state, address, self.target), 4)
        self.assertEqual(world.get_storage(state, address, self.target), 0)
        world.rollback_transaction(state, transient)
        self.assertEqual(world.get_storage(state, address, self.target), 10)
        records, balances = state.effects(Address(bytes.fromhex(self.origin)))
        self.assertEqual(balances, {})
        self.assertEqual(records[self.contract]["slots"], {self.target.hex(): f"{10:064x}"})
        self.assertEqual(self.reads, [(self.contract, self.target.hex())])

    def test_create_commits_slots_and_refuses_an_existing_storage_collision(self):
        from ethereum.prague.fork_types import Address
        from ethereum.prague.utils.address import compute_contract_address
        from ethereum_types.numeric import Uint

        target = compute_contract_address(Address(bytes.fromhex(self.origin)), Uint(0)).hex()
        constructor = "60076000556001601160003960016000f300"
        result = self.run_message(data=constructor, create=True)
        self.assertEqual(result["receipt"]["outcome"], "success")
        self.assertEqual(result["receipt"]["output"], "")
        self.assertEqual(result["records"][target]["slots"], {self.target.hex(): f"{7:064x}"})
        self.assertEqual(self.reads, [(target, self.target.hex())])
        self.reads.clear()
        self.rows[target] = {"balance": 0, "nonce": 0, "code": "", "storage_count": 1}
        result = self.run_message(data=constructor, create=True)
        self.assertEqual(result["receipt"]["outcome"], "reverted")
        self.assertEqual((result["records"], self.reads), ({}, []))

    def test_existing_and_same_transaction_contract_destruction(self):
        terminator = "73" + self.origin + "ff"
        self.configure(terminator, {0: 7})
        prior = self.run_message()
        self.assertEqual((prior["receipt"]["outcome"], prior["records"]), ("success", {}))
        self.assertEqual(self.reads, [])
        # CREATE a temporary zero-value child whose constructor ends with SELFDESTRUCT.
        width = f"{len(terminator) // 2:02x}"
        self.configure("60" + width + "600c5f3960" + width + "5f5ff000" + terminator, {0: 7})
        ephemeral = self.run_message()
        self.assertEqual(ephemeral["receipt"]["outcome"], "success")
        self.assertEqual(ephemeral["records"],
                         {self.contract: {key: self.rows[self.contract][key] for key in ("balance", "code")}
                          | {"nonce": 2, "slots": {}}})
        self.assertEqual(self.reads, [])

    def test_warm_beneficiary_matches_the_prague_transaction_rule(self):
        from sovereign_compute import prague_temporal_worker

        self.configure("5f3b5f5260205ff3", {})
        result = self.run_message()
        request = {"actor": 1, "chain": "11" * 48 + ":" + "22" * 48, "tip": None, "height": 3,
                   "timestamp": 1_780_000_456, "static": False,
                   "message": {"to": self.contract, "data": "", "gas": 350_000, "value": 0}}
        predecessor = {key: ({**row, "storage":{}} if key==self.contract else row)
                       for key,row in self.rows.items()}
        old = prague_temporal_worker.transition(request, predecessor.get)
        self.assertEqual(old["receipt"]["output"], result["receipt"]["output"])
        self.assertEqual(old["receipt"]["gas_used"] - result["receipt"]["gas_used"], 2500)


if __name__ == "__main__":
    unittest.main()
