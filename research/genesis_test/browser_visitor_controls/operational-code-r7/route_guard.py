"""Build or verify the scoped AWS shutdown and ingress plan; never calls AWS."""
from dataclasses import dataclass
from ipaddress import IPv4Address
import re
from stop_timing import plan as stop_plan

SAFARI_APPROVAL="Sentinel_224fdb33a8e081919c97a4597fd98971"


def check(ok, error):
    if not ok:
        raise ValueError(error)


def ipv4(address, public=True):
    check(isinstance(address,str) and '/' not in address,'supply one address, not a range')
    a=IPv4Address(address)
    check(a.is_global if public else
          a.is_private and not (a.is_loopback or a.is_link_local or a.is_unspecified),
          'wrong address class')
    return str(a)+'/32'


def perm(port,cidr):
    return [{"IpProtocol":"tcp","FromPort":port,"ToPort":port,"IpRanges":[{"CidrIp":cidr}]}]


@dataclass(frozen=True)
class Trial:
    approval:str
    gateway:str
    seats:tuple
    gateway_group:str
    endpoint_group:str
    gateway_private:str
    endpoint_private:str
    owner_cellular:str
    probe_ipv4:str
    start:int
    acme_stop:int
    seats_stop:int
    gateway_stop:int
    raw_traffic_cap_removed_by:str

    def plan(self):
        check(self.approval==SAFARI_APPROVAL,"no exact consent")
        check(len(set(self.seats))==len(self.seats)==4 and self.gateway not in self.seats,
              "wrong target count")
        check(all(re.fullmatch(r'i-[a-f0-9]{17}',x) for x in (self.gateway,*self.seats)),
              "malformed EC2 target")
        check(self.gateway_group!=self.endpoint_group and all(re.fullmatch(r'sg-[a-f0-9]{17}',x)
              for x in (self.gateway_group,self.endpoint_group)),"unexpected firewall target")
        check(self.raw_traffic_cap_removed_by=="Sentinel_1bc6ffb918fc8191a36ea1adf167bf36",
              "missing exact scoped owner amendment")
        timing=stop_plan(self.start)
        check((self.acme_stop,self.seats_stop,self.gateway_stop)==
              (timing.aws_close_challenge,timing.aws_stop_validators,timing.aws_stop_edge),
              "does not match exact independent cutoff plan")
        gw=ipv4(self.gateway_private,False)
        ep=ipv4(self.endpoint_private,False)
        owner=ipv4(self.owner_cellular)
        probe=ipv4(self.probe_ipv4)
        check(gw!=ep,"endpoint and gateway must differ")
        actions={
          "stop-validators":(self.seats_stop,"stopInstances",{"InstanceIds":sorted(self.seats)}),
          "stop-gateway":(self.gateway_stop,"stopInstances",{"InstanceIds":[self.gateway]}),
          "close-challenge":(self.acme_stop,"revokeSecurityGroupIngress",
                             {"GroupId":self.gateway_group,"IpPermissions":perm(80,"0.0.0.0/0")}),
          "close-private-ssh":(self.gateway_stop,"revokeSecurityGroupIngress",
                               {"GroupId":self.gateway_group,"IpPermissions":perm(22,ep)}),
          "close-private-egress":(self.gateway_stop,"revokeSecurityGroupEgress",
                                  {"GroupId":self.endpoint_group,"IpPermissions":perm(22,gw)}),
        }
        for role,cidr in (("owner",owner),("probe",probe)):
            if role=="probe" and cidr==owner:continue
            for port in (443,8443):
                actions[f"close-{role}-{port}"]=(self.gateway_stop,"revokeSecurityGroupIngress",
                    {"GroupId":self.gateway_group,"IpPermissions":perm(port,cidr)})
        return actions

    def verify(self,result):
        """Require independently normalized, exact enabled schedule payloads and cutoffs."""
        wanted=self.plan()
        check(set(result)==set(wanted),"unexpected or missing scheduled action")
        for name, (at, op, body) in wanted.items():
            check(result[name]=={"at":at,"operation":op,"arguments":body,"enabled":True,
                                 "flexible_window":"OFF","retry_attempts":0},
                  "altered scheduled action: "+name)
        return "STOP_AND_INGRESS_PAYLOADS_MATCH"
