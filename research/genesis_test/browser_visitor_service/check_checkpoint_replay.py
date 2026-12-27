"""Offline TEST integration for same-second inclusion and retained history.

Run from this directory with the RC5 wheel and ../browser_visitor_field on
PYTHONPATH. The disposable clock fixture supplies signed native blocks and
witness keys. Local substitutes model the pinned identities, archive, input
screening, owner admission, seat transport and consensus. No production
custody, validator, network listener, live publication or browser is used.
"""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cryptogenesis import history, wallet
from cryptogenesis.submission import browser_settlement, transaction_id
from qualification.unified_network import verify_certified
import check_checkpoint_clock as fixture
import community_public_coordinator as coordinator
import community_publication as publication
import community_window as owner_module
from community_h5_policy import pin
from community_owner_pipe import Client, encode, parse, serve_one
from community_persistence import Evidence, receipt, summaries
from community_public_round import PublicRound
from guarded_h2_round import RUNTIME, SEATS
from public_visitor_admission import PublicVisitorAdmission, digest


class SameSecondReplay(unittest.TestCase):
    def setUp(self):
        fixture.CheckpointSeconds.setUpClass()
        self.clock = fixture.CheckpointSeconds()
        self.addCleanup(self.clock.doCleanups)
        self.clock.setUp()

    def test_publish_reopen_and_refuse_backdated_child(self):
        t = self.clock
        heads, seals = t.heads, t.seals
        window = t.owner.window
        profile = dict(chain=heads[5].chain_id, policy=t.policy, pin=t.pin)
        identities = {seat: digest(seat) for seat in SEATS}
        case = self

        def check_identity(head):
            self.assertEqual(head.chain_id, profile["chain"])
            self.assertIn(head.height, (5, 6, 7))
            expected = heads[head.height]
            self.assertEqual(head.tip, expected.tip)
            self.assertEqual(head.state_commitment(), expected.state_commitment())

        def block(height):
            return seals[height]["native_block"]

        def tx(height):
            item, = block(height)["body"]["transactions"]
            return item

        def signed_checkpoint(height, issued):
            head = heads[height]
            stmt = dict(schema=history.STATEMENT, chain_id=head.chain_id, policy_digest=t.pin,
                        height=height, block_id=head.tip, state_root=head.state_commitment(),
                        policy_version=1, issued_at=issued,
                        valid_until=issued + t.policy["maximum_age_seconds"])
            return history.assemble([history._sign(n, t.witnesses[n], stmt, t.policy, t.backend)
                                     for n in fixture.NAMES])

        rows = [(seals[h], signed_checkpoint(h, 995+h)) for h in range(1, 6)]
        cp5 = rows[-1][1]
        self.assertEqual(history.retained_anchor(cp5["statement"]), t.floor)
        evidence = Evidence(t.root, window, profile, rows, identities)

        def proofs(head, cp):
            h = head.height
            packet = browser_settlement(head, cp, lambda i: block(i)["body"], transaction_id(tx(h)),
                                        h, at_unix=window.guard())
            return [dict(packet=packet, certificate=block(h)["certificate"])]

        class FixtureOwner(owner_module.LocalOwner):
            def __init__(self):
                self.__dict__.update(vars(t.owner))
                self.head = heads[5]
                self.lock = threading.Lock()
                self.ready = False
                self.pending = None
                self.profile = profile
                self.persistence, self.committed = evidence, evidence.committed

            def admit(self, wire):
                # The fixture uses a sponsor transfer, not a visitor wallet.
                case.assertTrue(self.ready)
                case.assertIsNone(self.pending)
                case.assertIsNone(self.proposed)
                item = tx(self.head.height + 1)
                case.assertEqual(wire, encode(item))
                self.pending = (transaction_id(item), wire)
                return self.pending

        owner = FixtureOwner()
        scope = dict(profile=PublicVisitorAdmission.profile_name, chain=profile["chain"],
                     floor_height=5, floor_tip=heads[5].tip,
                     sponsor_policy_sha256=digest(heads[5].state["accounts"]["sponsor"]["policy"]),
                     witness_policy_pin=t.pin, ttl_blocks=12,
                     tranche=dict(sponsor="sponsor", amount=25, fee=14, first_nonce=5,
                                  max_grants=2, reserve=0))

        def admission(read_history):
            return PublicVisitorAdmission(t.root / "test.sqlite", scope=scope,
                expected_scope_sha256=digest(scope), verified_view=lambda: owner.head,
                tip_at=lambda h: heads[h].tip, enqueue_once=None,
                sign_sponsor=None, read_history=read_history)

        owner.admission = admission(evidence.history)

        class Loopback:
            index = 0

            def write(self, msg):
                server = SimpleNamespace(read=lambda _: msg, write=lambda r: setattr(self, "reply", r))
                serve_one(server, owner, self.index)
                self.index += 1

            def read(self, limit):
                case.assertLessEqual(len(self.reply), limit)
                return self.reply

        class FixtureRound(PublicRound):
            def __init__(self):
                self.root, self.clock, self.deadline = t.root, window.clock, window.stop
                self.cursor, self.pending = (5, heads[5].tip), None

            def offer_exact(self, head, wire, txid, keys):
                # Substitute pre-certified native blocks for live consensus.
                h = head.height + 1
                case.assertEqual(self.cursor, (head.height, head.tip))
                case.assertIsNone(self.pending)
                case.assertEqual(wire, encode(tx(h)))
                case.assertEqual(transaction_id(tx(h)), txid)
                seal = seals[h]
                advanced = verify_certified(head, seal, witness_keys=keys)
                wallet.write_json(self.root / f"h{h}-admit-claimed.json", dict(id=txid, parent=head.tip))
                wallet.write_json(self.root / f"h{h}-seal.json", seal, max_bytes=head.round_envelope_budget)
                self.cursor, self.pending = None, (txid, head.tip, advanced.tip)
                return advanced, seal

            def call(self, seat, method, seal, fragments):
                case.assertIn(seat, SEATS)
                case.assertEqual(method, "accept")
                cp = history.assemble(fragments)
                head = verify_certified(owner.head, seal, witness_keys=owner.history_keys)
                return dict(height=head.height, tip=head.tip, ids=[transaction_id(tx(head.height))],
                            checkpoint=cp, receipts=proofs(head, cp))

            def measure(self, seat, head):
                return dict(seat=seat, runtime=RUNTIME, identity=identities[seat], profile=pin(profile),
                            height=head.height, tip=head.tip, state=head.state_commitment(), pending=[])

        rounds = FixtureRound()
        evidence.record(heads[5], cp5, receipt(window, heads[5], cp5, summaries(rounds, heads[5])))
        objects = {}

        def add(data):
            raw = encode(data)
            cid = publication.raw_cid(raw)
            objects[cid] = raw
            return cid

        cid = None
        for h, (seal, cp) in enumerate(rows, 1):
            cid = add(dict(schema="node-native-chunk-1", height=h, previous=cid, profile=add(profile),
                           seals=add(seal), checkpoints=add(cp), receipts=add(proofs(heads[h], cp))))
        entry = dict(cid=cid, chain=profile["chain"], height=5, tip=heads[5].tip, ids=[transaction_id(tx(5))])
        view = publication.PublicView()

        def deliver(feed, changes):
            queue = []

            def receive(_):
                view.receive(SimpleNamespace(read=lambda limit: queue.pop(0), write=queue.append))
                reply, = queue
                return reply

            return publication.send(SimpleNamespace(read=receive, write=queue.append), feed, changes)

        def activate(roster, retained, cp, floor_tip):
            self.assertEqual(retained, cp5)
            self.assertEqual(floor_tip, heads[5].tip)
            self.assertGreater(cp["statement"]["issued_at"], t.floor["issued_at"])
            return history.authenticate(t.policy, t.pin, cp, at_unix=window.guard(),
                                        previous=t.floor, backend=t.backend)

        cohort = SimpleNamespace(head=heads[5], state="observed", window=window, profile=profile,
                                 backend=t.backend, rounds=rounds, activate=activate)
        archive = (entry, objects, {transaction_id(tx(i)) for i in range(1, 6)})
        with patch.object(publication, "initial_archive", return_value=archive), \
             patch.object(publication, "validate_head", check_identity), \
             patch.object(owner_module, "validate_head", check_identity), \
             patch.object(coordinator, "validate_head", check_identity):
            publish = publication.Publication(None, t.root, window, deliver)
            c = coordinator.Coordinator(owner=Client(Loopback(), window), cohort=cohort, head=heads[5],
                profile=profile, backend=t.backend, publish=publish, phase=lambda *_: True, lookup=publish.lookup)
            c.screen = lambda head, kind, wire: kind == "pay" and wire == encode(tx(head.height + 1))
            t.wall = 1001.10
            c.restore(None, cp5, heads[5].tip)
            self.assertEqual(c.state, "ready")
            self.assertEqual(owner.anchor["issued_at"], 1001)
            for h, now in ((6, 1001.35), (7, 1001.60)):
                with self.subTest(height=h):
                    t.wall = now
                    result = c.transact("pay", encode(tx(h)))
                    self.assertEqual(result, dict(id=transaction_id(tx(h)), status="Finalized"))
                    self.assertEqual(result, publish.lookup(result["id"]))
                    self.assertEqual(c.state, "ready")
                    self.assertEqual(c.head.tip, heads[h].tip)
                    self.assertEqual(owner.head.tip, heads[h].tip)
                    self.assertEqual(c.anchor, owner.anchor)
                    self.assertEqual(c.anchor["issued_at"], 1001)
                    feed, bag = view.snapshot()
                    top, = parse(feed)["entries"]
                    self.assertEqual(top, publish.entry)
                    self.assertEqual(top["tip"], heads[h].tip)
                    chunk = parse(bag[top["cid"]])
                    self.assertEqual(parse(bag[chunk["checkpoints"]]), evidence.rows[-1][1])
                    self.assertTrue(evidence.committed(h, heads[h].tip, heads[h].state_commitment()))

        self.assertEqual({p.name for p in t.root.glob("h*-seat-*-accepted.json")},
                         {f"h{h}-{seat}-accepted.json" for h in (6, 7) for seat in SEATS})

        # Reopen the journal and replay from the retained seal/checkpoint files.
        replay = list(rows[:4])
        for h, kind in ((5, "renewed"), (6, "advanced"), (7, "advanced")):
            path = t.root / f"public-{window.run}-{h}-{kind}.json"
            doc = wallet._read_regular(path, private=True, max_bytes=8 << 20)
            self.assertEqual(doc["checkpoint"]["statement"]["issued_at"], 1001)
            self.assertEqual(doc["seal"], None if h == 5 else seals[h])
            replay.append((seals[5] if h == 5 else doc["seal"], doc["checkpoint"]))
        self.assertEqual(replay, evidence.rows)
        restored = dict(policy=t.policy, seals=[s for s, _ in replay], checkpoints=[cp for _, cp in replay])
        reopened = admission(lambda: restored)
        seen, policy, latest, live, _ = reopened._historical_floor()
        self.assertEqual(seen, {transaction_id(tx(i)) for i in range(1, 8)})
        self.assertEqual(policy, t.policy)
        self.assertEqual(latest, replay[-1][1])
        self.assertEqual(live.tip, heads[7].tip)
        self.assertEqual(live.state_commitment(), heads[7].state_commitment())

        # A valid signed H7 alone must fail in context if its time precedes H6.
        early = signed_checkpoint(7, 1000)
        mark, _ = history.authenticate(t.policy, t.pin, early, at_unix=1001, minimum_height=7,
                                       backend=t.backend)
        self.assertEqual(mark["block_id"], heads[7].tip)
        restored["checkpoints"][-1] = early
        with self.assertRaisesRegex(history.HistoryError, "rolls back"):
            reopened._historical_floor()


if __name__ == "__main__":
    unittest.main(verbosity=2)
