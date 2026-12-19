"""Read-only Linux address-family indicators. No probes, peer data or network changes."""
import ipaddress
import json
from pathlib import Path
import subprocess


def indicators(addresses, default4, default6):
    out={'global_v6_configured':False,'global_v4_configured':False,
         'shared_v4_range_present':False,'default_v4':default4,'default_v6':default6,
         'inbound_reachability':'UNTESTED','operator_permission':'UNKNOWN',
         'nat_and_isp':'UNKNOWN','public_activation':False}
    for device in addresses:
        if 'UP' not in device['flags'] or 'LOOPBACK' in device['flags']:
            continue
        for row in device.get('addr_info',[]):
            if row.get('scope')!='global' or any(row.get(k) for k in
                 ('tentative','deprecated','dadfailed')) or row.get('valid_life_time')==0:
                continue
            addr=ipaddress.ip_address(row['local'])
            if addr.is_global and not addr.is_multicast and not addr.is_reserved:
                out[f'global_v{addr.version}_configured']=True
            if addr.version==4 and addr in ipaddress.ip_network('100.64.0.0/10'):
                out['shared_v4_range_present']=True
    return out


def read(*options):
    return json.loads(subprocess.check_output(['/usr/sbin/ip','-j',*options],
                      stderr=subprocess.DEVNULL,timeout=5))


if __name__=='__main__':
    try:
        result=indicators(read('address','show'),bool(read('-4','route','show','default')),
                          bool(read('-6','route','show','default')))
    except (OSError,subprocess.SubprocessError,ValueError,KeyError):
        raise SystemExit('Local information unavailable. No reachability conclusion.')
    print(json.dumps(result,sort_keys=True))
