"""Clock policy tests use explicit observations and never change the host clock."""

from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis import certified_time as ct
from cryptogenesis.ledger import LedgerError


ANCHOR = 1_800_000_000
POLICY = {"anchor": ANCHOR, "max_clock_error": 1, "max_staleness": 9}


class Observations:
    def __init__(self, wall, monotonic=0):
        self.wall, self.monotonic = wall, monotonic
        self.clock = ct.LiveClock(lambda: self.wall * ct.NS_PER_SECOND,
                                  lambda: self.monotonic * ct.NS_PER_SECOND)

    def advance(self, wall, monotonic):
        self.wall += wall
        self.monotonic += monotonic


class CertifiedClockPolicy(unittest.TestCase):
    def test_repeated_slot_and_long_idle_gap_are_deterministic(self):
        self.assertEqual(ct.config(POLICY), POLICY)
        existing = ANCHOR + 17
        for _ in range(1000):
            existing = ct.body_time(POLICY, existing, existing, 17)
        self.assertEqual(existing, ANCHOR + 17)
        self.assertEqual(ct.body_time(POLICY, existing, ANCHOR + 86_418, 86_418), ANCHOR + 86_418)
        with self.assertRaisesRegex(LedgerError, "backward"):
            ct.body_time(POLICY, existing, ANCHOR + 16, 16)
        with self.assertRaisesRegex(LedgerError, "slot disagree"):
            ct.body_time(POLICY, existing, ANCHOR + 18, 19)

    def test_independent_bounded_clock_observations_and_partition_quorum(self):
        utc = ANCHOR + 120
        roles = [Observations(utc + offset) for offset in (-1, 0, 0, 1)]

        def authorizers(participants, timestamp):
            approved = 0
            for role in participants:
                local = role.clock.observe(POLICY["max_clock_error"])
                try:
                    ct.check_local(POLICY, timestamp, local)
                except LedgerError:
                    continue
                approved += 1
            return approved

        self.assertEqual(authorizers(roles, utc - 2), 4)
        self.assertEqual(authorizers(roles, utc + 1), 0)
        self.assertEqual(authorizers(roles, utc - 10), 0)
        self.assertLess(authorizers(roles[:2], utc - 2), 3)
        for role in roles:
            role.advance(86_400, 86_400)
        self.assertEqual(authorizers(roles, utc + 86_398), 4)
        self.assertEqual(authorizers(roles, utc - 2), 0)

    def test_local_steps_fail_closed_and_restart_respects_certified_floor(self):
        for jump in (-25, 25):
            observations = Observations(ANCHOR + 45)
            observations.clock.observe(1)
            observations.advance(jump, 1)
            with self.assertRaisesRegex(LedgerError, "monotonic baseline"):
                observations.clock.observe(1)
        ledger = SimpleNamespace(requires_certified_time=True,
                                 genesis={ct.FIELD: POLICY}, _state={ct.FIELD: {"timestamp": ANCHOR + 50}},
                                 prepare_block=lambda transactions, *, timestamp: (transactions, timestamp))
        restarted_before_head = Observations(ANCHOR + 49)
        with self.assertRaisesRegex(LedgerError, "live clock bound"):
            ct.propose(ledger, [], restarted_before_head.clock)
        restarted_after_head = Observations(ANCHOR + 54)
        self.assertEqual(ct.propose(ledger, [], restarted_after_head.clock), ([], ANCHOR + 53))

    def test_native_signer_refuses_future_before_lock_and_recovers_from_checkpoint(self):
        from qualification.unified_rules import StandardNativeStore
        from tests.test_certified_time_governance import CertifiedTimeGovernance as fixture

        fixture.setUpClass()
        parent = fixture.activation
        context = {"chain_id": parent.chain_id, "height": parent.height + 1, "parent_hash": parent.tip}
        start = ANCHOR + 500
        offsets = (-2, 0, 1, 2)

        def open_store(root, identity):
            store = StandardNativeStore(root / identity, fixture.genesis, validator=identity,
                                        keys=fixture.keys[identity], wallet_resolver=lambda _policy, _retired: fixture.keys[identity],
                                        crypto=fixture.backend, certified_base=parent)
            store.outages = set()
            return store

        with TemporaryDirectory() as work:
            directory = Path(work)
            with ExitStack() as handles:
                stores = [handles.enter_context(closing(open_store(directory, seat))) for seat in fixture.seats]
                clocks = [Observations(start + offset) for offset in offsets]
                for store, clock in zip(stores, clocks, strict=True):
                    store.live_clock = clock.clock
                intent = fixture.payment(parent)
                future = parent.prepare_block([intent], timestamp=start + 1)
                for store in stores:
                    with self.assertRaisesRegex(LedgerError, "live clock bound"):
                        store.vote(future)
                    self.assertIsNone(store.pending_vote(context)["record"])
                accepted = stores[0].prepare_live_block([intent])
                self.assertEqual(accepted["timestamp"], start - 4)
                first_group = [store.vote(accepted) for store in stores[:2]]
                minority = {vote["validator"]: vote["signatures"] for vote in first_group}
                with self.assertRaises(LedgerError):
                    stores[0].commit({"body": accepted, "certificate": minority})
                final_voter = stores[2].vote(accepted)
                full = minority | {final_voter["validator"]: final_voter["signatures"]}
                certificate = {"body": accepted, "certificate": full}
                for store in stores:
                    store.commit(certificate)
            with closing(open_store(directory, fixture.seats[0])) as restarted:
                self.assertEqual(restarted.ledger.state[ct.FIELD]["timestamp"], start - 4)
                restarted.live_clock = Observations(start - 10).clock
                with self.assertRaisesRegex(LedgerError, "live clock bound"):
                    restarted.prepare_live_block([fixture.payment(restarted.ledger)])
                # Simulate external clock requalification, then skip an hour with no blocks.
                restarted.live_clock = Observations(start + 3600).clock
                following = restarted.prepare_live_block([fixture.payment(restarted.ledger)])
                self.assertEqual((following["height"], following["timestamp"]), (accepted["height"] + 1, start + 3598))
