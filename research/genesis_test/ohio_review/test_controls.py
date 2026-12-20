import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from preflight import Hold, inventory, unique
from local_lock import exclusive_state


def sample():
    owner = '000000000000'
    group = 'sg-' + 'a' * 17
    az = 'us-east-2a'
    pair = dict(UserId=owner, GroupId=group)
    rule = dict(IpProtocol='tcp', FromPort=9555, ToPort=9555, UserIdGroupPairs=[pair])
    sg = dict(OwnerId=owner, GroupId=group, VpcId='test', IpPermissions=[rule])
    hosts, volumes = [], []
    for index, seat in enumerate('abcd'):
        iid = f'i-{index:017x}'
        tags = dict(Network='SOVEREIGN Community TEST 00001', CommunityTestSeat='seat-' + seat)
        nic = dict(Groups=[dict(GroupId=group)], VpcId='test', PrivateIpAddresses=[{}])
        blocks = []
        for j, name in enumerate(('/dev/sda1', '/dev/sdf')):
            vid = f'vol-{2*index+j:017x}'
            ebs = dict(VolumeId=vid, Status='attached', DeleteOnTermination=j == 0)
            blocks.append(dict(DeviceName=name, Ebs=ebs))
            att = dict(InstanceId=iid, Device=name, State='attached', DeleteOnTermination=j == 0)
            volumes.append(dict(VolumeId=vid, AvailabilityZone=az, VolumeType='gp3',
                                Encrypted=True, MultiAttachEnabled=False, State='in-use',
                                Attachments=[att], Size=10, Iops=3000, Throughput=125))
        hosts.append(dict(InstanceId=iid, Placement=dict(AvailabilityZone=az), VpcId='test',
                          State=dict(Name='stopped'), InstanceType='t3.small', Architecture='x86_64',
                          MetadataOptions=dict(HttpTokens='required', State='applied'),
                          Tags=[dict(Key=k, Value=v) for k, v in tags.items()],
                          NetworkInterfaces=[nic], RootDeviceName='/dev/sda1', BlockDeviceMappings=blocks))
    return ((dict(Reservations=[dict(OwnerId=owner, Instances=hosts)]), dict(Volumes=volumes),
            dict(SecurityGroups=[sg]), dict(InstanceCreditSpecifications=[
                dict(InstanceId=host['InstanceId'], CpuCredits='standard') for host in hosts])),
            dict(owner=owner, group=group, peer_port=9555))


class Review(unittest.TestCase):
    def test_reference(self):
        records, args = sample()
        inventory(*records, **args)

    def test_duplicate(self):
        with self.assertRaises(Hold):
            unique([('seat', 'a'), ('seat', 'b')])

    def test_refusals(self):
        for index, change in enumerate([
            lambda h,v,s: h.pop(),
            lambda h,v,s: h[0].update(InstanceId=h[1]['InstanceId']),
            lambda h,v,s: h[0].update(Tags=h[1]['Tags']),
            lambda h,v,s: h[0]['Placement'].update(AvailabilityZone='us-east-1a'),
            lambda h,v,s: h[0].update(PublicIpAddress='example'),
            lambda h,v,s: h[0]['NetworkInterfaces'][0].update(Ipv6Addresses=[{}]),
            lambda h,v,s: h[0]['NetworkInterfaces'][0]['PrivateIpAddresses'][0].update(Association={'x':1}),
            lambda h,v,s: h[0]['State'].update(Name='running'),
            lambda h,v,s: h[0]['MetadataOptions'].update(HttpTokens='optional'),
            lambda h,v,s: v[1].update(Encrypted=False),
            lambda h,v,s: v[1].update(MultiAttachEnabled=True),
            lambda h,v,s: v[1].update(SnapshotId='copy'),
            lambda h,v,s: v[1].update(Size=11),
            lambda h,v,s: v[1]['Attachments'].append({}),
            lambda h,v,s: v[1]['Attachments'][0].update(InstanceId=h[1]['InstanceId']),
            lambda h,v,s: v[1]['Attachments'][0].update(DeleteOnTermination=True),
            lambda h,v,s: h[0]['BlockDeviceMappings'][1]['Ebs'].update(VolumeId=v[0]['VolumeId']),
            lambda h,v,s: s.update(IpRanges=[{}]),
            lambda h,v,s: s.update(FromPort=22),
            lambda h,v,s: s['UserIdGroupPairs'][0].update(UserId='111111111111')
        ]):
            with self.subTest(index=index):
                records, args = sample()
                change(records[0]['Reservations'][0]['Instances'], records[1]['Volumes'],
                       records[2]['SecurityGroups'][0]['IpPermissions'][0])
                with self.assertRaises(ValueError):
                    inventory(*records, **args)

    def test_cost_setting_refusals(self):
        for label, change in {
            'unlimited-default': lambda v,c: c[3].update(CpuCredits='unlimited'),
            'missing-mode': lambda v,c: c[2].pop('CpuCredits'),
            'missing-instance': lambda v,c: c.pop(),
            'unrelated-instance': lambda v,c: c[2].update(InstanceId='i-'+'f'*17),
            'duplicate-instance': lambda v,c: c[2].update(InstanceId=c[0]['InstanceId']),
            'extra-instance': lambda v,c: c.append(dict(InstanceId='i-'+'f'*17,CpuCredits='standard')),
            'premium-root-iops': lambda v,c: v[0].update(Iops=3001),
            'premium-state-throughput': lambda v,c: v[7].update(Throughput=126),
            'missing-throughput': lambda v,c: v[1].pop('Throughput'),
            'string-iops': lambda v,c: v[2].update(Iops='3000'),
            'float-throughput': lambda v,c: v[3].update(Throughput=125.0),
        }.items():
            with self.subTest(label=label):
                records, args = sample()
                change(records[1]['Volumes'], records[3]['InstanceCreditSpecifications'])
                with self.assertRaises((Hold, KeyError)):
                    inventory(*records, **args)

    def test_child_inherits_lock_until_exit(self):
        with tempfile.TemporaryDirectory() as d:
            dev = os.stat(d).st_dev
            with exclusive_state(d, device=dev) as fd:
                child = subprocess.Popen([sys.executable, '-ISB', '-c', 'input()'],
                                         stdin=subprocess.PIPE, pass_fds=(fd,))
            try:
                with self.assertRaises(BlockingIOError), exclusive_state(d, device=dev):
                    pass
            finally:
                child.communicate(b'quit\n', timeout=5)
            self.assertEqual(child.returncode, 0)
            with exclusive_state(d, device=dev):
                pass

    def test_wrong_binding(self):
        with tempfile.TemporaryDirectory() as d:
            dev = os.stat(d).st_dev
            with self.assertRaises(PermissionError), exclusive_state(d, device=dev+1):
                pass
            link = Path(d) / 'alias'
            link.symlink_to(d)
            with self.assertRaises(OSError), exclusive_state(link, device=dev):
                pass
            os.chmod(d, 0o750)
            with self.assertRaises(PermissionError), exclusive_state(d, device=dev):
                pass
