"""Native, keyless and refusal checks for the optional rotating TEST Job route."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import codec, ledger, linked_federation as linked, native_federation as fed
from cryptogenesis import state_pages, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c
from sovereign_compute import native
from tests.test_rotating_federation_history import FixtureTransport, SEATS


class LinkedJobTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = ledger.OpenSSLCrypto()
        cls.raw, cls.keys = [], []
        for slot in (0, 1):
            genesis, keys, *_ = c.fixture(cls.crypto, FixtureTransport(slot), SEATS[:4])
            for account in ("reviewer", "arbiter"):
                keys[account] = wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS)
                policy = ledger.make_policy(keys[account].values())
                genesis["accounts"][account] = dict(policy=policy, balance=40)
            genesis["accounts"]["bob"]["balance"] = 40
            genesis["accounts"]["alice"]["balance"] -= 120
            genesis["native_compute"] = dict(
                profile=native.BATCH_PROFILE, base_fee=3, fuel_price=1,
                batch=dict(actions=2, bytes=ledger.MAX_NATIVE_BATCH_BYTES, fuel=native.MAX_FUEL, collect_ms=0),
                storage=dict(pages=state_pages.APP_PAGE_ENVELOPE, reserved_bytes=state_pages.APP_BYTE_ENVELOPE))
            genesis[linked.FIELD] = linked.PROFILE
            cls.raw.append(genesis)
            cls.keys.append(keys)

    def setUp(self):
        self.registry, self.geneses = fed.partition(self.raw, rotating=True)
        self.origin = c.StandardNativeLedger(self.geneses[0], self.crypto)
        self.history = RotatingFederationHistory(self.origin, receipt_budget=2)
        for genesis in self.geneses:
            self.history.add_source(genesis)
        self.terms = dict(job="sort", amount=13, spec=codec.digest("sort-test", 3),
                          worker="bob", reviewer="reviewer", arbiter="arbiter", expires=50,
                          route=dict(to=1, payee=linked.payee(self.geneses[1], "bob")))

    def sign(self, actor, action, data, *, batch=False):
        payload = dict(action=action, input=data)
        if batch:
            payload["batch"] = True
        body = self.origin.transaction("compute", actor, payload)
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[0][actor], ledger.tx_message(body)))

    def commit(self, actor, action, data):
        before = self.origin
        body = before.prepare_block([self.sign(actor, action, data)])
        certificate = {v:wallet.sign_message(self.crypto, self.keys[0][v], before.finality_message(body))
                       for v in sorted(before._state["validators"])[:before.quorum]}
        block = dict(body=body, certificate=certificate)
        before.commit(block)
        self.history.append(0, block)
        self.assertEqual(before.tip, self.history._sources[0].tip)
        native.validate_snapshot(before, before._state, before.height)
        return block

    def refused(self, actor, action, data, message, *, batch=False):
        initial = self.origin.tip
        with self.assertRaisesRegex(ledger.LedgerError, message):
            self.origin.prepare_block([self.sign(actor, action, data, batch=batch)])
        self.assertEqual(self.origin.tip, initial)

    def test_requires_committed_rotating_profile_and_authenticated_destination(self):
        original = deepcopy(self.geneses[0])
        del original[linked.FIELD]
        with self.assertRaisesRegex(ledger.LedgerError, "registry leaf"):
            c.StandardNativeLedger(original)
        bad = deepcopy(self.raw)
        bad[0][linked.FIELD] = "unrecognized"
        with self.assertRaisesRegex(ledger.LedgerError, "enrollment"):
            c.StandardNativeLedger(fed.partition(bad, rotating=True)[1][0])
        self.refused("alice", "job_commission", dict(self.terms, route=dict(to=0, payee="x")), "foreign genesis")
        self.refused("alice", "job_commission", dict(self.terms, route=dict(to=1, payee="x")), "worker policy")
        old = deepcopy(self.raw)
        for genesis in old:
            del genesis[linked.FIELD]
        self.origin = c.StandardNativeLedger(fed.partition(old, rotating=True)[1][0])
        self.refused("alice", "job_commission", self.terms, "unexpected fields")

    def test_cancel_before_delivery_does_not_create_a_domain_entitlement(self):
        self.commit("alice", "job_commission", self.terms)
        self.commit("bob", "job_cancel", dict(job="sort"))
        state = self.origin._state
        self.assertEqual(state["accounts"]["alice"]["balance"], 877)
        self.assertEqual(state["compute"]["jobs"]["sort"]["status"], "refunded")
        self.assertFalse(state[fed.FIELD]["outgoing"])
        self.assertFalse(self.history._receipts)

    def test_compute_v2_signed_worker_and_exact_route_only_once(self):
        self.commit("alice", "job_commission", self.terms)
        job = lambda: self.origin._state["compute"]["jobs"]["sort"]
        task = dict(job="sort", spec=self.terms["spec"], evidence=codec.digest("delivery", 1))
        self.refused("bob", "job_submit", dict(**task, funding=task["spec"]), "endorse")
        self.commit("bob", "job_submit", dict(**task, funding=job()["route"]["funding"]))
        review = dict(**task, verdict=codec.digest("review", task))
        self.commit("reviewer", "job_review", dict(**review, approve=True))
        self.commit("alice", "job_accept", review)
        exact = linked.payout("sort", job())
        for data in (dict(job="sort"), dict(exact, to=True), dict(exact, payee=exact["funding"]),
                     dict(exact, sponsor="bob"), dict(exact, worker="alice")):
            self.refused("bob", "job_settle", data, "exact accepted payout")
        self.refused("bob", "job_settle", exact, "separate certificate", batch=True)
        self.refused("arbiter", "job_settle", exact, "exact accepted payout")
        self.commit("bob", "job_settle", exact)
        self.assertEqual(job()["status"], linked.TRANSIT)
        self.assertEqual(self.origin._state["accounts"]["bob"]["balance"], 34)
        cut = fed.reconcile(self.history._sources.values(), self.registry)
        self.assertEqual((cut["in_transit"], cut["application_escrow"], cut["spendable"]), (13, 0, 1987))
        self.refused("alice", "job_settle", exact, "exact accepted payout")
        self.refused("bob", "job_cancel", dict(job="sort"), "not eligible")
        wrong = deepcopy(self.origin._state)
        wrong["compute"]["jobs"]["sort"]["route"]["funding"] = task["spec"]
        with self.assertRaisesRegex(ledger.LedgerError, "differs"):
            fed.reconciled_local_supply(self.origin, wrong)
