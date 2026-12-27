"""No provider calls. Only the new public-rule boundary is exercised."""
from community_public_guard import public_rules, digest, INGRESS, EGRESS
from copy import deepcopy

gateway,endpoint="sg-00000001","sg-00000002"
cfg=dict(gateway_group=gateway,endpoint_group=endpoint,account="000000000000")
spec=dict(account=cfg["account"],cleanup=[])
rows=[]
for n,(out,port) in enumerate([(False,443),(True,22),(False,22)]):
    group=endpoint if out else gateway
    rid="sgr-%08d"%n
    rule=dict(GroupId=group,GroupOwnerId=cfg["account"],SecurityGroupRuleId=rid,
              IsEgress=out,IpProtocol="tcp",FromPort=port,ToPort=port)
    if port==443:rule.update(CidrIpv4="0.0.0.0/0")
    else:rule.update(ReferencedGroupInfo=dict(GroupId=gateway if out else endpoint))
    rows.append(rule)
    spec["cleanup"].append(dict(rule=rid,group=group,action=EGRESS if out else INGRESS))
def verify(r):
    public_rules(cfg,[],digest([]),r,spec)
verify(rows)
for change in (dict(FromPort=80,ToPort=80),dict(CidrIpv6="::/0"),dict(CidrIpv4="192.0.2.1/32"),
               dict(SecurityGroupRuleId="sgr-99999999"),dict(IsEgress=True)):
    test=deepcopy(rows)
    test[0].update(change)
    try:verify(test)
    except ValueError:continue
    raise AssertionError(change)
try:verify(rows[:2]+[dict(rows[2],CidrIpv4="0.0.0.0/0")])
except ValueError:print("PASS scoped HTTPS, internal SSH, exact rule IDs, no HTTP")
else:raise AssertionError()
