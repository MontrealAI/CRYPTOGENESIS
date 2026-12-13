"""No job, worker, draw, keys, live registration, or qualification credit."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from qualification import committee_rotation_campaign as live
import combined_service, combined_250 as adapter
import exact_controller as controller
import exact_io
import exact_ladder as exact
import first_join
import successor_capacity as sc


class Service(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.native=self.root/"stage-250"/"native"
        self.native.parent.mkdir()
        self.req=json.loads((adapter.HERE/"exact-request.json").read_bytes())
        self.old=dict(sc.recovery_projection(),prior=self.req["previous"])
        self.fresh=adapter.price(self.old)
        self.plan=dict(request=self.req,projection=self.fresh,stage=exact.geometry(250),
                       host=dict(run=60000000099,attempt=1),hold=[])
        self.env=dict(EXACT_N="250",GITHUB_RUN_ID="60000000099")

    def pin(self):
        b=json.dumps(self.plan).encode()
        (self.root/"stage-plan.json").write_bytes(b)
        self.env["PLAN_SHA256"]=sha256(b).hexdigest()

    def test_still_unarmed(self):
        with patch.dict(os.environ,self.env),self.assertRaisesRegex(ValueError,"no outstanding fresh"):
            with adapter.entry(self.native,live):
                self.fail()

    def test_stale_projection(self):
        self.plan["projection"]=self.old
        self.pin()
        with patch.object(controller,"request",return_value=self.req),patch.dict(os.environ,self.env):
            with self.assertRaisesRegex(ValueError,"unpriced"):
                with adapter.entry(self.native,live):
                    self.fail()

    def test_envelope(self):
        self.assertEqual((self.old["projected_cpu_seconds"],self.old["comparable_host_seconds"]),(62747,19095))
        self.assertEqual((self.fresh["projected_cpu_seconds"],self.fresh["comparable_host_seconds"]),(99329,25776))
        self.assertEqual(self.fresh["proof_bytes"],self.old["proof_bytes"])
        self.assertGreater(self.fresh["working_bytes"],self.old["working_bytes"])
        self.assertGreater(self.fresh["staging_replay_bytes"],self.old["staging_replay_bytes"])
        with self.assertRaises(ValueError):
            adapter.price(self.fresh)

    def test_unchanged_reader_and_fresh_plan(self):
        h=dict(run=60000000099,attempt=1,busy_fraction=0.0,available_kib=15000000,
               free_bytes=90000000000,effective_cores=4,sampled_at=101,stop_at=20333,
               free_inodes=10000000,fd_soft=10240,spare_tasks=3000)
        def plan(proj):
            return exact.budget(self.req,proj,h,"a"*40,"b"*40)
        self.assertFalse(plan(self.old)["hold"])
        self.assertEqual(plan(self.fresh)["deficits"]["additional_campaign_seconds"],5544)
        with self.assertRaises(ValueError):
            plan(dict(self.fresh,projected_cpu_seconds=1))

    def test_held_or_changed(self):
        with patch.dict(os.environ,self.env):
            for p in [dict(self.plan,hold=["time"]),dict(self.plan,host=dict(run=1,attempt=1)),
                      dict(self.plan,host=dict(run=60000000099,attempt=2)),
                      dict(self.plan,stage=exact.geometry(256))]:
                with self.assertRaises(ValueError):
                    adapter.check(p,self.req)

    def test_bad_plan_pin(self):
        self.pin()
        self.env["PLAN_SHA256"]="0"*64
        with patch.object(controller,"request",return_value=self.req),patch.dict(os.environ,self.env):
            with self.assertRaisesRegex(ValueError,"combined plan mismatch"):
                with adapter.entry(self.native,live):
                    self.fail()

    def test_binding_unwinds_on_exception(self):
        # Stub only the admission result and inner runner. The real outer
        # adapter must have selected the fork family BEFORE the runner enters.
        original=first_join.pool_type
        self.pin()
        @contextmanager
        def inert(native,campaign):
            self.assertIs(campaign,live)
            self.assertIs(first_join.pool_type,combined_service.combined_pool)
            yield
        with patch.object(controller,"request",return_value=self.req),patch.dict(os.environ,self.env),patch.object(exact_io,"producer",inert):
            with self.assertRaisesRegex(RuntimeError,"stop before draw"):
                with adapter.entry(self.native,live):
                    raise RuntimeError("stop before draw")
            with self.assertRaises(FileExistsError):
                with adapter.entry(self.native,live):
                    self.fail()
        self.assertIs(first_join.pool_type,original)

    def test_successor_does_not_use_250(self):
        @contextmanager
        def inert(native,campaign):
            yield
        with patch.dict(os.environ,EXACT_N="256"),patch.object(exact_io,"producer",inert),patch.object(combined_service,"trial") as probe:
            with adapter.entry(self.native,live):
                probe.assert_not_called()


if __name__=="__main__":
    unittest.main()
