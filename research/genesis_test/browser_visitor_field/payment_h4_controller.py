"""Bind a new H4 field decision, provider readback and fixed inactive delivery.

Read-only helpers: this module returns the one eligible SSH command and
accepts a narrow route receipt. It never calls AWS or SSH, opens a key,
creates an authority, arms a schedule, or starts any software. The caller
must authenticate the private provider and browser observations independently.
"""
import base64
import hashlib
import ipaddress
import json
import os
import re
import stat
import shlex
from pathlib import Path, PurePosixPath
from payment_provider_stdio import digest as native_digest

import payment_boot_delivery as wire
import payment_provider_gate as provider

SOURCE_ARCHIVE_SHA='4b0d1500492fcab1a877de7c34d1ed3e32b19b9788c41419d53ebac5649818ff'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def shape(doc, names):
    need(type(doc) is dict and set(doc) == set(names.split()), 'unexpected scope fields')
    return doc


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def rid(kind, value):
    return type(value) is str and re.fullmatch(kind+r'-(?:[0-9a-f]{8}|[0-9a-f]{17})',value) is not None


def path(value):
    return (type(value) is str and re.fullmatch(r'/[A-Za-z0-9_./-]+',value) is not None
            and str(PurePosixPath(value)) == value and '..' not in PurePosixPath(value).parts)


