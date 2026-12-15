"""Isolated v2 enrollment rehearsal. No activation, spending or production keys."""
import base64
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec, financial_gate,
                            founder_authority as fa, founder_continuity as fc, ledger,
                            multihost, panel_recovery_test as panel, reserve_mandates,
                            sov_constitution, wallet)
from qualification import founding_bootstrap as boot
from tests import test_chartered_machine as machine, test_event_cases as cases


class Opening(machine.MachineHandoff):
    def configure_origin(self, g):
        super().configure_origin(g)
        f, t = self.f, self.trial
        schedule = g[ct.OPENING] = g.pop(ct.FIELD)
        if getattr(self, "candidate", False):
            g[fa.FIELD][fc.CHARTER] = machine.legacy.V333_CHARTER
            # Three subsequent blocks for forum, certification, activation.
            schedule["minimum_heights"] = 3
            schedule["candidate_text"] = machine.legacy.V333_CONSTITUTION
            schedule["forum"] = {}
            for i in range(4):
                name = "forum" + str(i)
                f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                schedule["forum"][name] = ledger.make_policy(f.keys[name].values())
        holder = {k: g[fa.FIELD][k] for k in ("identity", "policy")}
        terms = dict(schema=sov_constitution.TERMS, allocation_accounts=f.allocations,
                     document=schedule.get("candidate_text", machine.legacy.CONSTITUTION))
        t.policy = dict(t.policy, founder=holder, monetary_terms=terms)
        g["financial_authority"] = financial_gate.policy_pin(t.policy)
        courts = dict(rules=f.evidence)
        for role in panel.COURTS:
            courts[role] = {}
            for i in range(4):
                name = role + str(i)
                f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                courts[role][name] = ledger.make_policy(f.keys[name].values())
        schedule.update(event_cases=True, joint_rulings=True,
                        panel_recovery=dict(review=t.policy, adjudication=courts))

    def setUp(self):
        super().setUp()
        f = self.f
        self.assertNotIn(ct.FIELD, f.genesis)
        self.assertTrue(f.chain.state[fa.FIELD][fc.FIELD]["joint_rulings"])
        self.assertTrue(ac.covered(f.chain.state[fa.FIELD], 1))
        with self.assertRaisesRegex(ledger.LedgerError, "ambiguous"):
            type(f.chain)(dict(f.genesis, continuity_test={}), f.crypto)
        bad = deepcopy(f.genesis)
        del bad[ct.OPENING]["panel_recovery"]["adjudication"]
        with self.assertRaises(ledger.LedgerError):
            type(f.chain)(bad, f.crypto)

    def enrollment(self, instruments, source):
        """A separate TEST comparison and a disposable, explicitly held SOV-shaped draft."""
        f, t = self.f, self.trial
        g = f.genesis
        def fresh():
            return ledger.make_policy(wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS).values())
        comparison = {k:dict(balance=v["balance"],policy=fresh()) for k,v in g["accounts"].items()}
        test = ledger.make_genesis(comparison, {k:fresh() for k in g["validators"]}, name="Disposable distinct TEST",
                                   governors={k:fresh() for k in g["governors"]}, validator_replacement=True,
                                   native_asset=dict(symbol="TEST", decimals=9), pq_only=True,
                                   native_rounds=True, sustained_rounds=True, native_fees=g["native_fees"])
        self.assertNotIn("financial_authority", test)
        entries, peers = [], {}
        for i, (name, policy) in enumerate(sorted(g["validators"].items())):
            row = dict(schema=multihost.REGISTRATION_SCHEMA, validator=name, policy=policy, port=9100+i)
            entries.append(dict(row, signatures=f.sign(name, multihost.REGISTRATION_DOMAIN+codec.canonical(row))))
            peers[name] = dict(port=row["port"], name="localhost", address="127.0.0.1",
                               pin=sha256(name.encode()).hexdigest())
        opening = dict(schema=boot.ATOMIC_ENROLLMENT, ceremony="disposable", network=g["name"],
                       allocation_accounts=f.allocations, account_policies={n:a["policy"] for n,a in g["accounts"].items()},
                       founder=t.policy["founder"], review_authorities=t.policy["authorities"],
                       governors=g["governors"], reserve_mandates=g[fa.FIELD][reserve_mandates.FIELD],
                       native_fees=g["native_fees"], validator_economics=g["validator_economics"],
                       registrations=entries, peers=peers, observer_pins=[sha256(b"observer").hexdigest()],
                       charter=g[fa.FIELD][fc.CHARTER], constitution=t.policy["monetary_terms"]["document"],
                       capability_profile={"scope":"offline-review"}, test_genesis=test,
                       continuity_book=g[fa.FIELD][ac.BOOK],
                       native_options={k:g[k] for k in ("native_compute","compute_admission","certified_time",ct.OPENING)})
        with TemporaryDirectory() as td:
            root = Path(td)
            path = root / "input.json"
            wallet.write_json(path, opening)
            boot._enrollment(path, {"id":"disposable","repository_release":{"tag":"sovereign-v3.3.3"}})
            # No immutable release ID exists. Exercise only the pre-publication readback.
            receipt = boot._make_genesis(root, opening, {"source":source}, instruments)
            self.assertEqual(codec.loads((root/"candidate.json").read_bytes())["genesis"], g)
            self.assertEqual(receipt["chain_id"], f.chain.chain_id)
            self.assertFalse(receipt["activation_checked"])
            return receipt, test

    def transitions(self):
        f, t = self.f, self.trial
        first = dict(vm=machine.legacy.VM, program=machine.signed.BOTH, policy=codec.digest("trial",machine.signed.BOTH),
                     accept=[255,255], refuse=[31,240])
        self.change([t.reviewers[0]], first, [31,240])
        # Produce the candidate after the original wallet checkpoint. Changing this bit
        # changes executable code, not an entry in a list of approved verifier names.
        bit = 1 << (int(sha256(codec.canonical(self.minimum)).hexdigest()[:8],16) % 8)
        a = 85 if bit & 85 else 170
        good = [a,255-a]
        expr = f"""(i32.and (i64.eq (call $r (i64.const 0)) (i64.const 2))
            (i32.and (i64.eq (i64.or (local.get $a) (local.get $b)) (i64.const 255))
            (i32.and (i64.eqz (i64.and (local.get $a) (local.get $b)))
            (i32.and (i64.ne (i64.and (local.get $a) (i64.const {bit})) (i64.const 0))
                     (i64.eq (i64.popcnt (local.get $a)) (i64.const 4))))))"""
        new = machine.executable(expr, "full disjoint equal partition", good, [255,255])
        self.wasm = base64.b64decode(new["program"]["module"])
        self.assertNotIn(new["program"]["module"].encode(), codec.canonical(f.genesis))
        self.assertFalse(machine.machine.evaluate(new, good[::-1]))
        self.assertFalse(machine.machine.evaluate(new,[bit,255-bit]))
        vote = machine.span_rule(t)
        unknown = dict(new, vm="uninstalled")
        terms = t.terms(vote, delay=7)
        terms.update(verification=unknown, reports=[255,255])
        terms.update(machine.machine.bindings(t.current(),vote,unknown,machine.signed.ROLES))
        t.reject(t.amendment("publish",terms),"unknown installed")
        self.change(vote, new, [255,255], turnover=True, counterexample=good)
        self.assertFalse(machine.machine.evaluate(first,good))
        self.assertTrue(machine.machine.evaluate(t.current()["verification"],good))
        third = machine.executable(machine.CLAIMS, "both claims", [17,13,30], [17,13,29])
        if getattr(self, "candidate", False):
            spec = dict(weights=[1, 1, -1], target=0)
            third = dict(third, vm=machine.machine.LINEAR, program=spec, policy=codec.digest("trial", spec))
        self.change([t.reviewers[1]],third,good,counterexample=[17,13,30])
        s = f.chain.state
        self.claims = [s["compute"]["jobs"][k]["escrow"] for k in ("earned","unused")]+[machine.native.locked_supply(s)]
        self.assertEqual(self.claims,[17,13,30])

    def events(self, prefix="b", conflict=False, gap=0, mixed=False):
        """Two exact matters with separate panels and a common certification boundary."""
        t, f = self.trial, self.f
        origin = f.chain.chain_id
        who = f.chain.state[fa.FIELD]["identity"]
        nominee = prefix+"p"
        backup = prefix+"a"
        a, b = t.office.find(nominee), t.office.find(backup)
        first, second = "death", "permanent-incapacity"
        x = cases.SeparateEvents()
        x.f, x.t = f, t
        x.ids = {first:a, second:b}
        start = f.chain.height
        def hold(key, witness, event):
            return f.continuity_decision(fc.HOLD, key, witness, case=None, event=event)
        t.seal(hold(a, nominee+"w", first))
        before = deepcopy(x.pending(first))
        t.reject(hold(a, nominee+"w", first), "distinct exact event")
        for _ in range(gap):
            t.seal(t.payment())
        t.seal(hold(b, backup+"w", second))
        self.assertEqual(before,x.pending(first))
        self.assertEqual(x.pending(second)["start"],start+2+gap)
        self.assertNotEqual(before["case"],x.pending(second)["case"])
        saved = deepcopy(t.current()["dispute"])
        if t.controller:
            self.controller.close()
            self.controller = t.controller = machine.Controller(self.db, f.genesis, self.minimum)
            f.chain = self.controller.ledger
        else:
            f.chain = t.office.replay()
        self.assertEqual(saved,t.current()["dispute"])
        old = f.chain.state["accounts"]["founder"]["balance"]
        t.seal(t.payment())
        self.assertLess(f.chain.state["accounts"]["founder"]["balance"],old)
        x.judge(second,[b] if conflict else [])
        self.assertEqual(before,x.pending(first))
        t.reject(t.office.transfer(nominee,first,"c"),"certified resolution")
        x.judge(first, sorted([a, b]) if mixed else [a])
        witness = "l" if gap or mixed else "w"
        def linked(swap=False):
            rows = {}
            for event, key in ((first,b),(second,a)):
                case = x.pending(event)
                final = case["review"]["final"]
                rows[event] = dict(case=case["case"],designation=key,
                                   evidence=final["receipt"],upheld=final["upheld"])
            if swap:
                rows[first]["evidence"] = rows[second]["evidence"]
            body = f.chain.transaction(fa.KIND,who,dict(decision=fc.RESOLVE,parent=f.chain.tip,
                                                        rulings=rows),valid_for=1)
            msg = fa.message(body)
            votes = {first:f.sign(backup+witness,msg),second:f.sign(nominee+witness,msg)}
            return ledger.envelope(body,votes,{},f.approvals(msg))
        t.reject(linked(True),"appellate")
        weak = linked()
        del weak["signatures"][second]
        t.reject(weak,"all resolution witnesses")
        t.seal(linked())
        h = f.chain.height
        clocks = t.current()["windows"]
        self.assertEqual(len(clocks),4)
        for event, matter in saved.items():
            for key, end in matter["eligible"].items():
                window = clocks[key+"/"+event]
                self.assertEqual(window["case"],matter["case"])
                self.assertEqual(window["until_height"],h+max(f.genesis[ct.OPENING]["minimum_heights"],end-matter["start"]))
                self.assertEqual(window["until_time"], t.now+10)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"],who)
        self.assertEqual(f.chain.chain_id,origin)
        if conflict:
            self.assertEqual(set(t.current()["conflicting_dispositions"]),{first,second})
            t.reject(t.office.transfer(nominee,first,"c"),"independent reconciliation")
            if getattr(self, "candidate", False):
                return self.certify_effect(who, nominee, backup, first, second, witness)
            t.seal(t.payment())
            self.assertEqual(t.office.replay().state[fa.FIELD]["identity"],who)
        else:
            self.assertEqual(clocks[b+"/"+second]["closed"],h)
            tx = t.office.transfer(nominee,first,"c")
            t.seal(tx)
            t.reject(tx,"stale")
            self.assertEqual(f.chain.state[fa.FIELD]["identity"],nominee)
            self.assertTrue(ac.covered(f.chain.state[fa.FIELD],f.chain.height+1))

    def test_incompatible_dispositions(self):
        self.events(prefix="a",conflict=True)

    def test_old_wallet_verifies_escrow_and_two_distinct_closures(self):
        super().test_old_wallet_verifies_escrow_and_two_distinct_closures()
        self.events()


