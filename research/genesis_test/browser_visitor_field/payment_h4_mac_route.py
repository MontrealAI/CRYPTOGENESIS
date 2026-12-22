"""Read-only Mac-origin proof for the private gateway diagnostic.

This is not a payment test. Nothing here starts an instance, updates a rule,
approves a plan, writes a wallet, or sends a signed operation.
"""
import hashlib
import http.client
import json
import platform
import re
import ssl
from contextlib import closing

from payment_h4_tls_probe import compare_private_probes,exact_ip,need,qualify_private_probe

HOST="checkip.amazonaws.com"


def _pin(s):
    return type(s) is str and re.fullmatch(r"[a-f0-9]{64}",s) is not None


def _shape(obj,names):
    need(type(obj) is dict and set(obj)==set(names.split()),"unexpected private probe fields")
    return obj


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _document(raw,expected):
    need(type(raw) is bytes and 0<len(raw)<=8192 and _pin(expected) and _sha(raw)==expected,
         "missing independently authenticated evidence bytes")
    def vals(pairs):
        d=dict(pairs)
        need(len(d)==len(pairs),"duplicate private evidence field")
        return d
    out=json.loads(raw,object_pairs_hook=vals)
    want=json.dumps(out,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    need(raw in (want,want+b"\n"),"noncanonical private evidence")
    return out


def observe_mac_egress():
    """Only the exact AWS egress check, no redirect, credentials or persistence."""
    need(platform.system()=="Darwin","observe operator egress on Mac Studio")
    ctx=ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    need(ctx.check_hostname and ctx.verify_mode==ssl.CERT_REQUIRED,"unexpected system TLS trust")
    with closing(http.client.HTTPSConnection(HOST,443,context=ctx,timeout=8)) as conn:
        conn.request("GET","/",headers={"Connection":"close"})
        with conn.getresponse() as response:
            need(response.status==200,"egress service did not return a real address")
            return exact_ip(response.read(64).decode("ascii").strip())


def check_mac_route(placement_raw,placement_pin,observer_raw,observer_pin,
                    token,acknowledgement,earliest,now):
    """Validate authorization and an observed provider rule before sending two GETs.

    The exact private placement pin must come from separately verified owner
    authorization. The observer pin must come from authenticated Mac-controlled
    provider readback, not the gateway response or the requested rule payload.
    The bearer is a short-lived probe credential, not a wallet/login credential.
    """
    approved=_shape(_document(placement_raw,placement_pin),
                    "schema purpose run gateway not_before stop egress challenge guards")
    observed=_shape(_document(observer_raw,observer_pin),
                    "schema run gateway ipv4 observed_at rule loopback guards challenge acme_removed four_stopped")
    need(approved["schema"]=="community-00001-gateway-mac-probe-placement/1"
         and approved["purpose"]=="private-readiness-only"
         and observed["schema"]=="community-00001-gateway-mac-probe-readback/1"
         and all(_pin(approved[k]) for k in ("run","gateway","challenge","guards"))
         and all(observed[k]==approved[k] for k in ("run","gateway","challenge","guards"))
         and observed["acme_removed"] is True and observed["four_stopped"] is True
         and type(earliest) is type(now) is type(approved["not_before"]) is type(approved["stop"]) is type(observed["observed_at"]) is int
         and approved["not_before"]<=earliest<=observed["observed_at"]<=now<approved["stop"],
         "wrong or expired gateway-only placement scope")
    ip=exact_ip(observed["ipv4"])
    egress=exact_ip(approved["egress"])
    need(ip!=egress,"observed gateway and Mac ingress source cannot be the same address")
    need(observed["rule"]=={"source":egress+"/32","port":443,"protocol":"tcp","only_route":True},
         "verified ingress is not the exact current Mac /32")
    local=_shape(observed["loopback"],"vantage qualified stage peer_sha256")
    need(local=={"vantage":"guest-loopback","qualified":True,"stage":"passed",
                 "peer_sha256":local["peer_sha256"]} and _pin(local["peer_sha256"]),
         "gateway listener has not independently verified both HTTPS outcomes")
    if observe_mac_egress()!=egress:
        return {"qualified":False,"boundary":"external-reachability","stage":"mac-egress-changed"}
    external=qualify_private_probe(ip,"external-exact-ip",token,acknowledgement,now,approved["stop"])
    return compare_private_probes(local,external)
