"""Offline checks for the post-placement proposal; no endpoint is contacted."""
import copy
import json
import unittest

import payment_boot_delivery as boot
import payment_provider_gate as provider
import payment_h4_controller as controller
from payment_h4_phase_binding import bind_proposal, bind_proposal_with_private_mac_readiness, PLACEMENT, UNBOUND

def h(s):
    return controller.h(s.encode())

def raw(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()

class TestBinding(unittest.TestCase):
    def setUp(self):
        self.gateway = "i-12345678"
        gw = provider.digest({"host":self.gateway})
        seats = {s:{k:h(s+k) for k in ("host","volume","fingerprint","binding","approval")}
                 for s in provider.SEATS}
        self.template = dict(schema="community-00001-private-h4-provider-plan/1",run=h("run"),
              runtime=provider.RUNTIME,genesis=provider.GENESIS,floor=provider.H3,
              bundle=controller.SOURCE_ARCHIVE_SHA,bootstrap=boot.BOOTSTRAP,gateway_build=UNBOUND,
              owner_source=h("owner"),seats=seats,gateway={"host":gw,"fingerprint":h("gw")},
              stop={"control":h("stop"),"at":300,"targets":[x["host"] for x in seats.values()]+[gw]},
              cleanup={"control":h("cleanup"),"at":303},baseline=h("baseline"),
              approved_from=100,expires=320,action=provider.ACTION)
        self.transport = {"inert-example": True}
        profile = {"room":h("room"),"readerPins":{},"walletFloor":{"height":3,"tip":provider.H3},
                   "genesisSha256":provider.GENESIS,"sponsorTTLBlocks":1,"recipient":"alice"}
        self.recipe = {"source":h("recipe"),"static_profile":profile,
                       "returning_wallet":{"account":"wallet-"+"3"*40,"id":h("old-browser-id")}}
        self.decision = dict(schema="community-00001-private-h4-placement/1",purpose=PLACEMENT,
              template=provider.digest(self.template),transport=provider.digest(self.transport),
              recipe=provider.digest(self.recipe),run=self.template["run"],not_before=100,stop=300)
        index = {name:h(name) for name in ("index.html","fr.html","verify.js","entrance.mjs",
                                          *[f"f-{n}" for n in range(18)])}
        self.manifest = {"schema":"omega-private-field-public-1","profile":dict(profile,origin="https://1.1.1.1"),
                         "files":index,"guidedEndsAt":300,"returningWallet":self.recipe["returning_wallet"]}
        self.route = dict(challenge=h("current"),observed_at=200,instance=self.gateway,
              public_ipv4="1.1.1.1",origin="https://1.1.1.1",
              certificate={"verified_system_trust":True,"ip_san":"1.1.1.1","not_before":175,"not_after":301},
              build=controller.h(raw(self.manifest)),challenge_route_removed=True,owner_only=True,
              grant_path_closed=True,certified_floor=provider.H3)

    def bind(self, *, pin=None, now=220, render_pin=None):
        return bind_proposal(self.template,raw(self.decision),pin or controller.h(raw(self.decision)),
            self.transport,self.recipe,raw(self.manifest),render_pin or controller.h(raw(self.manifest)),
            self.route,self.gateway,h("current"),198,now)

    def test_only_build_changes_and_return_is_not_authority(self):
        doc = self.bind()
        self.assertFalse(doc["can_activate"])
        self.assertEqual(doc["plan"],dict(self.template,gateway_build=self.route["build"]))
        with self.assertRaises(ValueError):
            controller.validate_plan(doc["plan"],raw(self.decision),controller.h(raw(self.decision)),
                                     self.transport,b"",220)

    def test_expiration_or_pin_or_transport_refused(self):
        with self.assertRaises(ValueError): self.bind(now=300)
        with self.assertRaises(ValueError): self.bind(pin=h("other-decision"))
        with self.assertRaises(ValueError): self.bind(render_pin=h("other-render"))
        self.transport["inert-example"] = False
        with self.assertRaises(ValueError): self.bind()

    def test_cert_origin_gateway_owner_and_route(self):
        initial = copy.deepcopy(self.route)
        for key,v in (("challenge",h("old")),("observed_at",197),("instance","i-11111111"),
                      ("public_ipv4","127.0.0.1"),("owner_only",False),("grant_path_closed",False),
                      ("challenge_route_removed",False),("certified_floor","new-genesis"),("build",UNBOUND)):
            with self.subTest(key=key):
                self.route = dict(initial,**{key:v})
                with self.assertRaises(ValueError): self.bind()
        self.route = initial
        self.route["certificate"]["not_after"] = 299
        with self.assertRaises(ValueError): self.bind()

    def test_changed_render_even_if_route_agrees(self):
        initial = copy.deepcopy(self.manifest)
        for key,v in (("guidedEndsAt",301),("returningWallet",{"account":"elsewhere","id":h("x")}),
                      ("profile",dict(initial["profile"],origin="https://8.8.8.8"))):
            with self.subTest(key=key):
                self.manifest = dict(initial,**{key:v})
                self.route["build"] = controller.h(raw(self.manifest))
                with self.assertRaises(ValueError): self.bind()

    def test_no_final_plan_as_placement_input(self):
        self.template["gateway_build"] = self.route["build"]
        with self.assertRaises(ValueError): self.bind()


    def test_proposal_requires_verified_same_window_mac_readiness(self):
        m=dict(schema="community-00001-gateway-mac-probe-placement/1",purpose="private-readiness-only",
               run=self.template["run"],gateway=self.template["gateway"]["host"],not_before=100,
               stop=300,egress="8.8.8.8",challenge=h("current"),guards=h("guards"))
        cert=h("current certificate")
        r=dict(schema="community-00001-gateway-mac-probe-readback/1",
               **{k:m[k] for k in ("run","gateway","challenge","guards")},ipv4="1.1.1.1",observed_at=200,
               rule={"source":"8.8.8.8/32","port":443,"protocol":"tcp","only_route":True},
               loopback={"vantage":"guest-loopback","qualified":True,"stage":"passed","peer_sha256":cert},
               acme_removed=True,four_stopped=True)
        rr,mm=raw(r),raw(m)
        hpin=controller.h
        done=dict(schema="community-00001-private-mac-route-verdict/1",placement=hpin(mm),readback=hpin(rr),
                  observed_at=207,result={"qualified":True,"boundary":"matching-private-readiness","stage":"passed"})
        def derive(**delta):
            dd=raw(done)
            k=dict(probe_placement_raw=mm,probe_placement_pin=hpin(mm),probe_readback_raw=rr,
                   probe_readback_pin=hpin(rr),probe_verdict_raw=dd,probe_verdict_pin=hpin(dd),
                   independently_verified_cert_pin=cert)
            k.update(delta)
            proof=raw(self.decision); build=raw(self.manifest)
            return bind_proposal_with_private_mac_readiness(self.template,proof,hpin(proof),
                self.transport,self.recipe,build,hpin(build),self.route,self.gateway,h("current"),198,220,**k)
        y=derive()
        self.assertFalse(y["can_activate"])
        self.assertEqual(y["private_mac_route_proof"],hpin(raw(done)))
        with self.assertRaises(ValueError):derive(independently_verified_cert_pin=h("other"))
        prior=raw(dict(done,observed_at=150))
        with self.assertRaises(ValueError):derive(probe_verdict_raw=prior,probe_verdict_pin=hpin(prior))
        self.route["owner_only"]=False
        with self.assertRaises(ValueError):derive()
