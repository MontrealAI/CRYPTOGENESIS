"""Disposable tests; no gateway, privileged command, wallet or signature."""
from copy import deepcopy
import io
import json
import tarfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical
from guarded_h2_round import SEATS, RUNTIME
from payment_provider_stdio import digest
from payment_h4_controller import h
from payment_h4_preflight_inputs import ROOT,KIT,BOOT_SOURCE
from payment_provider_gate import H3
from payment_h4_active_inputs import prepare_active_inputs, RESPONSE_LIMIT, MAX_BYTES

def pin(s):
    return h(s.encode())

class TestActiveInputs(TestCase):
    def setUp(self):
        self.seat = SEATS[0]
        self.scope = dict(run=pin("run"),stop=130,h3_tip=H3,decision=pin("decision"),
                          devices={s:pin(s) for s in SEATS})
        self.scope_pin = digest(self.scope)
        self.profile = {"example":True}
        self.auth = dict(schema="community-00001-witness-only-h4/1",run_id=self.scope["run"],
                         decision=self.scope["decision"],not_before=100,stop=self.scope["stop"],
                         proofs=self.profile,retained_pin=pin("floor"))
        self.auth_raw=canonical(self.auth)
        self.native={"head":SimpleNamespace(tip=H3,chain_id="test-chain",
                                             state_commitment=lambda:pin("state"))}
        self.expected={}
        self.replies={}
        for seat in SEATS:
            orig=dict(device=pin(seat),package_sha256=pin("bundle"),review_sha256=pin("review"),
                      identity=pin(seat+"identity"),profile=pin("profile"),binding=pin(seat+"bind"),
                      chain="test-chain",approval_sha256=pin(seat+"approval"),tip=H3,
                      state=pin("state"),stored_floor=pin("floor"))
            self.expected[seat]=orig
            row={k:v for k,v in orig.items() if k!="device"}
            row.update(status="verified",authority=False,runtime=RUNTIME,height=3,pending=[],
                       active_round=False,runtime_inventory_verified=True,mount_read_only=True,seat=seat)
            self.replies[seat]=canonical({"device":orig["device"],"report":row})+b"\n"
        self.guest={"scope":self.scope,"scope_pin":self.scope_pin,"seat":self.seat,
                    "mount":ROOT+"/original-state","kit":KIT,"not_before":100,"retained_pin":pin("floor"),
                    "binding":pin(self.seat+"bind"),"approval_pin":pin(self.seat+"approval")}
        self.boot={"guest_config":self.guest,"guest_config_pin":digest(self.guest),
                   "proofs":self.profile,"source_dir":BOOT_SOURCE,"renewed_sha256":None}
        self.preview={"scope":self.scope_pin,"mode":"approved-read-only-preflight",
                      "files":{"data/evidence":b"test only"}}
        self.repin()
        self.renewal=b"mock renewal, authenticated by separate native callback"

    def repin(self):
        raw=canonical(self.boot)+b"\n"
        self.preview["files"]["bootstrap.json"]=raw
        self.preview["bootstrap_sha"]=h(raw)

    def prepare(self,now=110):
        return prepare_active_inputs(self.preview,self.seat,self.replies,self.expected,
            self.native,self.auth,self.auth_raw,h(self.auth_raw),self.renewal,None,now)

    @patch("payment_h4_active_inputs.validate_renewal")
    @patch("payment_h4_active_inputs.preview_wire",return_value=(b"inert",pin("diagnostic")))
    def test_wire_two_protected_members_no_payment_marker(self,preview,renewal):
        renewal.return_value=h(self.renewal)
        pack=self.prepare()
        self.assertEqual(pack,self.prepare())
        self.assertEqual(pack["wire_pin"],h(pack["wire"]))
        self.assertEqual(pack["read_only_wire_pin"],pin("diagnostic"))
        with tarfile.open(fileobj=io.BytesIO(pack["wire"]),mode="r:") as tar:
            self.assertEqual(set(tar.getnames()),{"data/evidence","bootstrap.json",
                  "operator/renewed-h3.json","operator/operator-barrier.json"})
            self.assertTrue(all(tar.getmember(n).mode==0o600 for n in tar.getnames()))
            boot=json.load(tar.extractfile("bootstrap.json"))
            active_guest=dict(self.guest,frame_bytes=RESPONSE_LIMIT+MAX_BYTES+4096)
            self.assertEqual(boot,dict(self.boot,guest_config=active_guest,guest_config_pin=digest(active_guest),
                                       renewed_sha256=h(self.renewal)))
            self.assertEqual(tar.extractfile("operator/renewed-h3.json").read(),self.renewal)
        renewal.assert_called()
        preview.assert_called()

    @patch("payment_h4_active_inputs.validate_renewal",side_effect=ValueError("not authenticated"))
    @patch("payment_h4_active_inputs.preview_wire",return_value=(b"inert",pin("diagnostic")))
    def test_closed_missing_or_native_refusal(self,preview,renewal):
        with self.assertRaises(ValueError): self.prepare(130)
        renewal.assert_not_called()
        good=deepcopy(self.replies)
        del self.replies[SEATS[-1]]
        with self.assertRaises(ValueError): self.prepare()
        renewal.assert_not_called()
        self.replies=good
        with self.assertRaises(ValueError): self.prepare()
        renewal.assert_called_once()

    @patch("payment_h4_active_inputs.validate_renewal")
    @patch("payment_h4_active_inputs.preview_wire",return_value=(b"inert",pin("diagnostic")))
    def test_original_approval_change_never_requests_renewal(self,preview,renewal):
        self.guest["approval_pin"]=pin("other approval")
        self.boot["guest_config_pin"]=digest(self.guest)
        self.repin()
        with self.assertRaises(ValueError): self.prepare()
        renewal.assert_not_called()
