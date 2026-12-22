"""Bind private readiness evidence observed on the gateway to the Mac /32.

Does not start programs, activate wallets, open firewall rules, or approve a
payment. A separately authorized provider operator supplies actual readbacks.
"""
import json
from payment_h4_mac_route import _document, _pin, _shape
from payment_h4_tls_probe import exact_ip,need


def bind_gateway_observation(placement_raw, placement_pin, aws_raw, aws_pin, loop_raw,
                             loop_pin, *, earliest, now):
    a=_shape(_document(placement_raw,placement_pin),
         "schema purpose run gateway not_before stop egress challenge guards")
    b=_shape(_document(aws_raw,aws_pin),
         "schema run gateway ipv4 observed_at state rule guards challenge acme_removed validator_count validators_stopped")
    l=_shape(_document(loop_raw,loop_pin), "schema run challenge ipv4 observed_at result")
    need(a["schema"]=="community-00001-gateway-mac-probe-placement/1"
         and a["purpose"]=="private-readiness-only"
         and b["schema"]=="community-00001-gateway-probe-provider-observation/1"
         and l["schema"]=="community-00001-gateway-probe-loopback/1"
         and all(_pin(a[k]) for k in ("run","gateway","challenge","guards"))
         and all(b[k]==a[k] for k in ("run","gateway","challenge","guards"))
         and l["run"]==b["run"] and l["challenge"]==b["challenge"]
         and l["ipv4"]==b["ipv4"]==exact_ip(b["ipv4"])
         and b["state"]=="running" and b["acme_removed"] is True
         and type(b["validator_count"]) is type(b["validators_stopped"]) is int
         and b["validator_count"]==b["validators_stopped"]==4
         and all(type(n) is int for n in
                 (earliest,now,a["not_before"],a["stop"],b["observed_at"],l["observed_at"]))
         and a["not_before"]<=earliest<=l["observed_at"]<=b["observed_at"]<=now<a["stop"],
         "different or stale gateway placement, probe location, or validator state")
    expected_rule={"source":exact_ip(a["egress"])+"/32","port":443,"protocol":"tcp","only_route":True}
    need(b["rule"]==expected_rule,"readback did not show the exact Mac ingress")
    result=_shape(l["result"],"vantage qualified stage peer_sha256")
    need(result=={"vantage":"guest-loopback","qualified":True,"stage":"passed","peer_sha256":result["peer_sha256"]}
         and _pin(result["peer_sha256"]),"guest TLS listener proof is not complete")
    o={"schema":"community-00001-gateway-mac-probe-readback/1","run":b["run"],"gateway":b["gateway"],
       "ipv4":b["ipv4"],"observed_at":b["observed_at"],"rule":expected_rule,"loopback":result,
       "guards":b["guards"],"challenge":b["challenge"],"acme_removed":True,"four_stopped":True}
    return json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
