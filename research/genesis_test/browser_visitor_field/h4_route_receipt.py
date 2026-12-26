"""Archived H4 probe wire codec. No deployment, approval or identity authentication.

Caller must authenticate the operator, full rule inventory, schedule targets,
loopback evidence and the returned verdict independently. Never log a packet.
These two functions preserve the field implementation for offline comparison.
"""
import hashlib
import json
import re

from payment_h4_tls_probe import need


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def H(data):
    return hashlib.sha256(data).hexdigest()


def mac_packet(run,gw,guards,ip,egress,start,stop,now,cert,token,ack,rule,hosts,seats,baseline_ok):
    need(start<=now<stop and len(guards)==5 and baseline_ok,"guards or firewall")
    need(len(seats)==len(set(seats))==4 and gw not in seats and hosts[gw]["State"]["Name"]=="running" and hosts[gw]["PublicIpAddress"]==ip and all(hosts[i]["State"]["Name"]=="stopped" for i in seats),"host readback")
    need(not rule["IsEgress"] and rule["IpProtocol"]=="tcp" and rule["FromPort"]==rule["ToPort"]==443 and rule["CidrIpv4"]==egress+"/32","rule readback")
    need(re.fullmatch("[0-9a-f]{64}",cert) and re.fullmatch("[0-9a-f]{64}",token) and ack==run.encode(),"probe binding")
    digest=lambda v:H(compact(v).encode())
    shared=dict(run=H(run.encode()),gateway=H(gw.encode()),guards=digest(guards),challenge=digest([token,run]))
    a=dict(shared,schema="community-00001-gateway-mac-probe-placement/1",purpose="private-readiness-only",not_before=start,stop=stop,egress=egress)
    b=dict(shared,schema="community-00001-gateway-mac-probe-readback/1",ipv4=ip,observed_at=now,rule=dict(source=rule["CidrIpv4"],port=443,protocol="tcp",only_route=True),loopback=dict(vantage="guest-loopback",qualified=True,stage="passed",peer_sha256=cert),acme_removed=True,four_stopped=True)
    return dict(placement=a,readback=b,challenge=token,acknowledgement=run)
def mac_accept(packet,answer,now):
    a,b=packet["placement"],packet["readback"]
    v=json.loads(answer)
    t=v["observed_at"]
    need(type(t) is int and b["observed_at"]<=t<=now<a["stop"] and type(v["result"].get("qualified")) is bool,"stale Mac verdict")
    need(answer.strip()==compact(v) and v==dict(schema="community-00001-private-mac-route-verdict/1",observed_at=t,placement=H(compact(a).encode()),readback=H(compact(b).encode()),result=dict(qualified=True,boundary="matching-private-readiness",stage="passed")),"Mac verdict differs")
