"""Join the two private firewall groups to actual rule IDs and STOP readback.
No provider writes. Pass independent baseline bytes, route and control pins.
"""
from ipaddress import IPv4Address
from payment_provider_stop_readback import digest, need, resource

INGRESS = "revokeSecurityGroupIngress"
EGRESS = "revokeSecurityGroupEgress"


def rules_by_id(rows, groups, account):
    result={}
    for row in rows:
        rid=row["SecurityGroupRuleId"]
        need(resource("sgr",rid) and rid not in result and row["GroupId"] in groups
             and row["GroupOwnerId"]==account and type(row["IsEgress"]) is bool,
             "incorrect account, group or duplicate rule")
        result[rid]=row
    return result


def exact_firewall(rows, baseline, baseline_pin, spec, spec_pin, gateway, endpoint,
                   phase, addresses=()):
    need(digest(spec)==spec_pin and gateway!=endpoint and
         resource("sg",gateway) and resource("sg",endpoint),"unbound scope")
    groups={gateway,endpoint}
    account=spec["account"]
    before=rules_by_id(baseline,groups,account)
    now=rules_by_id(rows,groups,account)
    need(digest([before[k] for k in sorted(before)])==baseline_pin
         and all(now.get(k)==v for k,v in before.items()),"firewall baseline changed")
    for r in before.values():
        if r["GroupId"]==gateway and not r["IsEgress"]:
            need(r["IpProtocol"]=="tcp" and r["FromPort"]==r["ToPort"]==22 and
                 r.get("CidrIpv4","").endswith("/32"),"unexpected existing ingress")
    extra=set(now)-set(before)
    if phase=="closed":
        need(not extra and not addresses,"firewall not restored")
        return {"baseline":True,"temporary":0}
    need(phase in ("internal-check","mac","cellular"),"unknown firewall phase")
    cleanup={c["rule"]:c for c in spec["cleanup"]}
    need(len(cleanup)==len(spec["cleanup"]) and set(cleanup)==extra,
         "temporary permissions differ from timed removals")
    want={"internal-check":0,"mac":1,"cellular":2}[phase]
    need(len(set(addresses))==len(addresses)==want and all(
        IPv4Address(a).is_global and str(IPv4Address(a))==a for a in addresses),
        "wrong private route addresses")
    private=set()
    https=set()
    for rid in extra:
        r=now[rid]
        c=cleanup[rid]
        out=r["IsEgress"]
        need(r["GroupId"]==c["group"]==(endpoint if out else gateway)
             and c["action"]==(EGRESS if out else INGRESS)
             and r["IpProtocol"]=="tcp" and r["FromPort"]==r["ToPort"]
             and not r.get("CidrIpv6") and not r.get("PrefixListId"),"wrong rule type")
        if r["FromPort"]==22:
            need(not r.get("CidrIpv4") and out not in private and
                 r["ReferencedGroupInfo"]["GroupId"]==(gateway if out else endpoint),
                 "unexpected internal SSH peer")
            private.add(out)
        else:
            need(not out and r["FromPort"]==443 and not r.get("ReferencedGroupInfo")
                 and r["CidrIpv4"] not in https,"unapproved web ingress")
            https.add(r["CidrIpv4"])
    need(private==({False} if phase=="internal-check" else {False,True})
         and https=={a+"/32" for a in addresses},"incomplete route")
    return {"baseline":True,"temporary":len(extra),"addresses":len(https)}
