"""Bind an independently reproduced private return build to its actual IP.

A placement decision can approve only a frozen template, not validator use.
This module derives an exact *proposal* for separate operational approval.
It does not create approval bytes accepted by the active H4 controller.
"""
import re

import payment_boot_delivery as wire
import payment_provider_gate as provider
from payment_h4_controller import SOURCE_ARCHIVE_SHA, h, need, pin, ready_route, shape

UNBOUND = "0" * 64
PLACEMENT = "review-inactive-gateway-placement-only"


def bind_proposal(template, placement_raw, placement_pin, transport, recipe, manifest_raw,
                  locally_reproduced_pin, gateway_evidence, expected_gateway, challenge,
                  earliest, now):
    """The authenticated placement pin, measured local render, and route readback
    must come from separate trusted sources, not from the gateway manifest.
    """
    tp = provider.inspect(template)["plan_sha"]
    need(template["gateway_build"] == UNBOUND and template["bundle"] == SOURCE_ARCHIVE_SHA
         and template["bootstrap"] == wire.BOOTSTRAP, "not a frozen unbound H4 proposal")
    need(pin(placement_pin) and h(placement_raw) == placement_pin,
         "placement decision not independently pinned")
    approval = shape(wire.decode(placement_raw),
                     "schema purpose template transport recipe run not_before stop")
    need(approval["schema"] == "community-00001-private-h4-placement/1"
         and approval["purpose"] == PLACEMENT and approval["template"] == tp
         and approval["transport"] == provider.digest(transport)
         and approval["recipe"] == provider.digest(recipe) and approval["run"] == template["run"]
         and type(now) is type(earliest) is type(approval["not_before"]) is type(approval["stop"]) is int
         and approval["not_before"] == template["approved_from"]
         and approval["stop"] == template["stop"]["at"]
         and approval["not_before"] <= earliest <= now < approval["stop"],
         "placement decision differs or has expired")
    shape(recipe, "source static_profile returning_wallet")
    need(pin(recipe["source"]), "unbound independently measured renderer source recipe")
    returned = shape(recipe["returning_wallet"], "account id")
    need(type(returned["account"]) is str and re.fullmatch(r"wallet-[0-9a-f]{40}", returned["account"])
         and pin(returned["id"]), "wrong original funded wallet binding")
    need(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= 16384
         and pin(locally_reproduced_pin) and h(manifest_raw) == locally_reproduced_pin
         and locally_reproduced_pin != UNBOUND, "gateway differs from local reproducible render")
    manifest = shape(wire.decode(manifest_raw), "schema profile files guidedEndsAt returningWallet")
    d = shape(manifest["profile"],
              "origin room readerPins walletFloor genesisSha256 sponsorTTLBlocks recipient")
    f = d["walletFloor"]
    need(manifest["schema"] == "omega-private-field-public-1"
         and type(manifest["guidedEndsAt"]) is int and manifest["guidedEndsAt"] == approval["stop"]
         and manifest["returningWallet"] == returned
         and {k:v for k,v in d.items() if k != "origin"} == recipe["static_profile"]
         and d["genesisSha256"] == provider.GENESIS and d["recipient"] == "alice"
         and f.get("height") == 3 and f.get("tip") == provider.H3,
         "rendered private profile, returning wallet, or cutoff differs")
    index = manifest["files"]
    need(type(index) is dict and len(index) == 22
         and {"index.html","fr.html","verify.js","entrance.mjs"} <= set(index)
         and all(pin(v) for v in index.values()), "incomplete rendered file index")
    plan = dict(template, gateway_build=locally_reproduced_pin)
    final_pin = provider.inspect(plan)["plan_sha"]
    origin = ready_route(plan, gateway_evidence, expected_gateway, challenge, earliest, now)
    need(origin == d["origin"], "manifest origin differs from actual independently verified TLS")
    return {"plan":plan, "plan_sha":final_pin, "origin":origin,
            "placement":placement_pin, "can_activate":False}

def bind_proposal_with_private_mac_readiness(template, placement_raw, placement_pin,
                       transport, recipe, manifest_raw, locally_reproduced_pin,
                       gateway_evidence, expected_gateway, challenge, earliest, now, *,
                       probe_placement_raw, probe_placement_pin, probe_readback_raw,
                       probe_readback_pin, probe_verdict_raw, probe_verdict_pin,
                       independently_verified_cert_pin):
    """Require the same current gateway readiness, then derive a proposal only."""
    from payment_h4_mac_route import require_same_window_mac_verdict
    verdict = require_same_window_mac_verdict(
        probe_verdict_raw,probe_verdict_pin,probe_placement_raw,probe_placement_pin,
        probe_readback_raw,probe_readback_pin,expected_run=template["run"],
        expected_ipv4=gateway_evidence["public_ipv4"],expected_certificate=independently_verified_cert_pin,
        earliest=earliest,now=now)
    placement = wire.decode(probe_placement_raw)
    need(placement["gateway"]==template["gateway"]["host"]
         and placement["challenge"]==challenge and placement["stop"]==template["stop"]["at"],
         "private readiness is from a different gateway, cutoff or challenge")
    proposal = bind_proposal(template,placement_raw,placement_pin,transport,recipe,
                            manifest_raw,locally_reproduced_pin,gateway_evidence,
                            expected_gateway,challenge,earliest,now)
    need(proposal.get("can_activate") is False,"a placement must never create payment authority")
    return dict(proposal,private_mac_route_proof=verdict["proof_sha256"])
