"""Offline route fixture for distinct registration. No traffic."""
from test_payment_h4_phase_binding import TestBinding, h, raw, controller
from fresh_h45_route import bind, GUEST, BOOT, scope, digest
from fresh_h45_provider import ACTION


def exercise(funded):
    self=TestBinding()
    self.setUp()
    phone="9.9.9.9"
    p=self.template
    p.update(action=ACTION,schema="community-00001-private-fresh-h45-provider-plan/1",
             bundle=GUEST,bootstrap=BOOT,owner_channel=h("owner-channel"),
             sponsor_scope=digest(scope(funded,1)),
             phone_route=digest(dict(run=p["run"],source=phone+"/32",port=443)))
    manifest=self.manifest
    manifest.pop("returningWallet")
    manifest["files"]["wallet.mjs"]=manifest["files"].pop("f-0")
    recipe=self.recipe["static_profile"]
    for key in ("readerPins","walletFloor"):
        recipe[key]["chain"]=funded["head"].chain_id
    self.route["build"]=controller.h(raw(manifest))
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
    dd=raw(done)
    proofs=dict(placement_raw=mm,placement_pin=hpin(mm),observer_raw=rr,observer_pin=hpin(rr),
                verdict_raw=dd,verdict_pin=hpin(dd))
    def run(phone=phone,cert=cert):
        return bind(funded,p,digest(p),recipe,digest(recipe),raw(manifest),self.route["build"],
                    self.route,self.gateway,cert,h("current"),proofs,phone,198,220)
    self.assertFalse(run()["can_activate"])
    for addr in ("8.8.8.8","1.1.1.1","127.0.0.1","9.9.9.8"):
        with self.assertRaises(ValueError):
            run(phone=addr)
    with self.assertRaises(ValueError):
        run(cert=h("another"))
    self.route["grant_path_closed"]=False
    with self.assertRaises(ValueError):
        run()
    print("Fresh registration route separation PASS")
