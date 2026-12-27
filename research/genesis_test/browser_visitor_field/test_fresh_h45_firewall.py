"""Synthetic private-route drift tests, no network."""
from unittest import TestCase
from copy import deepcopy
from fresh_h45_firewall import exact_firewall,INGRESS,EGRESS
from payment_provider_stop_readback import digest


class Rules(TestCase):
    def setUp(self):
        self.g,self.e="sg-"+"a"*17,"sg-"+"b"*17
        self.addresses=("1.1.1.1","8.8.8.8")
        self.rows=[]
        self.spec={"account":"000000000001","cleanup":[]}
        for i in range(4):
            out=i==1
            group=self.e if out else self.g
            rid="sgr-"+format(i+1,"017x")
            port=22 if i<2 else 443
            row=dict(SecurityGroupRuleId=rid,GroupId=group,GroupOwnerId=self.spec["account"],
                     IsEgress=out,IpProtocol="tcp",FromPort=port,ToPort=port)
            if i<2:
                row["ReferencedGroupInfo"]=dict(GroupId=self.g if out else self.e)
            else:
                row["CidrIpv4"]=self.addresses[i-2]+"/32"
            self.rows.append(row)
            self.spec["cleanup"].append(dict(group=group,rule=rid,action=EGRESS if out else INGRESS))

    def check(self,rows):
        return exact_firewall(rows,[],digest([]),self.spec,digest(self.spec),self.g,self.e,
                              "cellular",self.addresses)

    def test_cellular(self):
        self.assertEqual(self.check(self.rows)["addresses"],2)
        for i,change in ((3,{"CidrIpv4":"0.0.0.0/0"}),(2,{"ToPort":444}),(0,{"IsEgress":True}),
                         (3,{"FromPort":80}),(1,{"ReferencedGroupInfo":{"GroupId":self.e}}),
                         (2,{"CidrIpv6":"::/0"}),(0,{"IpProtocol":"-1"})):
            altered=deepcopy(self.rows)
            altered[i].update(change)
            with self.assertRaises(ValueError):
                self.check(altered)
        with self.assertRaises(ValueError):
            self.check(self.rows[:-1])
        with self.assertRaises(ValueError):
            self.check(self.rows*2)
