"""Synthetic reports over a private authenticated H3. Never touches a validator."""
from unittest import TestCase
from copy import deepcopy
from cryptogenesis.codec import canonical
from fresh_h45_binding import read_floor, bind_active, phase_packet, consume_phase, digest, SEATS, H3
from test_fresh_h45_controller import fixture
from payment_h4_report_barrier import SAFETY


def exercise(funded):
    t=TestCase()
    p,_,_=fixture(funded)
    pre=dict(run=p["run"],stop=p["stop"]["at"],decision="a"*64,h3_tip=H3,
             devices={s:p["seats"][s]["volume"] for s in SEATS})
    expected,replies={},{}
    for s in SEATS:
        row=p["seats"][s]
        info=dict(package_sha256="a"*64,review_sha256="b"*64,identity=s,profile="c"*64,
                  binding=row["binding"],approval_sha256=row["approval"],tip=H3,
                  stored_floor=digest(funded["retained"]),state=funded["head"].state_commitment(),
                  chain=funded["head"].chain_id)
        expected[s]=dict(info,device=row["volume"])
        replies[s]=canonical(dict(device=row["volume"],report=dict(info,seat=s,**SAFETY)))+b"\n"
    intent,rows=read_floor(p,funded,1,pre,digest(pre),replies,expected,120)
    approved=digest(intent)
    active,barrier=bind_active(p,intent,approved,rows,120)
    t.assertNotEqual(active["decision"],pre["decision"])
    t.assertEqual(barrier["reports"],digest(dict(scope=digest(active),seats=rows)))
    for bad in ("pending","state","stored_floor"):
        altered=deepcopy(rows)
        altered[SEATS[1]]["report"][bad]="unexpected"
        with t.assertRaises(ValueError):
            bind_active(p,intent,approved,altered,120)
    with t.assertRaises(ValueError):
        bind_active(p,intent,pre["decision"],rows,120)
    with t.assertRaises(ValueError):
        bind_active(p,intent,approved,rows,active["stop"])
    record=dict(parent=H3,txid="e"*64,grant_id="f"*64)
    packet=phase_packet(active,SEATS[0],4,record)
    t.assertEqual(consume_phase(active,SEATS[0],4,packet),record)
    for s,h,a in [(SEATS[1],4,active),(SEATS[0],5,active),(SEATS[0],4,pre)]:
        with t.assertRaises(ValueError):
            consume_phase(a,s,h,packet)
    print("Private H3 binding and phase isolation PASS (synthetic reports)")
