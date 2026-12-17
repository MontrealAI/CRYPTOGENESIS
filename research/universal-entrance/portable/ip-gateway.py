"""Opt-in Certbot adapter for an already approved dedicated TEST edge.
Default prints a plan only. No listener, firewall edit or service installation.
Use a separate dedicated Certbot installation and an existing ACME account.
"""
import argparse
import ipaddress
import json
from pathlib import Path
import subprocess

def plan(ip, mode, root, action):
    addr = ipaddress.ip_address(ip)
    if (not addr.is_global or addr.is_multicast or '%' in ip or
        getattr(addr, 'ipv4_mapped', None) is not None or str(addr) != ip):
        raise ValueError('A canonical public unicast IP is required')
    if not root.is_absolute() or '..' in root.parts:
        raise ValueError('Absolute challenge root required')
    name = 'sovereign-test-' + mode + '-' + addr.packed.hex()
    cmd = ['certbot', action, '--non-interactive', '--cert-name', name]
    if action == 'certonly':
        cmd += ['--preferred-profile', 'shortlived', '--webroot',
                '--webroot-path', str(root), '--ip-address', ip]
    if mode == 'staging':
        cmd.append('--staging')
    else:
        cmd += ['--deploy-hook', '/usr/local/libexec/sovereign-test-reload']
    return cmd

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ip')
    parser.add_argument('root', type=Path)
    parser.add_argument('action', choices=['certonly','renew'])
    parser.add_argument('--mode', choices=['staging','production'], default='staging')
    parser.add_argument('--execute-approved', action='store_true')
    args = parser.parse_args()
    cmd = plan(args.ip,args.mode,args.root,args.action)
    print(json.dumps(cmd))
    if args.execute_approved:
        # Operator-provisioned policy, isolated from public and writable app data.
        policy = Path('/etc/sovereign-test/ip-https.json')
        if policy.is_symlink() or policy.stat().st_uid != 0 or policy.stat().st_mode & 0o022:
            raise SystemExit('Unsafe approval file')
        if json.loads(policy.read_bytes()) != dict(ip=args.ip, webroot=str(args.root),
                mode=args.mode, approved=True, zeroIncrementalCost=True):
            raise SystemExit('No matching operator authorization')
        if not args.root.is_dir() or args.root.resolve()!=args.root:
            raise SystemExit('Existing dedicated webroot required')
        subprocess.run(cmd,check=True)