class Candidate(Opening):
    """Review-only proposed v3.3.3, with a synthetic competent-forum assumption."""
    candidate = True

    def certify_effect(self, who, nominee, backup, first, second, witness):
        t, f = self.trial, self.f
        before = deepcopy(t.current()["windows"])
        effect = dict(cases=t.current()["conflicting_dispositions"],
                      generation=f.chain.state[fa.FIELD]["generation"], effect=first,
                      evidence=codec.digest("test-only-binding-decision", t.current()["linked_record"]))

        def certify(forum=False, **changes):
            payload = dict(decision=fc.RESOLVE, parent=f.chain.tip, reconciliation=dict(effect, **changes))
            body = f.chain.transaction(fa.KIND, who, payload, valid_for=1)
            msg = fa.message(body)
            votes = {first: f.sign(backup+witness, msg), second: f.sign(nominee+witness, msg)}
            if "retirement" in effect["cases"]:
                votes["retirement"] = f.sign(nominee+witness, msg)
            proof = {name: f.sign(name, panel.message(body, "forum"))
                     for name in sorted(f.genesis[ct.OPENING]["forum"])[:3]}
            if forum:
                return ledger.envelope(body, {}, proof, {})
            return ledger.envelope(body, votes, {}, f.approvals(msg))

        if len(effect["cases"]) == 3:
            pair = {k: effect["cases"][k] for k in (first, second)}
            t.reject(certify(forum=True, cases=pair), "exact live conflict")
        t.reject(certify(cases={}), "exact live conflict")
        t.reject(certify(generation=effect["generation"]+1), "exact live conflict")
        t.reject(certify(), "matching prior forum")
        weak = certify(forum=True)
        weak["proof"].popitem()
        t.reject(weak, "full panel quorum")
        if witness == "l":
            t.now += 10
        t.seal(certify(forum=True))
        if witness == "l":
            before = deepcopy(t.current()["windows"])
            self.assertEqual(before[t.office.find(backup)+"/"+second]["closed"], f.chain.height)
            self.assertIsNone(before[t.office.find(nominee)+"/"+first]["closed"])
            if len(t.current()["linked_record"][first]["upheld"]) > 1:
                self.assertEqual(before[t.office.find(backup)+"/"+first]["closed"], f.chain.height)
        self.assertEqual(t.current()["conflicting_dispositions"], effect["cases"])
        t.reject(t.office.transfer(nominee, first, "c"), "independent reconciliation")
        t.reject(certify(effect=second), "matching prior forum")
        t.reject(certify(forum=True), "separate binding")
        weak = certify()
        weak["signatures"].popitem()
        t.reject(weak, "all resolution witnesses")
        tx = certify()
        t.seal(tx)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], who)
        self.assertEqual(t.current()["last_reconciliation"]["decision"], effect)
        for k, row in before.items():
            expected = dict(row, closed=f.chain.height) if not k.endswith("/"+first) and row["closed"] is None else row
            self.assertEqual(t.current()["windows"][k], expected)
        t.reject(tx, "transaction has expired")
        t.seal(t.office.transfer(nominee, first, "c"))
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], nominee)
        self.assertTrue(ac.covered(f.chain.state[fa.FIELD], f.chain.height+1))

    def test_old_wallet_verifies_escrow_and_two_distinct_closures(self):
        machine.MachineHandoff.test_old_wallet_verifies_escrow_and_two_distinct_closures(self)
        self.events(conflict=True)


