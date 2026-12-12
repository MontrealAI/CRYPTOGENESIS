"""Signed, synthetic, in-memory gate tests. No operators or site credit."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import json
import subprocess
import sys

from cryptogenesis import codec, history_renewal, ledger, wallet

HERE = Path(__file__).resolve().parents[1]/"scripts/scale_test/receipts/site-49"
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import site_reader as reader
    import verify_site as verify

fp = reader.op.FP


class SiteChecks(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = ledger.OpenSSLCrypto()
        cls.template, cls.keys = history_renewal._fixture_policy(
            codec.digest("test", "preflight"), 1, ledger.PQ_ONLY_ALGORITHMS, cls.backend)
        cls.template.pop("chain_id")

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.rules = json.loads(reader.PINS.read_bytes())
        self.manifest = dict(admission_sha256=fp("plan"), run_id="synthetic",
                             pools=[dict(slot=i, chain_id=x["checkpoint"]["chain_id"])
                                    for i,x in enumerate(self.rules["retained"])])
        self.route = dict(from_slot=0, to_slot=1, recovery_route=True)
        self.plan = dict(self.rules["build"], run_id="synthetic", valid_from_ms=1,
                         expires_ms=50000, clock_uncertainty_ms=2, verification_until_ms=60000,
                         witness_policies=[self.template,self.template], intersite=[self.route])
        hosts = [dict(pool_ids=[i],reserved_from_ms=1,reserved_until_ms=60000) for i in (0,1)]
        self.plan["verified"] = dict(hosts=[fp(h) for h in hosts])
        wallet.write_json(self.path/"hosts.json",hosts)
        self.arm = dict(trial="route-preflight", slot=0, receiver_slot=1, offsite_copy_confirmed=True,
                        outside_failed_site=True, fresh_caches=True, prepositioned_bytes=0, remote_from_receiver=True,
                        verification_until_ms=60000, plan_sha256=reader.cold.digest(reader.PINS),
                        reader_sha256=reader.cold.digest(HERE/"site_reader.py"), route_sha256=fp(self.route),
                        armed_ms=50,store_bytes=100)
        for key in ("attempt","survivor","failed_provider","outside_clock","custody","storage"):
            self.arm[key+"_sha256"] = fp(key)
        self.arm.update({k:self.rules["retained"][0][k] for k in ("pin","checkpoint","isolated_tip")})
        self.args = SimpleNamespace(arm=self.path/"arm.json",trial="route-preflight",
                                    admission=self.path, admission_pin=self.manifest["admission_sha256"],
                                    attempt=fp("attempt"),wheel=self.path/"wheel")

    def signed(self, kind, value):
        return [{name:wallet.sign_message(self.backend, pair, reader.r.message(kind,self.manifest,i,value))
                 for name,pair in list(self.keys.items())[:2]} for i in range(2)]

    def verify_arm(self, kind="site-arm-route-preflight", partial=False):
        signatures = self.signed(kind,self.arm)
        if partial:
            next(iter(signatures[1].values())).pop(ledger.PQ_ONLY_ALGORITHMS[1])
        wallet.write_json(self.args.arm,dict(manifest=self.manifest, observed=self.arm, approvals=signatures))
        self.args.arm_pin = reader.cold.digest(self.args.arm)
        with patch.object(reader.stage, "admit", return_value=(self.plan,SimpleNamespace(pools=2,members=49),{"slots":[]})), \
             patch.object(reader.op,"verify_install"), patch.object(reader.stage.site_preflight,"fresh"):
            return reader.verify_arm(self.args,self.rules)

    def test_pinned_source_and_dual_approval(self):
        self.assertEqual(self.verify_arm(), (self.plan,self.arm))

    def test_one_family_missing(self):
        with self.assertRaises(ValueError):
            self.verify_arm(partial=True)

    def test_wrong_signature_context(self):
        with self.assertRaises(ValueError):
            self.verify_arm("site-arm-site-loss")

    def test_provider_cannot_survive_its_own_loss(self):
        self.arm["survivor_sha256"] = self.arm["failed_provider_sha256"]
        with self.assertRaisesRegex(ValueError,"separate route"):
            self.verify_arm()

    def test_no_prepositioned_copy(self):
        self.arm["prepositioned_bytes"] = 1
        with self.assertRaisesRegex(ValueError,"separate route"):
            self.verify_arm()

    def test_signed_different_fixture_refused(self):
        self.arm["pin"] = self.rules["retained"][1]["pin"]
        with self.assertRaisesRegex(ValueError,"retained control"):
            self.verify_arm()

    def test_charged_setup_and_durable_receipt(self):
        self.args.output = self.path/"measured"
        self.args.output.mkdir()
        self.args.confirmation = self.path/"confirmation.json"
        self.args.backup = self.path/"standin"
        self.args.entered_ns = 300
        self.args.arm_pin = fp("arm")
        self.arm["pin"] = dict(archive_bytes=7, bytes=10, archive_sha256=fp("archive"))
        confirm = dict(time_ms=100,monotonic_ns=100,arm_sha256=self.args.arm_pin,
                       trial=self.args.trial, provider_unavailable=True,attempt_sha256=self.args.attempt)
        confirm.update({k:self.arm[k] for k in ("outside_clock_sha256","survivor_sha256","failed_provider_sha256")})
        wallet.write_json(self.args.confirmation,confirm)
        def recover(source,dest,request):
            dest.mkdir()
            (dest/"received.zip").write_bytes(b"fixture")
            wallet.write_json(dest/"outcome.json",dict(checkpoint=request["checkpoint"], native_signer=False))
            return dict(complete=True,reference=False,offline_unavailable_copy=False,
                        elapsed_ns=28_000_000_000, phases_ns=dict.fromkeys(reader.cold.STEPS,4_000_000_000))
        space = SimpleNamespace(f_bavail=1000000,f_frsize=4096)
        def call(end):
            self.result={"phases_ns":{}}
            with patch.object(reader,"verify_arm",return_value=(self.plan,self.arm)), \
                 patch.object(reader,"monotonic_ns",side_effect=[1000000100, end]), \
                 patch.object(reader.op,"now",return_value=30100), patch.object(reader.op,"storage"), \
                 patch.object(reader.os,"statvfs",return_value=space), patch.object(reader.cold,"recover",side_effect=recover):
                reader.measure(self.args,self.rules,self.result)
        call(30000000100)
        self.assertEqual(self.result["phases_ns"]["dispatch"],1000000000)
        self.assertEqual(self.result["phases_ns"]["receipt_readback"],1000000000)
        self.assertTrue(self.result["reader_complete"])
        self.args.output = self.path/"late"
        self.args.output.mkdir()
        with self.assertRaisesRegex(ValueError,"late"):
            call(30000000101)
        self.assertEqual(self.result["elapsed_ns"],30000000001)
        self.assertTrue((self.args.output/"verified-receipt.json").exists())

    def test_site_evidence_checks(self):
        result = subprocess.run(["node",str(HERE/"test_site_checks.cjs")],check=True,capture_output=True)
        self.assertEqual(json.loads(result.stdout),dict(synthetic_only=True,valid_controls=2,rejected=44,live_credit=0))

    def test_missing_admission_fails_closed(self):
        with self.assertRaises(subprocess.CalledProcessError):
            verify.arithmetic(dict(admission=dict(network="TEST",incremental_spend_cents=1)))
