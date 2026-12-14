"""Disposable native TEST profile only. No financial admission or private inputs."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import (atomic_continuity as ac, codec, crypto, financial_gate,
                           founder_authority as fa, founder_continuity as fc, ledger, wallet)
from qualification.unified_rules import StandardNativeLedger
from tests import test_founder_authority as office


class AtomicOffice(TestCase):
    @classmethod
    def setUpClass(cls):
        office.FounderAuthorityTests.setUpClass()
        f = office.FounderAuthorityTests()
        f.charter()
        f.keys, f.policies = dict(f.keys), dict(f.policies)
        f.genesis[fa.FIELD].update(schema=fc.ATOMIC, continuity_book={}, continuity_charter=
                                   financial_gate.document_commitment(Path("docs/dynasty-charter.md").read_bytes()))
        assert fc.CHARTER == "continuity_charter"
        cls.source = f
        cls.first = cls.make_book(ac.origin(f.genesis), "a", f.founder, 1, opening=True)
        f.genesis[fa.FIELD][ac.BOOK] = cls.first
        cls.genesis = f.genesis

    @classmethod
    def make_book(cls, anchor, prefix, holder, start, opening=False, omit=None):
        f = cls.source
        plans, proofs = [], []
        duration = getattr(cls, "opening_duration", 40) if opening else 40
        roles = [("p","succession"),("a","succession"),("r","recovery"),("s","stewardship")]
        for name, mode in roles:
            if name == omit:
                continue
            key = prefix + name
            for n in (key, key+"w", key+"l"):
                if n not in f.keys:
                    f.keys[n] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                    f.policies[n] = ledger.make_policy(f.keys[n].values())
            plans.append(dict(mode=mode, identity=holder if name == "r" else key, policy=f.policies[key],
                              events=sorted(fc.EVENTS[mode]), priority=int(name=="a"), evidence=f.evidence,
                              witness_policy=f.policies[key+"w"], post_window_witness_policy=f.policies[key+"l"],
                              payment_intents=[],not_before=start,through_height=start+duration))
        root = ac.challenge(anchor,plans)
        for i, plan in enumerate(plans):
            key = prefix + ("r" if plan["mode"] == "recovery" else plan["identity"][-1])
            m = ac.message(root,"accept",i)
            proofs.append(dict(recipient=f.sign(key,m), witness=f.sign(key+"w",m),
                               post_window_witness=f.sign(key+"l",m)))
        book = dict(plans=plans,acceptances=proofs)
        if opening:
            book.update(holder=f.sign(holder,ac.message(root,"holder")),governors=f.approvals(ac.message(root,"governors")))
        return book

    def setUp(self):
        f = self.f = office.FounderAuthorityTests()
        f.genesis = deepcopy(self.genesis)
        f.keys, f.policies = self.source.keys, self.source.policies

    def plans(self):
        return self.f.chain.state[fa.FIELD][fc.FIELD]["designations"]

    def find(self, name):
        return next(k for k,v in self.plans().items() if v["identity"] == name)

    def transfer(self, nominee, event, prefix, *, omit=None, wrong=None, defect=False):
        f = self.f
        d = self.find(nominee)
        displaced = sorted(i for i,p in self.plans().items()
                           if event in p["events"] and p["priority"] < self.plans()[d]["priority"])
        signer = f.chain.state[fa.FIELD]["identity"] if event == "retirement" else nominee+"w"
        payload = dict(decision=fc.ACTIVATE,parent=f.chain.tip,designation=d,event=event,
                       evidence=f.evidence,displaced=displaced,fallback_evidence=f.evidence if displaced else None,
                       continuity_book={})
        body = f.chain.transaction(fa.KIND,f.chain.state[fa.FIELD]["identity"],payload)
        payload[ac.BOOK] = self.make_book(ac.handoff(body),prefix,nominee,f.chain.height+2,omit=omit)
        if defect:
            payload[ac.BOOK]["acceptances"][0]["recipient"] = {}
        f.keys.update({k:v for k,v in self.source.keys.items() if k not in f.keys})
        return f.control(payload,signed_by=wrong or signer,proof_by=nominee,committee=True)

    def replay(self):
        f = self.f
        with patch.object(crypto.OpenSSLCrypto,"sign",side_effect=AssertionError("signing during replay")):
            r = StandardNativeLedger(f.genesis,type(f.crypto)())
            for block in f.blocks:
                r.commit(block)
            self.assertEqual(f.chain.state_commitment(),r.state_commitment())
            self.assertEqual(f.chain.tip,r.tip)
            self.assertEqual(10**18,sum(x["balance"] for x in r.state["accounts"].values()))
            return r

    def test_three_handoffs_interruption_and_conservation(self):
        f = self.f
        self.assertEqual(4,len(self.plans()))
        self.assertTrue(ac.covered(f.chain.state[fa.FIELD],1))
        f.certify(f.spending_envelope(f.payment(amount=12)))
        f.decide("veto",f.payment(payee="payee-1"))
        old = f.chain.state[fa.FIELD]
        private = f.chain.state["accounts"]["founder"]
        for generation, (name,event,prefix) in enumerate([("aa","death","b"),("bp","permanent-incapacity","c"),
                                                            ("cp","retirement","d")],2):
            before = set(self.plans())
            original = f.sign
            incumbent = f.chain.state[fa.FIELD]["identity"]
            def watched(key, message):
                if event != "retirement":
                    self.assertNotEqual(key,incumbent)
                return original(key,message)
            with patch.object(f,"sign",side_effect=watched):
                tx = self.transfer(name,event,prefix)
                proposal = f.chain.prepare_block([tx])
                self.assertLess(len(codec.canonical(proposal)),f.chain.block_body_budget)
                self.assertEqual(before,set(self.plans()))
                f.chain = self.replay()
                f.certify(tx)
            a = f.chain.state[fa.FIELD]
            self.assertEqual((generation,name),(a["generation"],a["identity"]))
            self.assertTrue(ac.covered(a,f.chain.height+1))
            self.assertFalse(before.intersection(self.plans()))
            self.assertEqual(private,f.chain.state["accounts"]["founder"])
            for k in ["vetoes","reserve_mandates","suspended"]:
                self.assertEqual(old[k],a[k])
            f.assert_refused(f.control({"decision":"resume"},signed_by=incumbent),"signature")
        self.replay()

    def test_genesis_missing_consent_or_changed_terms_never_starts(self):
        for mutation in ("recipient","governors","charter","holder","witness","late"):
            g = deepcopy(self.genesis)
            b = g[fa.FIELD][ac.BOOK]
            if mutation=="governors":
                b["governors"].popitem()
            elif mutation=="charter":
                g[fa.FIELD][fc.CHARTER]=self.f.evidence
            elif mutation=="holder":
                b["holder"]={}
            else:
                b["acceptances"][1]["post_window_witness" if mutation=="late" else mutation]={}
            with self.subTest(mutation=mutation), self.assertRaises(ledger.LedgerError):
                StandardNativeLedger(g,self.f.crypto)
        with self.assertRaisesRegex(ledger.LedgerError,"independently retained"):
            financial_gate.verify_new_launch(self.f.chain,dict(schema=financial_gate.DYNASTY_POLICY),{})

    def test_incomplete_signed_handoff_cannot_partially_install(self):
        f = self.f
        d = self.find("ap")
        f.assert_refused(f.activate_designation(d,"apw","ap",event="death"),"continuity activation")
        f.assert_refused(self.transfer("ap","death","b",omit="a"),"primary and alternate")
        f.assert_refused(self.transfer("ap","death","b",defect=True),"possession")
        valid = self.transfer("ap","death","b")
        for field in ("proof","approvals","signatures"):
            bad = deepcopy(valid)
            bad[field] = {}
            f.assert_refused(bad,"governor|possession|signature")
        for role in ("governor-0","as","apl","aa"):
            f.assert_refused(self.transfer("ap","death","b",wrong=role),"signature")
        bad = deepcopy(valid)
        bad["body"]["payload"][ac.BOOK]["plans"][0]["through_height"] += 1
        f.assert_refused(bad,"signature")
        self.assertEqual(0,f.chain.height)
        self.assertEqual(4,len(self.plans()))

    def test_dispute_resolution_does_not_transfer(self):
        f = self.f
        d = self.find("ap")
        f.certify(f.continuity_decision(fc.HOLD,d,"apw",case=None,event="death"))
        case = f.chain.state[fa.FIELD][fc.FIELD]["dispute"]["case"]
        f.assert_refused(self.transfer("ap","death","b"),"certified resolution")
        f.assert_refused(f.continuity_decision(fc.RESOLVE,d,"aaw",case=case),"signature")
        f.certify(f.continuity_decision(fc.RESOLVE,self.find("aa"),"aaw",case=case))
        self.assertEqual(f.founder,self.replay().state[fa.FIELD]["identity"])
        f.certify(self.transfer("ap","death","b"))
        self.assertEqual("ap",self.replay().state[fa.FIELD]["identity"])

    def test_steward_restores_and_loss_rekeys_without_inheritance(self):
        f = self.f
        sid = self.find("as")
        f.certify(f.activate_designation(sid,"asw","as",event="temporary-incapacity"))
        f.assert_refused(f.control({"decision":"suspend"},signed_by="as"),"undisputed")
        f.assert_refused(self.transfer("ap","retirement","b"),"restored active holder")
        f.certify(f.continuity_decision(fc.RESTORE,sid,"asw",recipient=f.founder,case=sid))
        ri = self.find(f.founder)
        f.certify(f.activate_designation(ri,"arw","ar",event="credential-compromise"))
        f.assert_refused(f.control({"decision":"resume"}),"signature")
        a = self.replay().state[fa.FIELD]
        self.assertEqual((a["identity"],a["generation"]),(f.founder,2))
        self.assertEqual(2,len(self.plans()))
        self.assertFalse(ac.covered(a,f.chain.height+1))
        f.certify(self.transfer("ap","death","b"))
        self.assertTrue(ac.covered(self.replay().state[fa.FIELD],f.chain.height+1))

    def test_dynamic_debt_survives_holder_death_and_settles_once(self):
        from tests import test_dynamic_sov_roster as roster
        from cryptogenesis import roster_funding as funding
        from qualification.native_history import NativeHistory
        from contextlib import closing
        roster.DynamicSovRosterTests.setUpClass()
        r = roster.DynamicSovRosterTests()
        self.addCleanup(r.doCleanups)
        r.setUp()
        r.funded_profile(through=40)
        r.genesis[funding.FIELD] = funding.CUMULATIVE_PROFILE
        r.genesis["name"] = self.genesis["name"]
        g = r.genesis[fa.FIELD]
        g.update(schema=fc.ATOMIC,continuity_book={},continuity_charter=self.genesis[fa.FIELD][fc.CHARTER])
        f = self.f
        f.founder = g["identity"]
        root = ac.origin(r.genesis)
        book = self.make_book(root,"z",f.founder,1)
        pin = ac.challenge(root,book["plans"])
        book["holder"] = r.sign(f.founder,ac.message(pin,"holder"))
        book["governors"] = {v:r.sign(v,ac.message(pin,"governors")) for v in f.governors[:3]}
        g[ac.BOOK] = book
        r.chain = StandardNativeLedger(r.genesis,r.fixture.crypto)
        f.chain, f.keys, f.certify = r.chain, {**self.source.keys,**r.keys}, r.certify
        private = deepcopy(f.chain.state["accounts"]["founder"])
        r.change(r.reserve_support(r.add_scope(),"validator-3",due=5,amount=12),
                 incoming="entrant",payee="new-payee")
        claim, terms = next(iter(f.chain.state[funding.FIELD]["outstanding"].items()))
        survivors = [v for v in f.chain.state["validators"] if v != "validator-3"]
        r.change(r.scope({"kind":"retire","operator":"validator-3"},survivors))
        r.certify(r.reserve_transfer(5,payee="new-payee"))
        f.decide("veto",r.reserve_transfer(1,payee="alternate-payee")["body"])
        r.founder_control({"decision":"suspend"})
        m = deepcopy(f.reserve_mandate("network-security"))
        tx = self.transfer("za","death","y")
        r.certify(tx)
        self.assertEqual({claim:terms},f.chain.state[funding.FIELD]["outstanding"])
        self.assertTrue(ac.covered(f.chain.state[fa.FIELD],f.chain.height+1))
        self.assertEqual(m,f.reserve_mandate("network-security"))
        f.assert_refused(r.reserve_transfer(12,liability=claim),"suspension")
        r.certify(f.control({"decision":"resume"}))
        f.assert_refused(r.reserve_transfer(1,payee="alternate-payee"),"veto")
        r.certify(r.reserve_transfer(12,liability=claim))
        self.assertEqual(1,f.chain.state[funding.FIELD]["settled_count"])
        self.assertEqual(35,f.reserve_mandate("network-security")["spent_atoms"])
        self.assertEqual(private,f.chain.state["accounts"]["founder"])
        with patch.object(crypto.OpenSSLCrypto,"sign",side_effect=AssertionError("reader signed")):
            with closing(NativeHistory(r.genesis,r.chain.chain_id,lambda h: codec.loads(r.seals[h-1]),
                                       retain_blocks=False)) as reader:
                rebuilt,_ = reader.advance(r.chain.height,r.chain.tip)
                self.assertEqual(r.chain.state_commitment(),rebuilt.state_commitment())

    def test_rotation_and_revocation_do_not_install_a_replacement(self):
        f = self.f
        before = set(self.plans())
        rotation = dict(decision="rotate",identity=f.founder,evidence=f.evidence,
                        policy=dict(f.policies["rotated-founder"],version=2))
        f.certify(f.control(rotation,proof_by="rotated-founder"))
        self.assertEqual(before,set(self.plans()))
        for name in ("ap","aa"):
            d = self.find(name)
            f.certify(f.control(dict(decision=fc.REVOKE,parent=f.chain.tip,designation=d),
                                signed_by="rotated-founder"))
            f.assert_refused(f.activate_designation(d,name+"w",name,event="death"),
                             "no matching certified continuity designation")
        a = self.replay().state[fa.FIELD]
        self.assertEqual((a["identity"],a["generation"]),(f.founder,2))
        self.assertFalse(ac.covered(a,f.chain.height+1))
        self.assertEqual(2,len(self.plans()))

    def test_death_at_first_eligible_height_and_again_immediately(self):
        f = self.f
        for prefix,person in (("m","ap"),("n","mp")):
            tx = self.transfer(person,"death",prefix)
            f.certify(tx)
            self.assertTrue(ac.covered(f.chain.state[fa.FIELD],f.chain.height+1))
        self.assertEqual(2,f.chain.height)
        self.assertEqual("mp",self.replay().state[fa.FIELD]["identity"])

    def test_live_admission_restart_and_round_seal(self):
        from contextlib import closing
        from tempfile import TemporaryDirectory
        from qualification.live_admission import MAX_MIGRATION_BYTES, TransferQueue, _wire_intent
        from qualification.wallet_journey import SealingFixture
        from qualification.unified_network import verify_certified

        f = self.f
        tx = self.transfer("ap", "death", "u")
        wire = _wire_intent(tx, governed=True, standard=True)
        self.assertGreater(len(wire), MAX_MIGRATION_BYTES)
        legacy = deepcopy(tx)
        legacy["body"]["payload"]["decision"] = "rotate"
        with self.assertRaisesRegex(ledger.LedgerError, "size bound"):
            _wire_intent(legacy, governed=True, standard=True)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "queue.db"
            with closing(TransferQueue(path, f.chain, governed=True)) as queue:
                bad = deepcopy(tx)
                bad["approvals"] = {}
                with self.assertRaises(ledger.LedgerError):
                    queue.admit(f.chain, bad)
                self.assertEqual(queue.pending(), [])
                self.assertTrue(queue.admit(f.chain, tx)["accepted"])
            with closing(TransferQueue(path, f.chain, governed=True)) as queue:
                queue.prune(f.chain)
                self.assertEqual(codec.loads(queue.broadcast()), [tx])
                fixture = SealingFixture(f.chain, f.validators, f.keys)
                fixture.include(queue.pending()[0])
                sealed = codec.canonical(fixture.seals[0])
                self.assertLess(len(sealed), f.chain.round_envelope_budget)
                with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("reader signed")):
                    resumed = verify_certified(f.chain, codec.loads(sealed))
                self.assertEqual(resumed.state_commitment(), fixture.ledger.state_commitment())
                self.assertEqual(resumed.state[fa.FIELD]["identity"], "ap")
                queue.prune(resumed)
                self.assertEqual(queue.pending(), [])

    def test_founding_review_then_predecessor_ratification_and_successor_rule(self):
        from tests.test_sov_constitution import ConstitutionalFoundingTests

        ConstitutionalFoundingTests.setUpClass()
        r = ConstitutionalFoundingTests()
        self.addCleanup(r.doCleanups)
        r.setUp()
        base, _, path, record = r.chartered_founder_genesis()
        f = self.f
        f.genesis = base.genesis
        f.founder = r.founder_policy["identity"]
        f.genesis[fa.FIELD].update(schema=fc.ATOMIC, continuity_book={})
        root = ac.origin(f.genesis)
        book = self.make_book(root, "q", f.founder, 1)
        f.keys = {**self.source.keys, **r.keys}
        pin = ac.challenge(root, book["plans"])
        book.update(holder=f.sign(f.founder, ac.message(pin, "holder")),
                    governors=f.approvals(ac.message(pin, "governors")))
        f.genesis[fa.FIELD][ac.BOOK] = book

        def verify():
            approval = r.sign(f.chain, r.budget(f.chain))
            return financial_gate.verify_new_launch(
                f.chain, r.policy, approval, release_sha=r.release, topology_sha256=r.topology,
                at_unix=r.clock, founding_package=r.package,
                continuity_pin=codec.digest("financial-activation", approval["statement"]))

        with self.assertRaisesRegex(ValueError, "exact initial designations"):
            verify()
        record["designation"] = codec.digest("sovereign.initial-continuity-book.v1", book)
        path.write_bytes(codec.canonical(record))
        self.assertIsNotNone(verify().founding_decisions.continuity_adoption_id)

        def proposal(change, *, bind=False):
            c = f.chain.state[fa.FIELD][fc.FIELD]
            payload = dict(decision="amend_continuity", parent=f.chain.tip, state_root=f.chain.state_commitment(),
                           predecessor=c["instrument"], revision=c["revision"] + 1,
                           instrument=codec.digest("amendment-fixture", change), change=change, evidence=f.evidence)
            if bind:
                payload["signers"] = dict(governors=sorted(f.governors[:3]), reviewers=sorted(r.authorities[:3]),
                                          participants=sorted(f.validators[:3]))
            body = f.chain.transaction(fa.KIND, f.founder, payload, valid_for=1)
            proof = {"policy": r.policy}
            for role, names in (("participants", f.validators), ("reviewers", r.authorities)):
                proof[role] = {n: f.sign(n, ac.amendment_message(body, role)) for n in names[:3]}
            return ledger.envelope(body, f.sign(f.founder, fa.message(body)), proof, f.approvals(fa.message(body)))

        for change in ("issue", "confiscate", "succeed", "separate-resolution"):
            f.assert_refused(proposal(change), "outside the admitted")
        first = proposal("bind-ratifiers")
        for role in ("participants", "reviewers"):
            bad = deepcopy(first)
            bad["proof"][role].popitem()
            f.assert_refused(bad, "quorum|validator")
        from qualification.live_admission import _wire_intent
        _wire_intent(first, governed=True, standard=True)
        f.certify(first)
        f.assert_refused(proposal("separate-resolution"), "continuity amendment")
        second = proposal("separate-resolution", bind=True)
        bad = deepcopy(second)
        bad["proof"]["participants"].popitem()
        f.assert_refused(bad, "exact ratifying sets")
        _wire_intent(second, governed=True, standard=True)
        f.certify(second)
        d = self.find("qp")
        f.certify(f.continuity_decision(fc.HOLD, d, "qpw", case=None, event="death"))
        case = f.chain.state[fa.FIELD][fc.FIELD]["dispute"]["case"]
        f.assert_refused(f.continuity_decision(fc.RESOLVE, d, "qpw", case=case), "separate enrolled witness")
        f.certify(f.continuity_decision(fc.RESOLVE, self.find("qa"), "qaw", case=case))
        f.certify(self.transfer("qp", "death", "x"))
        rebuilt = self.replay().state[fa.FIELD]
        self.assertEqual(rebuilt[fc.FIELD]["revision"], 2)
        self.assertTrue(rebuilt[fc.FIELD]["separate_resolution"])
        self.assertEqual(rebuilt["identity"], "qp")
