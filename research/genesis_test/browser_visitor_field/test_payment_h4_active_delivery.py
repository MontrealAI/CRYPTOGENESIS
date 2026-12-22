"""Closed launcher grammar; no AWS, SSH, root, ledger or cryptography actions."""
import io
import shlex
import tarfile
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical
from payment_provider_stdio import digest
import payment_h4_active_delivery as delivery


def h(value):
    return delivery.h(value)


class TestClosedActiveWire(TestCase):
    def setUp(self):
        self.seat="seat-a"
        self.scope={"run":h(b"run"),"decision":h(b"decision"),"stop":201}
        self.sp=digest(self.scope)
        self.files={n:(n+" fixture").encode() for n in delivery.NAMES}
        self.stop=201
        self.files["operator/operator-barrier.json"]=canonical(
            {"scope":self.sp,"run":self.scope["run"],"reports":h(b"cohort")})+b"\n"
        self.guest={"scope":self.scope,"scope_pin":self.sp,"seat":self.seat,"not_before":200,"frame_bytes":4000,
                    "kit":"/opt/sovereign/pending-kit","control":"/run/sovereign-h4/data",
                    "mount":"/run/sovereign-h4/original-state","lock_root":"/run/sovereign-h4/device-locks",
                    "claim_root":"/run/sovereign-h4/unused-claims",
                    "readback_plan_pin":h(self.files["data/h3-readback.json"])}
        self.cfg={"source_dir":"/opt/sovereign/h4-inactive/sources","source_pin":delivery.SOURCE,
              "guest_config":self.guest,"guest_config_pin":digest(self.guest),
              "provider":h(self.files["provider/stop-readback.json"]),
              "renewed_sha256":h(self.files["operator/renewed-h3.json"]),
              "proofs":{"profile":h(self.files["data/public-profile.json"]),
                        "owner_proof":h(self.files["data/witnessed-3.json"]),
                        "seals":[h(self.files[f"data/seal-{i}.json"]) for i in (1,2,3)]}}
        self.files["bootstrap.json"]=canonical(self.cfg)+b"\n"
        self.addCleanup(patch.stopall)
        patch.object(delivery,"WAL_SOURCE",h(self.files["data/wal.py"])).start()
        patch.object(delivery,"REVIEW",h(self.files["data/review.zip"])).start()

    def command(self, files=None, stop=None):
        files=self.files if files is None else files
        out=io.BytesIO()
        with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as z:
            for name,b in sorted(files.items()):
                item=tarfile.TarInfo(name)
                item.mode,item.size=0o600,len(b)
                z.addfile(item,io.BytesIO(b))
        wire=out.getvalue()
        return delivery.closed_active_argv(wire,h(wire),h(self.files["bootstrap.json"]),
            self.scope["run"],self.seat,self.scope["decision"],self.sp,
            h(self.files["operator/operator-barrier.json"]),self.stop if stop is None else stop)

    def test_one_fixed_command_compiles(self):
        command=shlex.split(self.command())
        self.assertEqual(command[:7],["sudo","-n","--","/usr/bin/unshare","--mount","--propagation","private"])
        self.assertIn("--approved-provider-bootstrap",delivery.REMOTE)
        self.assertNotIn("--approved-read-only-preflight",delivery.REMOTE)
        compile(delivery.REMOTE,"<offline-compile-only>","exec")

    def test_no_early_observed_marker_or_changed_pins(self):
        for name,value in (("operator/observed-payment.json",b"not yet"),
                           ("operator/renewed-h3.json",b"changed"),
                           ("operator/operator-barrier.json",b"changed"),
                           ("data/seal-3.json",b"changed")):
            with self.subTest(name=name),self.assertRaises(ValueError):
                self.command(dict(self.files,**{name:value}))
        with self.assertRaises(ValueError):
            self.command(stop=202)
