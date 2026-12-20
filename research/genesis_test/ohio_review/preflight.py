"""Offline Ohio Community TEST 00001 inventory review. Never authorizes startup.

Use private, contemporaneous, unfiltered EC2 describe-instances (four targets),
describe-volumes (their attached devices), describe-security-groups (the one
shared private validator SG) and describe-instance-credit-specifications (the
exact same four instance IDs) JSON files. Only inspect the proposed four-seat
topology. No AWS client, cloud requests, key reads or signer launch.
"""
import argparse
import json
import re
from pathlib import Path

GP3_BASELINE_IOPS = 3000
GP3_BASELINE_MIB_S = 125


class Hold(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def unique(fields):
    out = {}
    for key, value in fields:
        require(key not in out, 'duplicate field')
        out[key] = value
    return out


def inventory(instances, volumes, groups, credits, *, owner, group, peer_port):
    require(re.fullmatch(r'[0-9]{12}', owner), 'owner')
    require(re.fullmatch(r'sg-[a-f0-9]{17}', group), 'group')
    require(type(peer_port) is int and 1024 <= peer_port <= 65535, 'private port')
    sg, = groups['SecurityGroups']
    require(sg['OwnerId'] == owner and sg['GroupId'] == group, 'group owner')
    rule, = sg['IpPermissions']
    require(rule['IpProtocol'] == 'tcp' and rule['FromPort'] == rule['ToPort'] == peer_port,
            'private peer port only')
    require(not any(rule.get(k) for k in ('IpRanges', 'Ipv6Ranges', 'PrefixListIds')),
            'address-based ingress')
    pair, = rule['UserIdGroupPairs']
    require(pair['UserId'] == owner and pair['GroupId'] == group and
            not pair.get('VpcPeeringConnectionId'), 'peer group only')
    devices = unique((v['VolumeId'], v) for v in volumes['Volumes'])
    cpu = unique((entry['InstanceId'], entry['CpuCredits'])
                 for entry in credits['InstanceCreditSpecifications'])
    require(len(cpu) == 4, 'exact four CPU modes')
    hosts, seats, used = set(), set(), set()
    for reservation in instances['Reservations']:
        require(reservation['OwnerId'] == owner, 'account mismatch')
        for host in reservation['Instances']:
            iid = host['InstanceId']
            require(re.fullmatch(r'i-[0-9a-f]{17}', iid) and iid not in hosts, 'host reuse')
            hosts.add(iid)
            require(cpu.get(iid) == 'standard', 'Standard CPU credits required')
            az = host['Placement']['AvailabilityZone']
            require(re.fullmatch(r'us-east-2[a-z]', az) and host['VpcId'] == sg['VpcId'],
                    'Ohio private VPC')
            require(host['State']['Name'] == 'stopped', 'review stopped hosts only')
            require(host['InstanceType'] == 't3.small' and host['Architecture'] == 'x86_64',
                    'sizing mismatch')
            require(host['MetadataOptions']['HttpTokens'] == 'required' and
                    host['MetadataOptions']['State'] == 'applied', 'metadata')
            tags = unique((t['Key'], t['Value']) for t in host['Tags'])
            seat = tags['CommunityTestSeat']
            require(tags['Network'] == 'SOVEREIGN Community TEST 00001' and
                    seat in ('seat-a', 'seat-b', 'seat-c', 'seat-d') and seat not in seats,
                    'TEST seat binding')
            seats.add(seat)
            nic, = host['NetworkInterfaces']
            require(not host.get('PublicIpAddress') and not host.get('Ipv6Address') and
                    not nic.get('Association') and not nic.get('Ipv6Addresses') and
                    not nic.get('Ipv6Prefixes') and nic['VpcId'] == sg['VpcId'] and
                    all(not ip.get('Association') for ip in nic['PrivateIpAddresses']),
                    'private IPv4 only')
            member, = nic['Groups']
            require(member['GroupId'] == group, 'private group')
            mappings = unique((b['DeviceName'], b['Ebs']) for b in host['BlockDeviceMappings'])
            require(len(mappings) == 2 and host['RootDeviceName'] in mappings, 'root and state')
            total = 0
            for name, disk in mappings.items():
                vid = disk['VolumeId']
                require(re.fullmatch(r'vol-[a-f0-9]{17}', vid) and vid not in used, 'volume reuse')
                used.add(vid)
                v = devices[vid]
                require(v['AvailabilityZone'] == az and v['VolumeType'] == 'gp3' and
                        v['Encrypted'] is True and v['MultiAttachEnabled'] is False and
                        v['State'] == 'in-use', 'exclusive encrypted gp3')
                require(type(v.get('Iops')) is int and v['Iops'] == GP3_BASELINE_IOPS and
                        type(v.get('Throughput')) is int and v['Throughput'] == GP3_BASELINE_MIB_S,
                        'baseline gp3 performance required')
                attachment, = v['Attachments']
                require(attachment['InstanceId'] == iid and attachment['Device'] == name and
                        attachment['State'] == disk['Status'] == 'attached' and
                        attachment['DeleteOnTermination'] is disk['DeleteOnTermination'],
                        'attachment mismatch')
                if name != host['RootDeviceName']:
                    require(disk['DeleteOnTermination'] is False and not v.get('SnapshotId'),
                            'retain dedicated fresh state')
                require(type(v['Size']) is int and v['Size'] > 0, 'disk size')
                total += v['Size']
            require(total == 20, 'storage budget mismatch')
    require(set(cpu) == hosts, 'CPU readback matches exact seat IDs')
    require(len(seats) == 4 and used == set(devices), 'exact four seats and eight devices')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('instances', 'volumes', 'groups', 'credits'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--owner', required=True)
    parser.add_argument('--group', required=True)
    parser.add_argument('--peer-port', required=True, type=int)
    args = parser.parse_args()
    try:
        records = []
        for path in (args.instances, args.volumes, args.groups, args.credits):
            with path.open('rb') as f:
                data = f.read(2**20 + 1)
            require(len(data) <= 2**20, 'inventory bound')
            records.append(json.loads(data, object_pairs_hook=unique))
        inventory(*records, owner=args.owner, group=args.group, peer_port=args.peer_port)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise SystemExit('HOLD / ARRÊT — inconsistent or incomplete private inventory')
    print('Inventory consistent / Inventaire cohérent. HOLD / ARRÊT. activation=false')
