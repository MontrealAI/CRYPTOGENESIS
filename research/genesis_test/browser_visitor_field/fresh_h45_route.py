"""Freeze fresh-wallet room and cellular route before enabling registration.
Caller must authenticate the operator placement, independent TLS readback,
physical phone route and Mac verdict. This routine never opens a listener.
"""
from cryptogenesis.codec import canonical
from payment_h4_controller import ready_route, shape, h
from payment_h4_mac_route import require_same_window_mac_verdict
from payment_h4_tls_probe import exact_ip
from payment_boot_delivery import decode
from fresh_h45_provider import inspect, pin, GENESIS, H3, digest
from fresh_h45_receipts import check_floor, need, scope

GUEST="7e923d2d4ee54116ff7178149da1d0ef71148144ec2816143fd6b23c95e4fa5a"
BOOT="2d4c076f8032ce6a06f52a5b9fdf5359bb5ec1225811977c80595af225e9e1d8"


def bind(funded, template, template_pin, recipe, recipe_pin, manifest, reproduced_pin,
         readback, instance, certificate, challenge, mac_proof, phone, earliest, now):
    head=check_floor(funded)
    need(inspect(template)["plan_sha"]==template_pin and template["gateway_build"]=="0"*64
         and template["bundle"]==GUEST and template["bootstrap"]==BOOT
         and template["approved_from"]<=earliest<=now<template["stop"]["at"])
    need(pin(recipe_pin) and digest(recipe)==recipe_pin and pin(reproduced_pin)
         and type(manifest) is bytes and 0<len(manifest)<=16384 and h(manifest)==reproduced_pin)
    m=shape(decode(manifest),"schema profile files guidedEndsAt")
    p=shape(m["profile"],"origin room readerPins walletFloor genesisSha256 sponsorTTLBlocks recipient")
    f=p["walletFloor"]
    need(m["schema"]=="omega-private-field-public-1" and type(m["guidedEndsAt"]) is int
         and m["guidedEndsAt"]==template["stop"]["at"]
         and canonical({k:v for k,v in p.items() if k!="origin"})==canonical(recipe)
         and f["chain"]==head.chain_id==p["readerPins"]["chain"] and f["height"]==3
         and f["tip"]==H3 and p["genesisSha256"]==GENESIS and p["recipient"]=="alice"
         and pin(p["room"]) and digest(scope(funded,p["sponsorTTLBlocks"]))==template["sponsor_scope"])
    need(type(m["files"]) is dict and len(m["files"])==22 and
         {"index.html","fr.html","verify.js","entrance.mjs","wallet.mjs"}<=set(m["files"])
         and all(pin(v) for v in m["files"].values()))
    plan=dict(template,gateway_build=reproduced_pin)
    origin=ready_route(plan,readback,instance,challenge,earliest,now)
    need(origin==p["origin"] and pin(certificate))
    proof=require_same_window_mac_verdict(**mac_proof,expected_run=plan["run"],
         expected_ipv4=readback["public_ipv4"],expected_certificate=certificate,
         earliest=earliest,now=now)
    placement=decode(mac_proof["placement_raw"])
    need(placement["gateway"]==plan["gateway"]["host"] and placement["stop"]==plan["stop"]["at"]
         and (phone is None or phone!=placement["egress"]) and phone!=readback["public_ipv4"]
         and plan["phone_route"]==digest(dict(run=plan["run"],source=exact_ip(placement["egress"] if phone is None else phone)+"/32",port=443)))
    return dict(plan=plan,plan_pin=inspect(plan)["plan_sha"],origin=origin,
                mac=proof["proof_sha256"],can_activate=False)
