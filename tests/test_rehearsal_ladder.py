"""Disposable public TEST packets. No host, booking, witness or operator is established."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec, history_renewal, ledger, wallet
from qualification import federation_rehearsal as drill
from qualification.federation_schedule import Profile
from scripts.scale_test import federation_stage as stage, rehearsal as r
from tests.test_federation_capacity import host

fp = r.FP


class Rehearsal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = ledger.OpenSSLCrypto()
        cls.policy, cls.keys = history_renewal._fixture_policy(
            codec.digest("test", "pending"), 1, ledger.PQ_ONLY_ALGORITHMS, cls.backend)
        cls.policy.pop("chain_id")

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.profile = Profile(2, members=49)
        hosts = []
        for i in range(2):
            pin = lambda s: fp([i, s])
            hosts.append(dict(host(f"host-{i}", i), pool_count=2, operators_per_pool=49, run_id="offline-test",
                measured_at_ms=800, measurement_valid_until_ms=4000,
                reserved_from_ms=900, reserved_until_ms=9000,
                site_acceptance_sha256=pin("site"), exclusive_custody_sha256=pin("custody"),
                administrator_sha256=pin("admin"), operator_group_sha256=pin("group"),
                journal_custody_sha256=pin("journals"), storage_allocation_sha256=pin("storage"),
                exclusive_journals=True, exclusive_signers=True, net_relay_bps=3000,
                available_workspace_bytes=7058329600 + 3000000,
                measured_per_pool=dict(sample_sha256=pin("profile"), whole_cpu_millicores=4000,
                    duty_cpu_millicores=4100, peak_pss_kib=3000000, workspace_growth_bytes=5900000000,
                    relay_peak_bps=3000, restore_ms=800, campaign_ms=7000, reserve_recovery_ms=1000)))
        self.hosts = hosts
        self.plan = dict(network="TEST", profile=asdict(self.profile), contract=r.contract(self.profile),
            incremental_spend_cents=0, existing_authorized=True, run_id="offline-test",
            same_installed_build_verified=True, exclusive_custody_confirmed=True,
            source="a"*40, tree="b"*40, valid_from_ms=1000, expires_ms=9000, clock_uncertainty_ms=2,
            wheel_sha256=fp("fixture-wheel"), provider_sha256=fp("fixture-provider"),
            witness_policies=[deepcopy(self.policy) for _ in range(2)],
            verified=dict(separate_witness_accepted=True, noncompeting_allocation=True,
                independent_sites_accepted=True, protected_custody_accepted=True,
                no_billable_overage=True, witness_administrator_sha256=fp("witness"),
                witness_acceptance_sha256=fp("approval"), deployment_sha256=fp("deployment"),
                deployment_approved=True, exclusive_stage=True))

    def admit(self):
        self.plan["verified"]["hosts"] = list(map(fp, self.hosts))
        value = json.dumps(self.plan).encode()
        (self.base / "admission.json").write_bytes(value)
        (self.base / "hosts.json").write_text(json.dumps(self.hosts))
        with patch.object(stage, "source_identity", return_value=("a"*40, "b"*40)):
            return stage.admit(self.base, sha256(value).hexdigest())[2]

    def test_exact_slot_cost_and_zero_authority(self):
        result = self.admit()
        self.assertEqual(len(result["slots"]), 2)
        self.assertEqual(result["required"][0], dict(cpu_millicores=6600, pss_kib=4197304,
            workspace_bytes=7061329600, free_floor_bytes=268435456, relay_bps=3000, duration_ms=8000))
        self.assertNotIn("stage_pass", result)

    def test_profile_ladder_is_only_a_rehearsal(self):
        for n in (2, 4, 8):
            contract = r.contract(Profile(n, members=49))
            self.assertEqual((contract["identities"], contract["duties_total"]), (49*n, 1578*n))
            spec = contract["rule"]
            self.assertEqual([spec[k] for k in ("reserve", "pause_parent", "disjoint_cutover", "duty_first",
                                              "duty_last", "exit", "claim", "cancel", "settle", "refund")],
                             [91, 93, 96, 100, 415, 416, 417, 418, 419, 420])
        for p in (Profile(10, members=49), Profile(2, members=49, epochs=159), Profile(2),
                  Profile(2, members=49, committee=6)):
            with self.assertRaises(ValueError):
                r.contract(p)
        self.assertEqual(Profile(4, members=196).members, 196)

    def test_two_separate_sites_even_with_new_pins(self):
        for name in ("host_id", "site_acceptance_sha256", "exclusive_custody_sha256", "administrator_sha256",
                     "operator_group_sha256", "journal_custody_sha256", "storage_allocation_sha256", "pool_ids"):
            with self.subTest(name=name), patch.dict(self.hosts[1], {name: self.hosts[0][name]}):
                with self.assertRaises(ValueError):
                    self.admit()
        self.hosts.pop()
        with self.assertRaises(ValueError):
            self.admit()

    def test_capacity_freshness_and_cost(self):
        for field, value in (("reserved", False), ("reserved_until_ms", 8999), ("reserved_from_ms", 1001),
                             ("incremental_spend_cents", 1), ("net_relay_bps", 2999),
                             ("measurement_valid_until_ms", 999), ("available_cpu_millicores", 6599),
                             ("available_workspace_bytes", 7061329599), ("available_pss_kib", 4197303),
                             ("exclusive_journals", False), ("exclusive_signers", False), ("operators_per_pool", 100)):
            with self.subTest(field=field), patch.dict(self.hosts[1], {field:value}):
                with self.assertRaises(ValueError):
                    self.admit()
        for field, value in (("campaign_ms", 7001), ("restore_ms", 1001), ("relay_peak_bps", 0),
                             ("peak_pss_kib", 4194305), ("whole_cpu_millicores", 6301),
                             ("duty_cpu_millicores", 6301), ("workspace_growth_bytes", r.GROWTH+1)):
            with self.subTest(field=field), patch.dict(self.hosts[1]["measured_per_pool"], {field:value}):
                with self.assertRaises(ValueError):
                    self.admit()

    def test_noncompeting_build_and_witness(self):
        v = self.plan["verified"]
        for key in ("separate_witness_accepted", "noncompeting_allocation", "no_billable_overage",
                    "independent_sites_accepted", "exclusive_stage", "protected_custody_accepted"):
            with patch.dict(v, {key:False}), self.assertRaises(ValueError):
                self.admit()
        with patch.dict(v, witness_administrator_sha256=self.hosts[0]["administrator_sha256"]):
            with self.assertRaises(ValueError):
                self.admit()
        with patch.dict(self.plan, source="c"*40), self.assertRaises(ValueError):
            self.admit()
        self.plan["contract"]["rule"]["duty_last"] -= 1
        with self.assertRaises(ValueError):
            self.admit()

    def test_stage_cannot_skip_or_borrow_credit(self):
        p = Profile(4, members=49)
        prev = dict(profile=asdict(self.profile), stage_pass=True, network="TEST", production_authorized=False,
                    val_b_credit=False, contract=r.contract(self.profile), distinct_performers=98,
                    pools=[dict(slot=i, scheduled=49, live=49, performers=49, included=48, duties=1578,
                                backup_sha256=fp(["backup",i])) for i in range(2)],
                    common_interval_ms=[10, 20], capture_sha256=fp("capture"), schedule_manifest_sha256=fp("manifest"),
                    witness_sha256=fp("witness"), admission_sha256=fp("admission"))
        prev["replay"] = r.replay_commitment(prev, prev["capture_sha256"])
        def accepted(profile=p, approved=True):
            r.predecessor(profile, prev, dict(previous=fp(prev), independent_replay_accepted=approved,
                                             previous_replay_receipt_sha256=fp("witness")))
        accepted()
        with self.assertRaises(ValueError):
            accepted(Profile(8, members=49))
        with self.assertRaises(ValueError):
            accepted(approved=False)
        for k, bad in (("live", 48), ("performers", 48), ("scheduled", 50), ("duties", 1577), ("included", 0)):
            with patch.dict(prev["pools"][1], {k:bad}), self.assertRaises(ValueError):
                accepted()
        for k, bad in (("stage_pass",False), ("profile",asdict(Profile(2))), ("val_b_credit", True),
                       ("witness_sha256","0"*64), ("common_interval_ms",[20,10]), ("distinct_performers",97)):
            with patch.dict(prev, {k:bad}), self.assertRaises(ValueError):
                accepted()

    def test_dual_family_domain_and_replay_signatures(self):
        manifest = dict(admission_sha256=fp("test"), pools=[
            dict(slot=i, chain_id=codec.digest("test", i)) for i in range(2)])
        def approve(kind, value):
            return [{name: wallet.sign_message(self.backend, pair, r.message(kind, manifest, i, value))
                     for name, pair in list(self.keys.items())[:2]} for i in range(2)]
        approvals = approve("accepted", 123)
        self.assertEqual(len(r.attest(self.plan, manifest, "accepted", 123, approvals)), 6)
        for a in (approvals[::-1], approvals[:1], [approvals[0], approvals[0]]):
            with self.assertRaises(ValueError):
                r.attest(self.plan, manifest, "accepted", 123, a)
        for kind, when in (("accepted",124), ("isolated",123), ("replay",123)):
            with self.assertRaises(ValueError):
                r.attest(self.plan, manifest, kind, when, approvals)
        next(iter(approvals[0].values())).pop(ledger.PQ_ONLY_ALGORITHMS[1])
        with self.assertRaises(ValueError):
            r.attest(self.plan, manifest, "accepted", 123, approvals)
        output = dict(schedule_manifest_sha256=fp(manifest), admission_sha256=fp("test"), performers=98)
        replay = r.replay_commitment(output, fp("capture"))
        witness = dict(replay=replay, approvals=approve("replay", replay))
        wallet.write_json(self.base/"pool-0/native/site-ready.json", {"manifest":manifest})
        wallet.write_json(self.base/"independent-replay.json", witness)
        self.assertEqual(r.confirm(self.base,self.plan,output,replay)["witness_sha256"], fp(witness))
        output["performers"] -= 1
        with self.assertRaises(ValueError):
            r.confirm(self.base,self.plan,output,r.replay_commitment(output,fp("capture")))

    def test_subquorum_and_healthy_overlap(self):
        spec = drill.rule(self.profile)
        hold = dict(parent=dict(height=93, tip="a"), pending_tip="b", stopped=["a","b"],
                    remaining=["c","d","e"], lost_ms=100, restored_ms=200)
        runtime = lambda n:{k:dict(pid=n+i) for i,k in enumerate("ab")}
        paused = [None]*92 + [dict(tip="a",observed_at_ms=95,runtimes=runtime(10)),
                              dict(tip="b",observed_at_ms=220,runtimes=runtime(20))]
        payment = dict(height=94,observed_at_ms=175,submission_to_retention_ms=40)
        def check():
            r.fault_overlap(hold,[paused,[None]*93+[payment]], [dict(rotations=[dict(incoming=list("abcde"))])],5,spec)
        check()
        for k,bad in (("stopped",["b","c"]), ("pending_tip","a"), ("lost_ms",126), ("restored_ms",184)):
            with patch.dict(hold,{k:bad}), self.assertRaises(ValueError):
                check()
        paused[-1]["runtimes"] = runtime(10)
        with self.assertRaises(ValueError):
            check()