@unittest.skipUnless(machine.SUPPORTED, "isolated Linux Compute required")
class ReviewBoundaries(unittest.TestCase):
    def fixture(self, *, delayed=False, minimum=3):
        from qualification.chartered_controller import installed_host

        class Trial(Candidate):
            def configure_origin(self, g):
                super().configure_origin(g)
                g[ct.OPENING]["minimum_heights"] = minimum
                if delayed:
                    self.trial.fixture.opening_duration = 5
                    g[ct.OPENING]["minimum_heights"] = 1
                else:
                    g[ct.OPENING]["admission_host"] = installed_host()

        trial = Trial("test_incompatible_dispositions")
        self.addCleanup(trial.doCleanups)
        trial.setUp()
        return trial

    def test_expired_losing_opportunity_keeps_its_own_terminal_height(self):
        trial = self.fixture(delayed=True)
        trial.events(prefix="a", conflict=True, gap=4)
        self.assertEqual(trial.f.chain.height, 17)

    def test_host_requires_predecessor_and_a_separate_next_reader(self):
        from cryptogenesis import archive
        from qualification.chartered_controller import StandardCrypto, StandardNativeLedger, verify_host_segment

        trial = self.fixture()
        f, t = trial.f, trial.trial
        old = t.current()["admission_host"]
        new = codec.digest("test-only-host", old)
        vote = [t.reviewers[0]]
        verifier = dict(vm=machine.legacy.VM, program=machine.signed.BOTH,
                        policy=f.evidence, accept=[255, 255], refuse=[31, 240])
        terms = t.terms(vote)
        terms.update(verification=verifier, reports=[31, 240])
        terms.update(machine.machine.bindings(t.current(), vote, verifier, machine.signed.ROLES))
        handoff = dict(previous=old, installed=new, environment=f.evidence,
                       specification=f.evidence, equivalence=f.evidence)
        for bad in (dict(handoff, previous=new), dict(handoff, installed=old)):
            t.reject(t.amendment("publish", dict(terms, handoff=bad)), "current host")
        t.seal(t.amendment("publish", dict(terms, handoff=handoff)))
        key, = t.current()["pending"]
        t.seal(t.payment())
        t.now = t.current()["pending"][key]["notice"]
        t.seal(t.amendment("ratify", key))
        self.assertEqual(t.current()["admission_host"], old)
        t.seal(t.amendment("activate", key))
        self.assertEqual(t.current()["admission_host"], new)
        with TemporaryDirectory() as tmp:
            def check():
                path = Path(tmp) / str(f.chain.height)
                archive.write_archive(path, f.genesis, f.blocks, crypto=StandardCrypto(),
                                      ledger_type=StandardNativeLedger)
                return verify_host_segment(path, origin=f.chain.chain_id, tip=f.chain.tip)
            record = check()
            self.assertEqual(record["end"]["host"], new)
            self.assertEqual(record["reader"], old)
            # Exercise the actual proposal fence, not only a retrospective reader.
            from qualification.chartered_controller import HostProducer

            worker = HostProducer(origin=f.chain.chain_id, genesis=f.genesis)
            for block in f.blocks:
                body = block["body"]
                args = dict(parent=body["parent_hash"], timestamp=body["timestamp"])
                with self.assertRaisesRegex(ledger.LedgerError, "wrong proposal parent"):
                    worker.propose(body["transactions"], parent=None, timestamp=body["timestamp"])
                proposal = worker.propose(body["transactions"], **args)
                self.assertEqual(proposal, body)
                with self.assertRaisesRegex(ledger.LedgerError, "awaiting certificate"):
                    worker.propose(body["transactions"], **args)
                with self.assertRaisesRegex(ledger.LedgerError, "pending proposal"):
                    worker.certify(dict(block, body=dict(proposal, height=0)))
                end = worker.certify(block)
            self.assertEqual(end, record["end"])
            self.assertTrue(worker.retired)
            with self.assertRaisesRegex(ledger.LedgerError, "retired"):
                worker.propose([], parent=f.chain.tip, timestamp=t.now)
            with self.assertRaisesRegex(ledger.LedgerError, "successor installation"):
                HostProducer(origin=f.chain.chain_id, path=tmp, prior=record,
                             prior_pin=codec.digest("sovereign.test.handoff-receipt.v1", record),
                             reviewed=handoff)
            # An extended fixture history cannot be qualified by the old reader.
            t.seal(t.payment())
            with self.assertRaisesRegex(ledger.LedgerError, "successor installation required"):
                check()

    def test_successive_cases_still_require_a_binding_effect(self):
        self._successive()

    def test_same_holder_rotation_preserves_prior_case_generation(self):
        self._successive(rotate=True)

    def test_replaced_designation_does_not_discard_original_witness(self):
        self._successive(replace=True)

    def test_selected_event_preserves_a_live_primary_and_expired_alternate(self):
        from unittest.mock import patch
        challenge = ac.challenge

        def shorter_alternate(parent, plans):
            # Set the interval before the fixture certifies the opening book.
            for plan in plans:
                if plan["identity"] == "aa":
                    plan["through_height"] = 2
            return challenge(parent, plans)

        with patch.object(ac, "challenge", shorter_alternate):
            trial = self.fixture(delayed=True)
        trial.events(prefix="a", conflict=True, mixed=True)
        self.assertEqual(trial.f.chain.height, 13)

    def test_stewardship_hold_joins_without_extending_spending(self):
        class Trial(Opening):
            def configure_origin(self, g):
                super().configure_origin(g)
                self.trial.fixture.opening_duration = 5

        trial = Trial("test_incompatible_dispositions")
        self.addCleanup(trial.doCleanups)
        trial.setUp()
        t, f = trial.trial, trial.f
        x = cases.SeparateEvents()
        x.f, x.t = f, t
        events = {"death": ("ap", "aa"), "temporary-incapacity": ("as", "as")}
        for event, (name, _) in events.items():
            t.seal(f.continuity_decision(fc.HOLD, t.office.find(name), name+"w", case=None, event=event))
        for event in events:
            x.judge(event, [])
        rows = {}
        for event, (_, witness) in events.items():
            case = x.pending(event)
            rows[event] = dict(case=case["case"], designation=t.office.find(witness),
                               evidence=case["review"]["final"]["receipt"], upheld=[])
        payload = dict(decision=fc.RESOLVE, parent=f.chain.tip, rulings=rows)
        body = f.chain.transaction(fa.KIND, f.founder, payload, valid_for=1)
        msg = fa.message(body)
        votes = {event: f.sign(witness+"l", msg) for event, (_, witness) in events.items()}
        tx = ledger.envelope(body, votes, {}, f.approvals(msg))
        saved = deepcopy(x.pending("temporary-incapacity"))
        self.assertGreater(f.chain.height, t.office.plans()[t.office.find("as")]["through_height"])
        t.seal(tx)
        self.assertIsNone(t.current()["dispute"])
        self.assertEqual((saved["start"], saved["generation"], saved["eligible"]), (2, 1, {}))
        self.assertFalse(any(key.endswith("/temporary-incapacity") for key in t.current()["windows"]))
        self.assertIsNone(t.current()["stewardship"])
        self.assertEqual(t.office.replay().state, f.chain.state)

    def test_all_three_succession_dispositions_require_all_witnesses(self):
        self._successive(third=True)

    def _successive(self, *, rotate=False, replace=False, third=False):
        trial = self.fixture(minimum=30 if third else 3)
        t, f = trial.trial, trial.f
        first, second = "death", "permanent-incapacity"
        who = f.chain.state[fa.FIELD]["identity"]
        x = cases.SeparateEvents()
        x.f, x.t = f, t
        decisions = {}
        sequence = [(first, "ap", "aa"), (second, "replacement" if replace else "aa", "ap")]
        if third:
            sequence.append(("retirement", "aa", "ap"))
        for event, nominee, witness in sequence:
            if event == "retirement":
                # An earlier two-case determination is not authority over a third case.
                earlier = dict(cases=t.current()["conflicting_dispositions"],
                               generation=f.chain.state[fa.FIELD]["generation"], effect=first,
                               evidence=codec.digest("test-only-binding-decision", t.current()["linked_record"]))
                payload = dict(decision=fc.RESOLVE, parent=f.chain.tip, reconciliation=earlier)
                body = f.chain.transaction(fa.KIND, who, payload, valid_for=1)
                proof = {name: f.sign(name, panel.message(body, "forum"))
                         for name in sorted(f.genesis[ct.OPENING]["forum"])[:3]}
                t.seal(ledger.envelope(body, {}, proof, {}))
                self.assertEqual(t.current()["forum_effect"], earlier)
            key = t.office.find(nominee)
            t.seal(f.continuity_decision(fc.HOLD, key, nominee+"w", case=None, event=event))
            x.judge(event, [key])
            dispute = x.pending(event)
            row = dict(case=dispute["case"], evidence=dispute["review"]["final"]["receipt"], upheld=[key])
            t.seal(f.continuity_decision(fc.RESOLVE, t.office.find(witness), witness+"w", **row))
            designation = t.office.find(witness)
            plan = t.office.plans()[designation]
            resolution = {k: deepcopy(plan[k]) for k in
                          ("not_before", "through_height", "witness_policy", fc.POST_WINDOW_POLICY)}
            decisions[event] = dict(row, designation=designation, generation=dispute["generation"],
                                    resolution=resolution)
            self.assertIsNone(t.current()["dispute"])
            if event == first:
                self.assertNotIn("conflicting_dispositions", t.current())
                if rotate:
                    rotation = dict(decision="rotate", identity=f.founder, evidence=f.evidence,
                                    policy=dict(f.policies["rotated-founder"], version=2))
                    t.seal(f.control(rotation, proof_by="rotated-founder"))
                    self.assertEqual(f.chain.state[fa.FIELD]["generation"], 2)
                if replace:
                    from unittest.mock import patch
                    old = t.office.find("aa")
                    t.seal(f.control(dict(decision=fc.REVOKE, parent=f.chain.tip, designation=old)))
                    for name in ("replacement", "replacementw", "replacementl"):
                        f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                        f.policies[name] = ledger.make_policy(f.keys[name].values())
                    with patch.object(f, "certify", t.seal):
                        f.new_designation("replacement", "replacementw", "succession",
                                          sorted(fc.EVENTS["succession"]), priority=1,
                                          post_window_witness="replacementl")
                    self.assertNotIn(old, t.current()["designations"])
                    with self.assertRaisesRegex(ledger.LedgerError, "reserved"):
                        fa.protect_role_keys(f.chain.state, set(f.policies["aaw"]["keys"].values()))
                previous = deepcopy(t.current()["windows"])
                f.chain = t.office.replay()
        t.reject(t.office.transfer("ap", first, "b"), "independent reconciliation")
        self.assertEqual(t.current()["linked_record"], decisions)
        if third:
            self.assertNotIn("forum_effect", t.current())
            self.assertEqual(len(decisions), 3)
        for name, window in previous.items():
            self.assertEqual(t.current()["windows"][name], window)
        t.seal(t.payment())
        trial.certify_effect(who, "ap", "aa", first, second, "w")
        self.assertNotIn("linked_record", t.current())

    def test_separate_certification_while_another_case_awaits_judgment(self):
        trial = self.fixture()
        t, f = trial.trial, trial.f
        x = cases.SeparateEvents()
        x.f, x.t = f, t
        first, second = "death", "permanent-incapacity"
        a, b = t.office.find("ap"), t.office.find("aa")
        t.seal(f.continuity_decision(fc.HOLD, a, "apw", case=None, event=first))
        t.seal(f.continuity_decision(fc.HOLD, b, "aaw", case=None, event=second))
        pending = deepcopy(x.pending(second))
        for event, key, witness, upheld in ((first, b, "aaw", [a]), (second, a, "apw", [])):
            x.judge(event, upheld)
            case = x.pending(event)
            t.seal(f.continuity_decision(fc.RESOLVE, key, witness, case=case["case"],
                                         evidence=case["review"]["final"]["receipt"], upheld=upheld))
            if event == first:
                self.assertEqual(pending, x.pending(second))
                t.reject(t.office.transfer("ap", first, "b"), "certified resolution")
                window = deepcopy(t.current()["windows"][a+"/"+first])
        self.assertEqual(window, t.current()["windows"][a+"/"+first])
        self.assertNotIn("conflicting_dispositions", t.current())
        t.seal(t.office.transfer("ap", first, "b"))
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], "ap")
        self.assertNotIn("linked_record", t.current())