def trusted_host_keys(raw, rows):
    """Validate the actual private known_hosts bytes, without reading the SSH key."""
    lines = raw.decode('ascii').splitlines()
    need(len(lines) == 4, 'wrong known_hosts count')
    found = {}
    for line in lines:
        alias, algo, encoded = line.split(' ')
        need(alias.startswith('community-00001-') and algo=='ssh-ed25519', 'wrong host alias/type')
        seat = alias.removeprefix('community-00001-')
        key = base64.b64decode(encoded, validate=True)
        need(seat not in found and seat in rows
             and len(key)==51 and key.startswith(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'),
             'bad or unequal host key')
        found[seat] = h(key)
    need(found == {n:x['fingerprint'] for n,x in rows.items()}, 'measured host fingerprint differs')


def validate_plan(plan, decision_raw, decision_sha, transport, known_hosts, now):
    """The pinned decision must be independently acquired, never generated here."""
    plan_sha=provider.inspect(plan)['plan_sha']
    need(plan['bundle']==SOURCE_ARCHIVE_SHA and plan['bootstrap']==wire.BOOTSTRAP,
         'wrong inactive archive or bootstrap in provider plan')
    need(pin(decision_sha) and h(decision_raw)==decision_sha,'unauthenticated H4 decision bytes')
    decision=shape(wire.decode(decision_raw),'schema plan run transport action approved_from expires')
    need(decision['schema']=='community-00001-private-h4-controller-decision/1'
         and decision['plan']==plan_sha and decision['run']==plan['run']
         and decision['transport']==provider.digest(transport)
         and decision['action']==provider.ACTION
         and decision['approved_from']==plan['approved_from'] and decision['expires']==plan['expires']
         and type(now) is int and decision['approved_from']<=now<plan['stop']['at'],
         'wrong, expired or not-yet-current H4 authority')
    shape(transport,'account operator endpoint aws known_hosts identity known_hosts_sha seats')
    need(type(transport['account']) is str and re.fullmatch('[0-9]{12}',transport['account'])
         and pin(transport['operator']) and rid('eice',transport['endpoint'])
         and all(path(transport[k]) for k in ('aws','known_hosts','identity'))
         and PurePosixPath(transport['aws']).name=='aws'
         and transport['known_hosts']!=transport['identity']
         and pin(transport['known_hosts_sha']) and h(known_hosts)==transport['known_hosts_sha'],
         'unbound private Mac transport')
    shape(transport['seats'],' '.join(sorted(provider.SEATS)))
    for n,row in transport['seats'].items():
        shape(row,'instance volume root_volume node')
        p=plan['seats'][n]
        need(rid('i',row['instance']) and rid('vol',row['volume']) and rid('vol',row['root_volume'])
             and row['volume']!=row['root_volume']
             and isinstance(row['node'],str) and re.fullmatch('/dev/nvme[0-9]+n[0-9]+',row['node'])
             and provider.digest({'host':row['instance']})==p['host']
             and provider.digest({'volume':row['volume']})==p['volume'],
             'transport endpoint is outside the four original seats')
    root={x['root_volume'] for x in transport['seats'].values()}
    need(len(root)==4 and not root.intersection(x['volume'] for x in transport['seats'].values()),
         'original boot and state volume fences overlap')
    trusted_host_keys(known_hosts,plan['seats'])
    return plan_sha


def ready_route(plan, evidence, expected_gateway, challenge, earliest, now):
    """Validate independently observed health after the gateway has booted.

    The certificate chain and IP SAN must have been checked by an independent
    TLS client. This helper takes the observer's evidence, not a certificate
    supplied by the gateway as proof of its own trust.
    """
    shape(evidence,'challenge observed_at instance public_ipv4 origin certificate build '
                   'challenge_route_removed owner_only grant_path_closed certified_floor')
    cert=shape(evidence['certificate'],'verified_system_trust ip_san not_before not_after')
    ip=ipaddress.IPv4Address(evidence['public_ipv4'])
    need(ip.is_global and not ip.is_multicast and evidence['public_ipv4']==str(ip)
         and evidence['origin']=='https://'+str(ip) and evidence['instance']==expected_gateway
         and rid('i',expected_gateway)
         and provider.digest({'host':expected_gateway})==plan['gateway']['host'],
         'not the fresh IPv4 origin of the exact existing gateway')
    need(pin(challenge) and evidence['challenge']==challenge
         and type(evidence['observed_at']) is int and earliest<=evidence['observed_at']<=now<plan['stop']['at']
         and cert['verified_system_trust'] is True and cert['ip_san']==str(ip)
         and type(cert['not_before']) is type(cert['not_after']) is int
         and cert['not_before']<=now<plan['stop']['at']<=cert['not_after'],
         'untrusted or stale private TLS binding')
    need(evidence['build']==plan['gateway_build'] and evidence['certified_floor']==provider.H3
         and all(evidence[k] is True for k in ('challenge_route_removed','owner_only','grant_path_closed')),
         'gateway build, challenge cleanup or payment-only floor not independently verified')
    return evidence['origin']


def boot_source_argv(plan, decision, decision_sha, transport, known_hosts, who,
                     observation_raw, route_evidence, gateway_instance, challenge, earliest, now,
                     seat, wire_bytes, wire_sha, case_sha):
    """Select only the inactive exact command. Never reconnect an ambiguous run."""
    scope=validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    shape(who,'Account Arn')
    need(who['Account']==transport['account'] and type(who['Arn']) is str
         and bool(re.fullmatch(r'arn:aws:(?:sts|iam)::'+transport['account']+r':[A-Za-z0-9+=,.@_/-]+',who['Arn']))
         and provider.digest({'operator':who['Arn']})==transport['operator'],
         'wrong authenticated AWS account')
    observation=wire.decode(observation_raw)
    provider.verify(plan,observation,challenge,'gateway-ready',earliest,now)
    ready_route(plan,route_evidence,gateway_instance,challenge,earliest,now)
    need(seat in provider.SEATS,'only original validator seats are eligible')
    raw=wire.inspect(wire_bytes,wire_sha,case_sha,plan['run'],seat,
                     wire.INSTALLER,wire.FENCE,wire.SOURCE,wire.BOOTSTRAP)
    case=shape(wire.decode(raw['seat-case.json']),
               'schema seat run volume root_volume node decision provider_plan stop_readback expires')
    p=transport['seats'][seat]
    need(raw['seat-case.json']==wire.json.dumps(case,sort_keys=True,separators=(',',':'),
                                              ensure_ascii=True).encode()+b'\n'
         and case.get('decision')==decision_sha and case.get('provider_plan')==scope
         and case.get('stop_readback')==h(observation_raw) and case.get('expires')==plan['stop']['at']
         and all(case.get(k)==p[k] for k in ('node','volume','root_volume')),
         'archive is not linked to the exact armed case and original devices')
    cmd=wire.fixed_remote_command(wire_bytes,case_sha,plan['run'],seat,wire_sha)
    return _pinned_ssh(transport,plan,seat,cmd,now)


def _pinned_ssh(transport,plan,seat,command,now):
    p=transport['seats'][seat]
    duration=min(3600,plan['stop']['at']-now) # EICE service maximum; not an operating cap.
    proxy=shlex.join([transport['aws'],'--no-cli-pager','--region','us-east-2',
        'ec2-instance-connect','open-tunnel','--instance-id',p['instance'],
        '--instance-connect-endpoint-id',transport['endpoint'],'--remote-port','22',
        '--max-tunnel-duration',str(duration)])
    return ['/usr/bin/ssh','-F','/dev/null','-T','-o','BatchMode=yes',
            '-o','StrictHostKeyChecking=yes','-o','HostKeyAlgorithms=ssh-ed25519',
            '-o','GlobalKnownHostsFile=/dev/null','-o','UpdateHostKeys=no',
            '-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','ClearAllForwardings=yes',
            '-o','ControlMaster=no','-o','ControlPath=none','-i',transport['identity'],
            '-o','UserKnownHostsFile='+transport['known_hosts'],
            '-o','HostKeyAlias=community-00001-'+seat,'-o','ProxyCommand='+proxy,'ubuntu@dummy',command]


def preview_source_argv(plan,decision,decision_sha,transport,known_hosts,who,
                        observation_raw,route_evidence,gateway_instance,challenge,earliest,now,
                        seat,preview_bytes,preview_sha,bootstrap_sha):
    """Return only the separately pinned readonly original-seat diagnostic command."""
    # Local import avoids the preflight input module's dependency on validation.
    import payment_h4_preview_delivery as preview
    scope=validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    shape(who,'Account Arn')
    need(who['Account']==transport['account'] and type(who['Arn']) is str
         and re.fullmatch(r'arn:aws:(?:sts|iam)::'+transport['account']+r':[A-Za-z0-9+=,.@_/-]+',who['Arn'])
         and provider.digest({'operator':who['Arn']})==transport['operator'],'wrong authenticated AWS principal')
    provider.verify(plan,wire.decode(observation_raw),challenge,'gateway-ready',earliest,now)
    ready_route(plan,route_evidence,gateway_instance,challenge,earliest,now)
    need(seat in provider.SEATS,'only original validator seats are eligible')
    raw, cfg=preview.unpack(preview_bytes,preview_sha,bootstrap_sha,plan['run'],seat,
                            decision_sha,wire.SOURCE,preview.WAL_SOURCE,preview.REVIEW)
    guest=cfg['guest_config']
    expected={'run':plan['run'],'decision':decision_sha,'stop':plan['stop']['at'],
              'h3_tip':provider.H3,'devices':{n:r['volume'] for n,r in plan['seats'].items()}}
    need(guest['scope']==expected and native_digest(expected)==guest['scope_pin']
         and guest['not_before']==plan['approved_from']
         and all(guest[k]==transport['seats'][seat][k] for k in ('node','volume','root_volume'))
         and native_digest(guest)==cfg['guest_config_pin'],'preview is not bound to the original approved devices')
    readback=wire.decode(raw['provider/stop-readback.json'])
    need(readback=={'decision':decision_sha,'scope':guest['scope_pin'],'seat':seat,
                   'device':expected['devices'][seat],'stop':plan['stop']['at'],
                   'independent_stop_verified':True},'preview STOP receipt does not match the approved scope')
    cmd=preview.fixed_preview_command(preview_bytes,preview_sha,bootstrap_sha,
                                      plan['run'],seat,decision_sha)
    return _pinned_ssh(transport,plan,seat,cmd,now)


def claim_boot_source_argv(private_claims, **inputs):
    """Durably consume one seat delivery before an external runner may send.

    A failure or ambiguous response still consumes the claim. Do not remove
    a claim to retry. The controller must reconcile by the original run/seat.
    """
    argv=boot_source_argv(**inputs)
    _claim(private_claims,inputs,'source',inputs['wire_sha'])
    return argv


def claim_preview_source_argv(private_claims, **inputs):
    argv=preview_source_argv(**inputs)
    _claim(private_claims,inputs,'preview',inputs['preview_sha'])
    return argv


def _claim(private_claims, inputs, label, wire_sha):
    directory=Path(private_claims)
    need(directory.is_absolute() and directory.resolve(strict=True)==directory,
         'noncanonical claim directory')
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    dfd=os.open(directory,flags)
    try:
        s=os.fstat(dfd)
        need(s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,
             'claim directory not owner-only')
        plan=inputs['plan'];seat=inputs['seat']
        name='h4-'+label+'-'+plan['run']+'-'+seat+'.claim'
        record=wire.json.dumps({'run':plan['run'],'seat':seat,'wire':wire_sha,
                                'decision':inputs['decision_sha']},sort_keys=True,
                                separators=(',',':')).encode()+b'\n'
        fw=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC
        fd=os.open(name,fw,0o600,dir_fd=dfd)
        with os.fdopen(fd,'wb') as out:
            out.write(record)
            out.flush()
            os.fsync(out.fileno())
        os.fsync(dfd)
    finally:
        os.close(dfd)
