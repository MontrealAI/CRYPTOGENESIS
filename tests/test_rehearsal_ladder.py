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
                reserved_from_ms=900, reserved_until_ms=69000,
                site_acceptance_sha256=pin("site"), exclusive_custody_sha256=pin("custody"),
                operator_acceptance_sha256=pin("accepted"),
                administrator_sha256=pin("admin"), operator_group_sha256=pin("group"),
                journal_custody_sha256=pin("journals"), storage_allocation_sha256=pin("storage"),
                exclusive_journals=True, exclusive_signers=True, net_relay_bps=3000,
                available_workspace_bytes=7058329600 + 1951000000,
                measured_per_pool=dict(sample_sha256=pin("profile"), backup_bytes=500000000, whole_cpu_millicores=4000,
                    duty_cpu_millicores=4100, peak_pss_kib=3000000, workspace_growth_bytes=5900000000,
                    relay_peak_bps=3000, restore_ms=800, campaign_ms=7000, reserve_recovery_ms=61000)))
            hosts[-1]["support_reserve"]["archive"]["workspace_bytes"] = 950000000
            hosts[-1]["support_reserve"]["witness"]["workspace_bytes"] = 1000000000
        self.hosts = hosts
        self.plan = dict(network="TEST", profile=asdict(self.profile), contract=r.contract(self.profile),
            incremental_spend_cents=0, existing_authorized=True, run_id="offline-test",
            same_installed_build_verified=True, exclusive_custody_confirmed=True,
            source="a"*40, tree="b"*40, valid_from_ms=1000, expires_ms=69000, clock_uncertainty_ms=2,
            wheel_sha256=fp("fixture-wheel"), provider_sha256=fp("fixture-provider"),
            cold_protocol=r.live_contract(), verification_until_ms=72000,
            intersite=[dict(from_slot=i, to_slot=1-i, reservations=list(map(fp,(hosts[i],hosts[1-i]))),
                            verified_bytes=r.op.retained(i)["archive_bytes"],
                            archive_sha256=r.op.retained(i)["archive_sha256"],
                            storage=[h["storage_allocation_sha256"] for h in (hosts[i], hosts[1-i])],
                            intended_storage_verified=True, cold_read_verified=True, recovery_route=True,
                            zip_budget_bytes=450000000, unpacked_budget_bytes=500000000, store_budget_bytes=50000000,
                            source_read_us=500000, transfer_us=1000000, measured_at_ms=850,
                            physical_path_verified=True, rtt_us=[90,125,107], run_id="offline-test",
                            sample_sha256=fp(["sample",i])) for i in range(2)],
            witness_policies=[deepcopy(self.policy) for _ in range(2)],
            verified=dict(witness_backup_route_accepted=True, measured_links_accepted=True,
                domain_acceptances=[fp("domain0"),fp("domain1")],
                backup_retention_sha256=fp("retained"), separate_witness_accepted=True, noncompeting_allocation=True,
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
            workspace_bytes=9009329600, free_floor_bytes=268435456, relay_bps=3000, duration_ms=68000))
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
                             ("available_workspace_bytes", 9009329599), ("available_pss_kib", 4197303),
                             ("exclusive_journals", False), ("exclusive_signers", False), ("operators_per_pool", 100)):
            with self.subTest(field=field), patch.dict(self.hosts[1], {field:value}):
                with self.assertRaises(ValueError):
                    self.admit()
        for field, value in (("campaign_ms", 7001), ("restore_ms", 61001), ("reserve_recovery_ms", 29999), ("relay_peak_bps", 0),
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
                    cold_protocol=r.live_contract(), intersite=[dict(measured_bps=3000)],
                    pools=[dict(slot=i, scheduled=49, live=49, performers=49, included=48, duties=1578,
                                witness_cold=dict(witness_sha256=fp(["witness", i]),
                                                  archive_sha256=fp(["zip", i]), elapsed_ns=30000000000),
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
        target = dict(checkpoint=dict(height=420, tip="exact"), unavailable_role="role", slot=0)
        observed = dict(target=target, receiver_ready=True, source_only=True, time_ms=1200,
                        fresh_caches_verified=True, cache_observation_sha256=fp("cache"))
        packet = dict(observed=observed, approvals=approve("cold-armed", observed))
        r.check_arm(packet, target, self.plan, manifest, set(), 1204)
        with self.assertRaises(ValueError):
            r.check_arm(packet, target, self.plan, manifest, set(), 1203)
        with self.assertRaises(ValueError):
            r.check_arm(packet, dict(target, unavailable_role="other"), self.plan, manifest, set(), 1204)
        with patch.dict(observed, fresh_caches_verified=False):
            rejected = dict(observed=observed, approvals=approve("cold-armed", observed))
            with self.assertRaises(ValueError):
                r.check_arm(rejected, target, self.plan, manifest, set(), 1204)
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

    def test_measured_link_and_headroom(self):
        checked = self.admit()
        self.assertEqual(checked["hosts"][0]["headroom"], dict.fromkeys(r.cap.RESOURCES, 0))
        self.assertEqual([(row["measured_bps"], row["p50_rtt_us"], row["p95_rtt_us"])
                          for row in checked["intersite"]], [(r.op.retained(i)["archive_bytes"]*8,107,125) for i in (0,1)])
        self.assertEqual(checked["intersite"][0]["source_read_Bps"], 743663184)
        a, b = self.plan["intersite"]
        for key, bad in (("from_slot",1), ("to_slot",0), ("reservations",b["reservations"]),
                         ("measured_at_ms",799), ("measured_at_ms",1001), ("run_id","other-test"),
                         ("physical_path_verified",False), ("rtt_us",[]), ("rtt_us",[True]),
                         ("storage",b["storage"]), ("intended_storage_verified", False),
                         ("source_read_us",0), ("cold_read_verified",False), ("archive_sha256",b["archive_sha256"]),
                         ("transfer_us",30000000), ("recovery_route",False), ("zip_budget_bytes",370000000),
                         ("store_budget_bytes",50000001), ("unpacked_budget_bytes",499999999),
                         ("zip_budget_bytes",450000001),
                         ("verified_bytes",374), ("transfer_us",0), ("sample_sha256",b["sample_sha256"])):
            with self.subTest(key=key), patch.dict(a,{key:bad}), self.assertRaises(ValueError):
                self.admit()
        with patch.dict(self.plan, intersite=[a]), self.assertRaises(ValueError):
            self.admit()
        for key in ("measured_links_accepted", "witness_backup_route_accepted"):
            with patch.dict(self.plan["verified"], {key:False}), self.assertRaises(ValueError):
                self.admit()
        with patch.dict(self.plan["verified"], domain_acceptances=[fp("domain0")]*2), self.assertRaises(ValueError):
            self.admit()
        with patch.dict(self.hosts[0]["measured_per_pool"], backup_bytes=500000001), self.assertRaises(ValueError):
            self.admit()
        with patch.dict(self.plan, verification_until_ms=8999), self.assertRaises(ValueError):
            self.admit()
        with patch.dict(self.plan["cold_protocol"], max_elapsed_ms=30001), self.assertRaises(ValueError):
            self.admit()

    def test_authenticated_cold_proof_and_nanosecond_limit(self):
        manifest = dict(admission_sha256=fp("test"), pools=[
            dict(slot=i, chain_id=codec.digest("test", i)) for i in range(2)])
        cid = manifest["pools"][0]["chain_id"]
        start = dict(height=415, tip="base", chain_id=cid, state_root="first")
        terminal = dict(height=420, tip="terminal", chain_id=cid, state_root="last")
        pin = dict(backup_sha256=fp("inv"), archive_sha256=fp("zip"), archive_bytes=100, bytes=200)
        request = r.cold_request(self.plan, manifest, 0, pin, start, terminal, "role", 1500)
        outcome = dict(request=request, native_signer=False, checkpoint=terminal, prefix=start, feed_records=509)
        phases = dict.fromkeys(r.cold.STEPS, 1_000_000_000)
        phases["proof_verification"] += 22_990_000_000
        timing = dict(native_signer=False, complete=True, stage_pass=False, reference=False,
                      start_ms=1504, finished_ms=31494, elapsed_ns=29_990_000_000, phases_ns=phases,
                      outcome_sha256=sha256(codec.canonical(outcome)+b"\n").hexdigest(),
                      version=r.cold.VERSION, offline_unavailable_copy=False, seals_ns=2,
                      feed_ns=3, process_cpu_ns=5, feed_worker_cpu_ns=4)
        clock = dict(version=r.op.VERSION, start_ms=1500, finished_ms=31500, complete=True,
                     elapsed_ns=30_000_000_000, dispatch_ns=4_000_000, other_ns=6_000_000,
                     return_sha256=fp(dict(outcome=outcome, timing=timing)))
        witnessed = dict(provider_offline=True, fresh_isolated_process=True, remote_transfer=True,
                         operator=clock, prepositioned_bytes=0, cold_storage_verified=True,
                         durable_readback_verified=True, route_sha256=request["route_sha256"], target_slot=1,
                         checkpoint_verified=True, both_families_verified=True, intersite_payload_bytes=100,
                         path_observation_sha256=fp("path"), backup_available_until_ms=72000,
                         outcome=outcome, timing=timing)
        plan = self.plan
        def approve():
            return [[(name, wallet.sign_message(self.backend, pair, r.message("cold-recovery", manifest, i, witnessed)))
                     for name, pair in list(self.keys.items())[:2]] for i in range(2)]
        def signed():
            return dict(observed=deepcopy(witnessed), approvals=[dict(a) for a in approve()])
        def check(packet=None, members=()):
            return r.cold_evidence(packet or signed(),request,plan,manifest,set(members))
        self.assertEqual(check()["elapsed_ns"],30_000_000_000)
        with patch.dict(clock, elapsed_ns=30_000_000_001, other_ns=6_000_001), self.assertRaises(ValueError):
            check()
        packet = signed()
        packet["observed"]["timing"]["start_ms"] += 1
        with self.assertRaises(ValueError):
            check(packet)
        signer = next(iter(r.attest(plan,manifest,"cold-recovery",witnessed,signed()["approvals"])))
        with self.assertRaises(ValueError):
            check(members={signer})
        with patch.dict(timing, elapsed_ns=30_000_000_001), patch.dict(phases, transfer=1_000_000_001):
            with self.assertRaises(ValueError):
                check()
        for obj,k,bad in ((timing,"start_ms",1503), (timing,"finished_ms",31515),
                          (timing,"complete",False), (timing,"offline_unavailable_copy",True),
                          (timing,"reference",True), (timing,"outcome_sha256",fp("other")),
                          (timing,"phases_ns",dict(total=30_000_000_000)),
                          (clock,"return_sha256",fp("other")), (clock,"other_ns",5999999),
                          (clock,"start_ms",1501), (clock,"complete",False), (clock,"finished_ms",31512),
                          (witnessed,"intersite_payload_bytes",99), (witnessed,"route_sha256",fp("other")),
                          (witnessed,"target_slot",0), (witnessed,"prepositioned_bytes",1),
                          (witnessed,"both_families_verified",False), (witnessed,"checkpoint_verified",False),
                          (witnessed,"cold_storage_verified",False), (witnessed,"durable_readback_verified",False),
                          (witnessed,"remote_transfer",False), (witnessed,"fresh_isolated_process",False),
                          (witnessed,"backup_available_until_ms",59000), (witnessed,"provider_offline",False)):
            with self.subTest(key=k), patch.dict(obj, {k:bad}), self.assertRaises(ValueError):
                check()

    def test_keyless_transport_whitelist_and_fault_evidence(self):
        root = self.base/"source"
        (root/"seals"/"00000001").mkdir(parents=True)
        (root/"verified-feed").mkdir()
        (root/"genesis.json").write_text("{}")
        (root/"operator-journal").write_bytes(b"never transfer")
        (root/"verified-feed"/"genesis-0.json").write_text("{}")
        (root/"seals"/"00000001"/"manifest.json").write_text("{}")
        archive = self.base/"archive.zip"
        pin = r.cold.pack(root, archive)
        dest = self.base/"readback"
        r.cold.unpack(archive, dest, pin)
        self.assertFalse((dest/"operator-journal").exists())
        with self.assertRaises(ValueError):
            r.cold.unpack(archive, self.base/"altered",dict(pin,bytes=pin["bytes"]+1))
        (root/"verified-feed"/"extra.json").write_text("{}")
        with self.assertRaises(ValueError):
            r.cold.pack(root, self.base/"extra.zip")
        request = dict(pin=pin, version=r.cold.VERSION, checkpoint=dict(height=420))
        with self.assertRaises(ValueError):
            r.cold.recover(self.base/"missing.zip", self.base/"failure", request)
        self.assertFalse(wallet.read_json(self.base/"failure"/"timing.json")["complete"])
        with self.assertRaises(FileExistsError):
            r.cold.recover(archive, self.base/"failure", request)
        with self.assertRaises(ValueError):
            r.cold.recover(archive, self.base/"wrong-source",request,missing_provider=self.base/"missing")

    def test_live_route_covers_exact_causal_prefixes(self):
        from scripts.scale_test.offline_relay_backup import route
        for slot in (0,1):
            stream = route(slot)
            self.assertEqual(len(stream),len(set(stream)))
            self.assertEqual(len(stream),509)
            self.assertEqual(stream[-2:],[833,834])
            for i in (0,1):
                seen = [j-i*416 for j in stream if 416*i < j <= 416*(i+1)]
                self.assertEqual(seen,list(range(1,92 if i==slot else 417)))
            self.assertEqual(stream[0],(1-slot)*416+1)
            self.assertEqual(stream[91],slot*416+1)
        for x in (2,True,-1):
            with self.assertRaises(ValueError):
                route(x)

    def test_cold_gate_preserves_timed_transfer_rejections(self):
        payload = self.base/"payload"
        payload.write_bytes(b"fixture")
        request = dict(pin=dict(archive_bytes=7, archive_sha256=fp("different")),
                       version=r.cold.VERSION,checkpoint=dict(height=420))
        with self.assertRaisesRegex(ValueError,"substituted"):
            r.cold.recover(payload,self.base/"substituted",request)
        record = wallet.read_json(self.base/"substituted"/"timing.json")
        self.assertFalse(record["complete"])
        self.assertEqual(set(record["phases_ns"]),{"backup_access"})
        self.assertFalse(record["stage_pass"])
        with self.assertRaisesRegex(ValueError,"offline"):
            r.cold.recover(payload,self.base/"serial",request,True)

    def test_pipelined_seal_cannot_choose_its_parent(self):
        expected = [{"height":1, "parent":"a"}, {"height":2, "parent":"b"}]
        def decode(folder):
            h = int(folder.name)
            return expected[h-1], h
        def parent(h):
            return {"height":h+1, "parent":"ab"[h]}
        with patch.object(r.cold.c.proof_components,"anchor",side_effect=parent), \
             patch.object(r.cold.c,"verify_certified",side_effect=lambda h, seal: h+1) as verify, \
             patch.object(r.cold,"decode_seal",side_effect=decode):
            self.assertEqual(r.cold.verify_prefix(self.base,0,2),2)
            self.assertEqual(verify.call_count,2)
            for idx, key, bad, calls in ((1,"parent","elsewhere",1),(0,"height",True,0)):
                verify.reset_mock()
                with patch.dict(expected[idx], {key:bad}), self.assertRaises(ValueError):
                    r.cold.verify_prefix(self.base,0,2)
                self.assertEqual(verify.call_count,calls)
            with patch.object(r.cold.c,"verify_certified",side_effect=ValueError("invalid native vote")):
                with self.assertRaisesRegex(ValueError,"invalid native vote"):
                    r.cold.verify_prefix(self.base,0,2)
