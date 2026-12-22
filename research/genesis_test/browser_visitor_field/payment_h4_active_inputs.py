"""Construct one active H4 *candidate* wire with separate protected inputs.

No commands, AWS calls, file writes, credentials, key access or activation.
An authenticated controller must establish the approved current provider
scope and actual seat/readback provenance before calling this builder.
"""
import io
import tarfile

from cryptogenesis.codec import MAX_BYTES, canonical
from field_driver import RESPONSE_LIMIT
from payment_boot_delivery import decode
from payment_h4_controller import h, need
from payment_h4_preflight_inputs import ROOT, KIT, BOOT_SOURCE
from payment_h4_preview_delivery import preview_wire
from payment_h4_courier_inputs import validate_renewal
from payment_provider_stdio import checked_scope, digest
from payment_provider_gate import H3
from payment_h4_report_barrier import bind_reports

CAP = 20 << 20


def prepare_active_inputs(preview, seat, replies, independently_expected,
                          funded, owner_scope, owner_authority_raw, owner_authority_pin,
                          renewed_raw, backend, now):
    """Bind the unchanged diagnostic package, four closed reports and real renewal.

    The protected witness input is added only after validating the current
    owner authorization envelope and native continuity. No payment ID is
    permitted in this packet: it has not been independently observed yet.
    """
    from owner_local_h4 import authority
    need(type(preview) is dict and preview["mode"] == "approved-read-only-preflight",
         "need exact inactive diagnostic envelope")
    files = preview["files"]
    boot_pin = preview["bootstrap_sha"]
    boot = decode(files["bootstrap.json"])
    guest = boot["guest_config"]
    scope = checked_scope(guest["scope"],preview["scope"])
    need(guest["seat"] == seat and guest["scope_pin"] == preview["scope"]
         and h(files["bootstrap.json"]) == boot_pin and boot["guest_config_pin"] == digest(guest),
         "original diagnostic scope differs")
    need(guest["mount"] == ROOT+"/original-state" and guest["kit"] == KIT
         and boot["source_dir"] == BOOT_SOURCE and boot["renewed_sha256"] is None,
         "diagnostic staging paths changed")
    _, diagnostic_pin = preview_wire(files, boot_pin, scope["run"], seat, scope["decision"])
    auth = authority(owner_authority_raw, owner_authority_pin, now)
    need(auth == owner_scope and auth["run_id"] == scope["run"]
         and auth["decision"] == scope["decision"] and auth["stop"] == scope["stop"]
         and auth["not_before"] == guest["not_before"] and auth["proofs"] == boot["proofs"]
         and funded["head"].tip == H3 and scope["h3_tip"] == H3
         and auth["retained_pin"] == guest["retained_pin"], "owner authority differs from original scope")
    evidence, barrier = bind_reports(scope,preview["scope"],replies,independently_expected,now=now)
    need(evidence["seats"][seat]["device"] == scope["devices"][seat]
         and evidence["seats"][seat]["report"]["binding"] == guest["binding"]
         and evidence["seats"][seat]["report"]["approval_sha256"] == guest["approval_pin"]
         and evidence["seats"][seat]["report"]["stored_floor"] == guest["retained_pin"]
         and evidence["seats"][seat]["report"]["state"] == funded["head"].state_commitment()
         and evidence["seats"][seat]["report"]["chain"] == funded["head"].chain_id,
         "physical report differs from original H3 or reviewed seat")
    renewal_pin = validate_renewal(funded,auth,renewed_raw,backend,now)
    # Use the reviewed stock ingress/response bounds, including the control
    # frame wrapper. The read-only preview did not open a frame channel.
    frame_bytes = RESPONSE_LIMIT + MAX_BYTES + 4096
    active_guest = dict(guest,frame_bytes=frame_bytes)
    active_boot = canonical(dict(boot,guest_config=active_guest,guest_config_pin=digest(active_guest),
                                 renewed_sha256=renewal_pin))+b"\n"
    active_files = dict(files)
    active_files["bootstrap.json"] = active_boot
    active_files["operator/renewed-h3.json"] = renewed_raw
    active_files["operator/operator-barrier.json"] = barrier
    out = io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as z:
        for name,value in sorted(active_files.items()):
            need(type(value) is bytes and 0 < len(value) <= 3<<20, "oversized or empty active member")
            info = tarfile.TarInfo(name)
            info.mode,info.size = 0o600,len(value)
            z.addfile(info,io.BytesIO(value))
    raw = out.getvalue()
    need(len(raw)<=CAP,"active bootstrap is oversized")
    return {"wire":raw,"wire_pin":h(raw),"bootstrap_pin":h(active_boot),
            "run":scope["run"],"seat":seat,"decision":scope["decision"],"scope":preview["scope"],
            "barrier_pin":h(barrier),"read_only_wire_pin":diagnostic_pin,
            "mode":"active-inputs-only-not-installed"}
