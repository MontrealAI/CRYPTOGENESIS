"""Private owner courier staging for the exact paid-from-H3 trial.

Only assemble finite, key-free files. This module cannot transfer files, open
a vault, sign, authorize a run, start a service or launch a shell on any host.
"""
from cryptogenesis.codec import canonical
from owner_local_h4 import authority
from payment_provider_stdio import checked_scope, digest
from guarded_h2_round import SEATS
from h3_payment_readback import certified_funded_floor, verified_h3_renewal, verified_h4_for_witness
from payment_h4_controller import h, need, pin, shape
from payment_provider_gate import GENESIS, H3
from payment_boot_delivery import decode

PROOFS = ("public-profile.json","seal-1.json","seal-2.json","seal-3.json","witnessed-3.json")


def compose_owner_input(previews, independently_bound_barrier, barrier_pin,
                        authority_raw, authority_pin, backend, now):
    """The verified barrier pin and approved authority pin are independent inputs.

    A complete preview wire is not a successful physical readback. The operator
    must first produce and authenticate the barrier from four actual readbacks.
    """
    need(type(previews) is dict and set(previews) == set(SEATS) and type(now) is int,
         "four measured original-seat packages required")
    need(pin(barrier_pin) and h(independently_bound_barrier) == barrier_pin,
         "barrier not authenticated")
    barrier = shape(decode(independently_bound_barrier), "scope run reports")
    need(pin(barrier["reports"]), "four-seat barrier commitment missing")
    auth = authority(authority_raw, authority_pin, now)
    proof_data = None
    scope = None
    for seat in SEATS:
        preview = previews[seat]
        need(preview.get("mode") == "approved-read-only-preflight"
             and h(preview["files"]["bootstrap.json"]) == preview["bootstrap_sha"], "preview bytes differ")
        files = preview["files"]
        cfg = decode(files["bootstrap.json"])
        guest = cfg["guest_config"]
        checked = checked_scope(guest["scope"],guest["scope_pin"])
        need(guest["seat"] == seat and cfg["renewed_sha256"] is None
             and guest["scope_pin"] == preview["scope"] == barrier["scope"]
             and checked["run"] == auth["run_id"] == barrier["run"]
             and checked["h3_tip"] == H3 and checked["decision"] == auth["decision"]
             and checked["stop"] == auth["stop"] and guest["not_before"] == auth["not_before"]
             and auth["proofs"] == cfg["proofs"] and guest["retained_pin"] == auth["retained_pin"],
             "different authority, diagnostic scope or original H3")
        data = {name:files["data/"+name] for name in PROOFS}
        if proof_data is None:
            proof_data,scope = data,checked
        else:
            need(data == proof_data and checked == scope, "mixed original-seat proof packets")
    need(auth["proofs"]["genesis"] == GENESIS, "wrong approved Genesis")
    funded = certified_funded_floor(proof_data["public-profile.json"],
            [proof_data[f"seal-{i}.json"] for i in (1,2,3)],
            proof_data["witnessed-3.json"],auth["proofs"],backend)
    need(funded["head"].height == 3 and funded["head"].tip == H3
         and digest(funded["retained"]) == auth["retained_pin"], "native funded floor differs")
    return ({"owner-authority.json":authority_raw,
             "retained-witnessed-3.json":proof_data["witnessed-3.json"],
             **{name:proof_data[name] for name in PROOFS[:-1]}},
            funded,auth)


def validate_renewal(funded, auth, renewed_raw, backend, now):
    """Verify the returned public owner-local renewal before a guest can consume it."""
    need(type(renewed_raw) is bytes and 0 < len(renewed_raw) <= 3<<20
         and type(now) is int and auth["not_before"] <= now < auth["stop"], "renewal window closed")
    renewed = shape(decode(renewed_raw), "schema statement approvals")
    encoded = canonical(renewed,max_bytes=3<<20)
    need(renewed_raw in (encoded,encoded+b"\n") and type(renewed["approvals"]) is dict
         and type(renewed["statement"]) is dict, "noncanonical or malformed renewal")
    p = funded["profile"]
    verified_h3_renewal(funded["head"],funded["retained"],renewed,
        tip_pin=H3,retained_pin=auth["retained_pin"],witness_policy=p["policy"],
        witness_pin=p["pin"],backend=backend,now=now,stop=auth["stop"])
    return h(renewed_raw)


def witnessed_request_inputs(funded, auth, authority_pin, guest_scope_pin,
                             independently_observed_id, request, seal_raw, now):
    """Stage the request only for the ID independently read from the private edge."""
    need(type(now) is int and auth["not_before"] <= now < auth["stop"]
         and all(pin(p) for p in (authority_pin,guest_scope_pin,independently_observed_id)),
         "invalid protected owner handoff")
    verified_h4_for_witness(funded,seal_raw,request,auth["run_id"],independently_observed_id,H3)
    owner = {"authority":authority_pin,"run_id":auth["run_id"],"payment_id":independently_observed_id}
    guest = {"run":auth["run_id"],"scope":guest_scope_pin,"payment_id":independently_observed_id}
    return ({"observed-payment.json":canonical(owner)+b"\n",
             "witness-4-request.json":canonical(request,max_bytes=8192)+b"\n","seal-4.json":seal_raw},
            canonical(guest)+b"\n")
