"""Refresh ephemeral Ubuntu access immediately before a pinned H45 SSH connection.
Only the matching public key leaves the controller. No change to authorized_keys.
"""
import base64,json,os,re,stat,subprocess,time
from pathlib import Path
from fresh_h45_link import need
from fresh_h45_provider import digest,SEATS


def public(identity):
    path=Path(identity)
    for p in (path,Path(identity+'.pub')):
        s=p.lstat()
        need(p.is_absolute() and p.resolve(strict=True)==p and s.st_uid==os.geteuid()
             and s.st_nlink==1 and stat.S_ISREG(s.st_mode) and 0<s.st_size<=4096
             and not s.st_mode & (0o077 if p==path else 0o022))
    raw=p.read_bytes()
    need(len(raw.splitlines())==1)
    kind,key,*_=raw.split()
    binary=base64.b64decode(key,validate=True)
    need(kind==b'ssh-ed25519' and len(binary)==51 and binary.startswith(
         b'\0\0\0\x0bssh-ed25519\0\0\0\x20'))
    derived=subprocess.check_output(['/usr/bin/ssh-keygen','-y','-P','','-f',identity],
           stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
    need(derived.split()[:2]==[kind,key])
    return (kind+b' '+key).decode('ascii')


def refresh(cfg,plan,seat=None):
    stop=plan['stop']['at']
    need(seat is None or seat in SEATS)
    row=cfg if seat is None else cfg['seats'][seat]
    target=plan['gateway'] if seat is None else plan['seats'][seat]
    ident=row['instance']
    need(re.fullmatch('i-[0-9a-f]{17}',ident) and digest({'host':ident})==target['host']
         and cfg['aws'] in ('/usr/local/bin/aws','/usr/bin/aws')
         and re.fullmatch('[0-9]{12}',cfg['account']) and plan['approved_from']<=time.time()<stop)
    key=public(cfg['identity'])
    def aws(*args):
        remaining=stop-time.time()
        need(remaining>0)
        return json.loads(subprocess.check_output(
            [cfg['aws'],'--region','us-east-2','--no-cli-pager','--output','json',*args],
            stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=min(15,remaining)))
    who=aws('sts','get-caller-identity')
    need(who['Account']==cfg['account'] and digest({'operator':who['Arn']})==cfg['operator'])
    reservation,=aws('ec2','describe-instances','--instance-ids',ident)['Reservations']
    instance,=reservation['Instances']
    zone=instance['Placement']['AvailabilityZone']
    need(reservation['OwnerId']==cfg['account'] and instance['InstanceId']==ident
         and instance['State']['Name']=='running' and re.fullmatch('us-east-2[a-z]',zone))
    if seat is not None:
        disks=instance['BlockDeviceMappings']
        need(len(disks)==2 and all(d['Ebs']['Status']=='attached' for d in disks)
             and {d['DeviceName']:d['Ebs']['VolumeId'] for d in disks}==
             {instance['RootDeviceName']:row['root_volume'],'/dev/sdf':row['volume']}
             and digest({'volume':row['volume']})==target['volume'])
    need(aws('ec2-instance-connect','send-ssh-public-key','--instance-id',ident,
             '--availability-zone',zone,'--instance-os-user','ubuntu',
             '--ssh-public-key',key)['Success'] is True and time.time()<stop)
