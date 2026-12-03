"""Regression controls for lazy Prague state across EELS frame snapshots."""

from importlib.util import find_spec
import unittest

from sovereign_compute import prague


@unittest.skipUnless(find_spec("ethereum"), "pinned Prague provider is optional")
class PragueSparseTests(unittest.TestCase):
    def test_late_predecessor_read_is_visible_in_every_snapshot(self):
        from sovereign_compute.prague_worker import Address, Bytes32, MessageState, U256, world

        target = Address(b"\x25" * 20)
        key = Bytes32(b"\x00" * 32)
        reads = []

        def lookup(address):
            reads.append(address)
            return {"code": "00", "balance": 0, "nonce": 1, "storage": {key.hex(): f"{3:064x}"}}

        state = MessageState(lookup)
        transient = world.TransientStorage()
        world.begin_transaction(state, transient)
        world.begin_transaction(state, transient)
        self.assertEqual(world.get_account(state, target).code, b"\x00")
        self.assertEqual(world.get_storage_original(state, target, key), U256(3))
        world.set_storage(state, target, key, U256(4))
        self.assertEqual(world.get_storage(state, target, key), U256(4))
        world.rollback_transaction(state, transient)
        self.assertEqual(world.get_storage(state, target, key), U256(3))
        world.rollback_transaction(state, transient)
        self.assertEqual(world.get_storage(state, target, key), U256(3))
        self.assertEqual(reads, [target.hex()])

    def test_absent_reads_are_bounded_and_repeated_lookup_is_free(self):
        from sovereign_compute.prague_worker import Address, MessageState, StateLimit, world

        reads = []
        state = MessageState(reads.append)
        for number in range(prague.MAX_ADDRESSES):
            address = Address(number.to_bytes(20, "big"))
            self.assertFalse(world.account_exists(state, address))
            self.assertFalse(world.account_exists(state, address))
        with self.assertRaises(StateLimit):
            world.account_exists(state, Address(prague.MAX_ADDRESSES.to_bytes(20, "big")))
        self.assertEqual(len(reads), prague.MAX_ADDRESSES)
