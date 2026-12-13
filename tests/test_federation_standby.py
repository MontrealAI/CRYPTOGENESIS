"""Regression checks only. Old forecasts cannot be authorized retroactively."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import dynamic_roster_policy as roster, ledger, native_committee_handoff as election
from cryptogenesis import native_federation as fed, validator_registry as vr
from cryptogenesis import validator_registry_governance as managed
from qualification.federation_schedule import Profile
from scripts.scale_test import host_snapshot
from tests.test_validator_registry import record, registry, scope


class StandbySelection(TestCase):
    def test_preserved_overlaps_are_excluded_for_every_possible_compact_rank(self):
        # Old schedules lack the committed entropy. Do not infer a seed or rewrite a tip.
        old = json.loads((Path(__file__).parent / "fixtures/federation-overlap-48905549566.json").read_bytes())
        self.assertEqual([(r["pools"], r["slot"]) for r in old], [(4, 2), (8, 6)])
        for row, repeat in zip(old, ("p2-s68", "p6-s63"), strict=True):
            second = row["second"]
            self.assertEqual(set(second["incoming"]) & set(second["outgoing"]), {repeat})
            roles = Profile(row["pools"]).roles(row["slot"])
            ordered = sorted(roles, key=lambda role: sha256(role.encode()).digest())
            summary = {"count": len(roles), "root": scope()["parent"]}
            blocked = vr.outgoing_ordinals(summary, reversed(roles), second["outgoing"])
            eligible = [role for role in ordered if role not in second["outgoing"]]
            self.assertEqual(len(eligible), 95)
            self.assertEqual([ordered[vr._lift(i, blocked)] for i in range(95)], eligible)

    def test_exactly_one_draw_and_proof_order(self):
        tree = registry(record(i) for i in range(100))
        roles = [tree.prove(i)["member"]["role"] for i in range(100)]
        params = scope(epoch=2)
        excluded = (0, 1, 42, 98, 99)
        with patch.object(vr, "_unbiased_draw", wraps=vr._unbiased_draw) as pick:
            ranks = vr.committee_ordinals(tree.summary, 4, excluded=excluded, **params)
            self.assertEqual([c.args[2] for c in pick.call_args_list], [92, 93, 94, 95])
        self.assertFalse(set(excluded) & set(ranks))
        self.assertEqual(len(set(ranks)), 4)
        proofs = [tree.prove(i) for i in ranks]
        verify = lambda rows: vr.verify_committee(tree.summary, rows, size=4, minimum_domains=4,
                                                  excluded=excluded, **params)
        self.assertEqual([m["role"] for m in verify(proofs)], [roles[i] for i in ranks])
        for altered in ([tree.prove(0), *proofs[1:]], proofs[::-1]):
            with self.assertRaises(ValueError):
                verify(altered)

    def test_insufficient_or_malformed_standby_set(self):
        tree = registry(record(i) for i in range(8))
        for bad in ((0, 1, 2, 3, 4), (1, 1), (False,), (-1,), (8,), (4, 3), None):
            with self.subTest(excluded=bad), self.assertRaises(ValueError):
                vr.committee_ordinals(tree.summary, 4, excluded=bad, **scope(epoch=2))
        with self.assertRaises(ValueError):
            vr.outgoing_ordinals(tree.summary, ["v"] * 8, ["v"])

    def test_only_signed_test_policy_at_second_cutover_and_no_exited_member(self):
        profile = {fed.FIELD: {"profile": fed.ROTATING_PROFILE}}
        chain = SimpleNamespace(committee_test=True, _genesis=profile)
        tree = registry(record(i) for i in range(11))
        seats = [tree.prove(i)["member"]["role"] for i in range(11)]
        policy = {"eligibility_rules": election.STANDBY_RULE}
        state = {"validators": dict.fromkeys(seats[:5]), roster.FIELD: {"active": policy},
                 managed.FIELD: {k: {"exited": False} for k in seats},
                 election.FIELD: {"schema": managed.SCHEMA, "registry": tree.summary}}
        state[managed.FIELD]["retired"] = {"exited": True}
        self.assertEqual(election.exclusions(chain, state, 2), tuple(range(5)))
        for epoch in (1, 3, 160):
            self.assertEqual(election.exclusions(chain, state, epoch), ())
        for other in (SimpleNamespace(committee_test=False, _genesis=profile),
                      SimpleNamespace(committee_test=True, _genesis={})):
            self.assertEqual(election.exclusions(other, state, 2), ())
        policy["eligibility_rules"] = scope()["policy"]
        self.assertEqual(election.exclusions(chain, state, 2), ())


class CandidateObservations(TestCase):
    def test_visible_parent_limits_and_unknown_capacity_are_not_reservations(self):
        with TemporaryDirectory() as root:
            base = Path(root)
            child = base / "child"
            child.mkdir()
            (child / "cpu.max").write_text("max 100000")
            (base / "cpu.max").write_text("350000 100000")
            (base / "memory.max").write_text("8192")
            (base / "memory.current").write_text("4096")
            self.assertEqual(host_snapshot.ceilings([child, base], 8, 8000), (3500, 4))
        measurements = [{"cpu_millicores": cpu, "pss_kib": ram, "workspace_bytes": 6540517376}
                        for cpu, ram in [(8000, 4194303), (4000, 8000000)]]
        row = host_snapshot.report(0, measurements)
        self.assertEqual(row["per_pool_planning_budget"]["cpu_millicores"], 3519)
        self.assertEqual(row["cpu_consumption_ceiling_millicores"], 6300)
        self.assertEqual(row["shortfall_vs_planning_budget"],
                         {"cpu_millicores": 0, "pss_kib": 1, "workspace_bytes": 517812224})
        self.assertFalse(row["reserved"] or row["launch_authorized"])


class FirstDutyCoverage(TestCase):
    def test_single_pass_priority_then_full_population_across_sizes(self):
        for population, size in ((9, 4), (100, 5), (103, 9), (250, 6)):
            with self.subTest(population=population):
                tree = registry(record(i) for i in range(population))
                pending = set(range(population))
                first = vr.committee_ordinals(tree.summary, 4, **scope(epoch=2), excluded=tuple(range(5)))
                pending.difference_update(first)
                for step in range((population - 4 + size - 1) // size):
                    priority = tuple(sorted(pending))
                    params = dict(scope(epoch=step + 3), priority=priority)
                    ranks = vr.committee_ordinals(tree.summary, size, **params)
                    self.assertEqual(len(set(ranks)), size)
                    self.assertEqual(len(pending.intersection(ranks)), min(len(pending), size))
                    proofs = [tree.prove(i) for i in ranks]
                    vr.verify_committee(tree.summary, proofs, size=size, minimum_domains=4, **params)
                    pending.difference_update(ranks)
                self.assertFalse(pending)
                self.assertEqual(vr.committee_ordinals(tree.summary, size, **scope(epoch=160)),
                                 vr.committee_ordinals(tree.summary, size, priority=(), **scope(epoch=160)))

    def test_preserve_actual_unassigned_member_and_refuse_legacy_preview(self):
        from qualification.federation_schedule import check_draw
        path = Path(__file__).parent / "fixtures/federation-standby-99-of-100.json"
        self.assertEqual(sha256(path.read_bytes()).hexdigest(),
                         "dcd7a6c70f7522fab3b8bc19e841a76e1cf6fb440d41817496fdf68dfb7c0308")
        original = json.loads(path.read_bytes())
        self.assertTrue(original["disjoint"])
        self.assertEqual(original["missing"], ["p3-s11"])
        with self.assertRaisesRegex(ledger.LedgerError, "repeated assignment"):
            check_draw(Profile(4), 3, original)

    def test_priority_cannot_be_reordered_reused_or_conflict_with_cutover(self):
        tree = registry(record(i) for i in range(10))
        for supplied in ((1, 1), (3, 1), (True,), (10,), (-1,), [1]):
            with self.assertRaises(ValueError):
                vr.committee_ordinals(tree.summary, 4, priority=supplied, **scope(epoch=3))
        with self.assertRaises(ValueError):
            vr.committee_ordinals(tree.summary, 4, priority=(1,), excluded=(1,), **scope(epoch=2))


class NativeCoverageReplay(TestCase):
    def test_signed_handoffs_and_keyless_replay_match_the_single_preflight(self):
        from cryptogenesis import wallet
        from cryptogenesis.peer_tls import Endpoint
        from qualification import committee_rotation_campaign as c
        from qualification.federation_schedule import check_draw, reservation

        profile = Profile(2, members=11, epochs=6)
        crypto = ledger.OpenSSLCrypto()
        fixtures = []
        for i in range(2):
            roles = profile.roles(i)
            endpoints = {r: Endpoint("127.0.0.1", 15000+j, r+".test", sha256(r.encode()).hexdigest())
                         for j, r in enumerate(roles)}
            transport = c.CommitteeTestTransport(endpoints, [e.pin for e in endpoints.values()])
            data = c.fixture(crypto, transport, roles[:profile.founders], incremental_payees=True,
                             eligibility_rules=election.COVERAGE_RULE)
            fixtures.append((transport, data))
        _, geneses = fed.partition([f[1][0] for f in fixtures], rotating=True)
        chain, replay = [c.StandardNativeLedger(geneses[0], crypto) for _ in range(2)]
        tls, (_, keys, policies, evidence, records, population) = fixtures[0]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            roles = profile.roles(0)
            peer = SimpleNamespace(roles=roles, founding=roles[:profile.founders], private=root, keys=keys,
                                   chain=chain, archive=root, capture_duties=True, proof_cache=True, tls=tls)
            with patch.object(c, "token_hex", side_effect=[f"{n:064x}" for n in range(profile.epochs)]) as seeds:
                plan, _ = c.preflight(peer, policies, evidence, records, population, profile.epochs,
                                      profile.first_draw, True, profile.committee,
                                      before_rotations=lambda parent: reservation(parent, keys))
                self.assertEqual(seeds.call_count, profile.epochs)
            forecast = wallet.read_json(root / "rotation-preflight.json")
            self.assertEqual(check_draw(profile, 0, forecast), (profile.members, True))
            self.assertEqual(chain.height, 0)
            while chain.height < len(plan.tips)-1:
                tx = plan.intent(chain)
                body = chain.prepare_block([tx])
                validators = sorted(chain._state["validators"])
                signatures = {r: wallet.sign_message(crypto, keys[r], chain.finality_message(body))
                              for r in validators[:chain.quorum]}
                block = {"body": body, "certificate": signatures}
                chain.commit(block)
                replay.commit(block)
                plan.check(replay)
            self.assertEqual(replay.state, chain.state)
            self.assertEqual(chain._state[election.FIELD]["selection_epoch"], profile.epochs)


class RecordedSchedules(TestCase):
    def test_check_every_archived_schedule_without_making_another_draw(self):
        from qualification.federation_schedule import check_draw
        root = Path(__file__).resolve().parents[1]
        data = json.loads((root / "scripts/scale_test/receipts/federation-coverage-regression.json").read_bytes())
        self.assertEqual([s["pools"] for s in data["stages"]], [4, 8])
        self.assertEqual(data["live_performers"], 0)
        self.assertFalse(data["launch_authorized"])
        for stage in data["stages"]:
            profile = Profile(stage["pools"])
            self.assertEqual([r["slot"] for r in stage["rows"]], list(range(profile.pools)))
            for row in stage["rows"]:
                slot = row["slot"]
                roles = profile.roles(slot)
                prior = sorted(roles[:profile.founders])
                draws, seen, first_full = [], set(), None
                for epoch, indices in enumerate(row["incoming_slot_indices"], 1):
                    self.assertTrue(all(type(i) is int and 0 <= i < len(roles) for i in indices))
                    new = [roles[i] for i in indices]
                    draws.append(dict(epoch=epoch, outgoing=prior, incoming=new))
                    if epoch >= 3:
                        seen.update(prior)
                        if first_full is None and len(seen) == profile.members:
                            first_full = epoch
                    prior = new
                for field in ("epoch", "outgoing", "incoming"):
                    self.assertEqual(draws[1][field], row["second"][field])
                plan = dict(row, rotations=draws, eligible=sorted(roles), last_epoch=row["epochs"],
                            disjoint=True, disjoint_required=True)
                self.assertEqual(check_draw(profile, slot, plan), (100, True))
                self.assertEqual(first_full, row["first_full_duty_epoch"])
                self.assertEqual(first_full, 23)
                self.assertEqual(2 * sum(len(r["outgoing"]) for r in draws[2:]), 1578)
                self.assertIsNone(row["refusal"])
                fixed = f"offline-184:{stage['archive_sha256']}:{slot}:2"
                self.assertEqual(row["standby_draw"]["entropy"]["seed"], sha256(fixed.encode()).hexdigest())
