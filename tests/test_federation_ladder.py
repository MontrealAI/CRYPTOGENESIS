"""No operator processes or launch permission. Includes real dual-family settlement replay."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import codec, ledger, native_federation as fed, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c, federation_schedule as s
from qualification.federation_pool import decide
from qualification.federation_window import common_interval, verify_votes
from scripts.scale_test import federation_stage as stage
from tests.test_federation_capacity import host, trial


def pilot_result():
    # Shape of rotating_pilot.verify. This test double carries no live authority.
    domains = [dict(slot=i, joins=1, retirements=1, disjoint_handoffs_spanned_by_settlement=[12],
                    window_payments=1, window_funded_jobs=1, terminal=dict(chain_id=str(i), height=20))
               for i in range(2)]
    signed = dict(signed_cuts=6, common_from_unix=100, common_until_unix=150, observations_sha256="d"*64)
    return dict(network="TEST", site_attestations_verified=True, scale_authorized=False, production_authorized=False,
                operator_independence_requires_external_review=True, same_chain_lifecycle_slot=0,
                restored_checkpoint=dict(chain_id="1", height=5), intake_sha256="a"*64, evidence_sha256="c"*64,
                replay=dict(domains=domains, signed_observations=signed))


class StageContracts(TestCase):
    def setUp(self):
        self.trials = [trial("a"), trial("b")]
        for row in self.trials:
            row["duty_audit"].update(handoff={"height":197,"disjoint":True}, queued_17_test=[198],
                                     observed_heights=list(range(201,517)))
        self.pilot = pilot_result()
        self.proof = {"pilot":stage.cap.fingerprint(self.pilot), "independent_pilot_accepted":True}
        self.proof["trials"] = list(map(stage.cap.fingerprint, self.trials))

    def admit(self, n, earlier=None):
        hosts = [host(f"host-{i}", i) for i in range(n)]
        self.proof["hosts"] = list(map(stage.cap.fingerprint, hosts))
        prior = None
        if earlier:
            prior = {"network":"TEST", "stage_pass":True, "production_authorized":False,
                     "profile":{"pools":earlier, "members":100,"epochs":160},
                     "distinct_performers":100*earlier, "val_b_credit":False, "capture_sha256":"b"*64,
                     "schedule_manifest_sha256":"d"*64, "common_interval_ms":[100,250],
                     "pools":[{"slot":i, "performers":100, "duties":1578} for i in range(earlier)]}
            self.proof["previous"] = stage.cap.fingerprint(prior)
        return stage.prerequisites(s.Profile(n), self.pilot, prior, self.trials, hosts, self.proof)

    def test_complete_ladder_no_250_dependency(self):
        for n,previous in [(2,None),(4,2),(8,4),(10,8)]:
            self.assertTrue(self.admit(n,previous)["capacity_pass"])
            self.assertEqual(s.Profile(n).count,1578)

    def test_no_skip(self):
        for n,previous in [(4,None),(8,2),(10,4)]:
            with self.assertRaises(ledger.LedgerError):
                self.admit(n,previous)

    def test_missing_pilot_or_trial_is_a_refusal(self):
        for field in ("pilot", "trials"):
            original = getattr(self, field)
            setattr(self, field, None)
            with self.assertRaises(ledger.LedgerError):
                self.admit(2)
            setattr(self, field, original)

    def test_pinned_receipts_refuse_stale_restart_and_unverified_changes(self):
        original = deepcopy(self.trials[0])
        for name in ("stale_pin", "missing", "wrong_parent", "short", "voting", "keys", "no_split"):
            row = deepcopy(original)
            self.trials[0] = row
            if name == "stale_pin":
                row["metrics"]["duty_resource_cost"]["operators"]["sampled_write_bytes"] += 1
            elif name == "missing":
                row.pop("parked_restart")
            elif name == "wrong_parent":
                row["parked_restart"]["tip"] = "prior"
            elif name == "short":
                row["duty_window"]["last_selection_epoch"] = 143
                row["duty_window"]["end_height"] = 482
                row["duty_audit"]["observed_heights"] = list(range(201,483))
            elif name in ("voting", "keys"):
                row["parked_restart"]["active" if name == "voting" else "signing_keys_loaded"] = True
            else:
                row["metrics"]["duty_resource_cost"].pop("driver_and_launcher")
            if name != "stale_pin":
                self.proof["trials"] = list(map(stage.cap.fingerprint, self.trials))
            with self.subTest(name=name), self.assertRaises(ledger.LedgerError):
                self.admit(2)

    def test_no_early_green(self):
        self.trials[1]["duty_audit"]["observed_heights"].pop()
        self.proof["trials"] = list(map(stage.cap.fingerprint,self.trials))
        with self.assertRaises(ledger.LedgerError):
            self.admit(2)

    def test_no_pilot_or_reused_trial(self):
        self.proof["independent_pilot_accepted"] = False
        with self.assertRaises(ledger.LedgerError):
            self.admit(2)
        self.proof["independent_pilot_accepted"] = True
        self.trials[1] = self.trials[0]
        with self.assertRaises(ledger.LedgerError):
            self.admit(2)

    def test_reject_nonconcurrent_or_uncertain_evidence(self):
        a = dict(link_down_ms=100, link_up_ms=1000, duty_start_ms=190, duty_end_ms=900)
        b = dict(link_down_ms=115, link_up_ms=970, duty_start_ms=200, duty_end_ms=940)
        self.assertEqual(common_interval([a,b],10),[125,960])
        for other in [dict(b,link_down_ms=450,duty_start_ms=500),dict(b,link_down_ms=1100),
                      dict(b,duty_end_ms=965),dict(b,duty_end_ms=190)]:
            with self.assertRaises(ledger.LedgerError):
                common_interval([a,other],10)

    def test_altered_or_reordered_evidence(self):
        self.trials[0]["duty_audit"]["observed_heights"].reverse()
        self.proof["trials"] = list(map(stage.cap.fingerprint,self.trials))
        with self.assertRaises(ledger.LedgerError):
            self.admit(2)

    def test_same_key_in_either_family_or_same_public_identity(self):
        a = {"role":"a","operator":"alice","transport":"leaf","credentials":["x","y"]}
        b = {"role":"b","operator":"bob","transport":"peer","credentials":["u","v"]}
        self.assertEqual(s.unique_members([[a],[b]]),2)
        for k in a:
            copy = dict(b)
            copy[k] = ["x","v"] if k == "credentials" else a[k]
            with self.assertRaises(ledger.LedgerError):
                s.unique_members([[a],[copy]])

    def test_flexible_sizing(self):
        self.assertEqual(s.Profile(4, 103, 7, 8, 9, 15).count,230)
        for value in (3,0,1,True):
            with self.assertRaises(ledger.LedgerError):
                s.Profile(value)

    def test_missing_disjoint_or_skipped_draw(self):
        p = s.Profile(2,9,4,5,5,5)
        roles = list(p.roles(0))
        draws = [{"epoch":i+1,"outgoing":r,"incoming":q} for i,(r,q) in enumerate([
            (roles[:4],roles[4:]),(roles[4:],roles[:4]),(roles[:4],roles[4:]),
            (roles[4:],roles[:5]),(roles[:5],roles[4:])])]
        plan = dict(eligible=roles, last_epoch=5, rotations=draws, missing=[],disjoint=True,disjoint_required=True)
        anchor = codec.digest("nine-member-test", 1)
        summary = {"root": anchor, "count": len(roles)}
        excluded = s.validator_registry.outgoing_ordinals(summary, roles, draws[1]["outgoing"])
        entropy = dict(selection_epoch=2, committee_size=4, registry=summary, parent=anchor,
                       seed="a7" * 32, policy=anchor)
        plan.update(chain_id=anchor, standby_draw=dict(entropy=entropy, excluded=list(excluded),
                                                     ranks=sorted(set(range(9)) - set(excluded))))
        self.assertEqual(s.check_draw(p,0,plan),(9,True))
        for key in ("excluded", "ranks"):
            wrong = deepcopy(plan)
            wrong["standby_draw"][key].reverse()
            with self.assertRaises(ledger.LedgerError):
                s.check_draw(p,0,wrong)
        with self.assertRaises(ledger.LedgerError):
            s.check_draw(p,0,dict(plan,standby_draw=None))
        for bad in [dict(plan,rotations=draws[:-1]),dict(plan,disjoint=False),dict(plan,missing=[roles[0]])]:
            with self.assertRaises(ledger.LedgerError):
                s.check_draw(p,0,bad)


class NativeSettlement(TestCase):
    def test_genuine_signed_ring_both_decisions_and_keyless_recovery(self):
        roles = [s.Profile(2,9).roles(i) for i in range(2)]
        crypto = ledger.OpenSSLCrypto()
        fixtures = [c.fixture(crypto,SimpleNamespace(endpoints={
            role:SimpleNamespace(pin=sha256(role.encode()).hexdigest()) for role in group}),group[:4])
                    for group in roles]
        root, geneses = fed.partition([x[0] for x in fixtures],rotating=True)
        chains = [c.StandardNativeLedger(g) for g in geneses]
        history = RotatingFederationHistory(chains[0],receipt_budget=6)
        history.bind(chains[1])
        for g in geneses:
            history.add_source(g)
        events = []
        class Peer:
            def __init__(self,i):
                self.chain, self.keys, self.slot = chains[i], fixtures[i][1], i
                self.refusals = []
            def collect(self, tx, label):
                body = self.chain.prepare_block([tx])
                voters = sorted(self.chain._state["validators"])
                signatures = {role:wallet.sign_message(crypto,self.keys[role],self.chain.finality_message(body))
                              for role in voters}
                block = {"body":body,"certificate":{k:signatures[k] for k in voters[:self.chain.quorum]}}
                row = {"height":body["height"], "parent":self.chain.tip, "proposal":ledger.block_id(body),
                       "included":sorted(block["certificate"]), "scheduled":voters,
                       "without_matching_application_duty":[], "performed_outbox":signatures}
                verify_votes(self.chain,{"native_block":block},row)
                bad = deepcopy(row)
                bad["performed_outbox"].pop(voters[-1])
                with test.assertRaises(ledger.LedgerError):
                    verify_votes(self.chain,{"native_block":block},bad)
                self.chain.commit(block)
                events.append((self.slot,block))
                return block
            def submit(self,tx):
                try:
                    self.chain.prepare_block([tx])
                except ledger.LedgerError as error:
                    return {"accepted":False,"reason":str(error)}
                return {"accepted":True}
            def record_refusal(self,label,result):
                self.refusals.append(label)
        test=self
        peers=[Peer(i) for i in range(2)]
        reserved=[p.collect(s.reservation(p.chain,p.keys),"reserve") for p in peers]
        for peer in peers:
            peer.collect(peer_transfer(peer),"isolated")
        self.assertEqual(fed.reconcile(chains,root)["in_transit"],40)
        for i,b in events:
            history.append(i,b)
        decisions=[]
        for i,peer in enumerate(peers):
            decide(peer,reserved[1-i],None,True)
            decisions.append([b for _,b in events[-2:]])
            for b in decisions[-1]:
                history.append(i,b)
        for i,peer in enumerate(peers):
            decide(peer,reserved[i],decisions[1-i],False)
            self.assertEqual(len(peer.refusals),4)
        balance=fed.reconcile(chains,root)
        self.assertEqual(balance["entitlements"],dict(settled=2,refunded=2,claimed=0,pending=0,cancelled=0))
        self.assertEqual((balance["supply"],balance["spendable"],balance["in_transit"]),(2000,2000,0))
        fresh=RotatingFederationHistory(c.StandardNativeLedger(geneses[0]),receipt_budget=6)
        for g in geneses:
            fresh.add_source(g)
        for i,b in events:
            fresh.append(i,b)
        self.assertEqual([fresh._sources[i].tip for i in range(2)],[c.tip for c in chains])
        self.assertEqual(fed.reconcile(list(fresh._sources.values()),root),balance)


def peer_transfer(peer):
    return c.payment(peer.chain,peer.keys,1)
