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
        measurements = [{"cpu_millicores": cpu, "pss_kib": ram, "workspace_bytes": 5442297856}
                        for cpu, ram in [(8000, 4194303), (4000, 8000000)]]
        row = host_snapshot.report(0, measurements)
        self.assertEqual(row["shortfall_vs_planning_budget"],
                         {"cpu_millicores": 2300, "pss_kib": 1, "workspace_bytes": 0})
        self.assertFalse(row["reserved"] or row["launch_authorized"])
