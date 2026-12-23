"""Private operator-side adapter. Run with independently pinned authorized inputs.
No creation of AWS resources, approval, wallet code, signer, or Genesis.
"""
import os,sys,time,base64,shlex,subprocess,json,io,secrets,select
from zipfile import ZipFile
from pathlib import Path
from fresh_h45_link import need,fingerprint as h
from fresh_h45_relay import encode,parse
from fresh_h45_provider import digest,GENESIS,H3,SEATS
from fresh_h45_records import record
from fresh_h45_original_inputs import load,OUTER
from fresh_h45_settlement_page import Page,unpack
from fresh_h45_gateway_connection import transport
from fresh_h45_instance_connect import refresh
from fresh_h45_certificate import ARCHIVE,PROBE
from cryptogenesis.crypto import OpenSSLCrypto

def read(p):return json.loads(p.read_bytes())

def original(paths,tr):
    return load(Path(paths['archive_path']),Path(paths['index_path']).read_bytes(),
        Path(paths['wal_path']).read_bytes(),
        {s:digest(dict(volume=v['volume'])) for s,v in tr['seats'].items()},OpenSSLCrypto())

def prepare(w,base,stage,guest,report,source,host_pin,keys_pin,*,resume=None):
    from fresh_h45_delivery import BOOT,SOURCE,derive
    from fresh_h45_gateway_install import MODULES
    from fresh_h45_edge import source as edge
    from fresh_h45_https import socket_edge
    os.umask(0o077)
    cfg=read(next(base.rglob('inventory.json')))
    need(cfg['schedules']==[])
    rows=[read(p) for p in base.rglob('aws_private.json')]
    need(rows and len({digest(row['seats']) for row in rows})==1)
    v=rows[0]
    known=Path(v['known_hosts'])
    need(h(known.read_bytes())==keys_pin)
    g=next(base.rglob('gateway-ssm-49160-known-hosts'))
    need(h(g.read_bytes())==host_pin)
    nodes=read(report)['nodes']
    seats={}
    keys={}
    for line in known.read_text().splitlines():
        alias,kind,value=line.split()
        seat=alias.removeprefix('community-00001-')
        ident=v['seats'][seat]['instance']
        devices=cfg['hosts'][ident]['devices']
        need(kind=='ssh-ed25519' and v['seats'][seat]['volume']==devices['/dev/sdf'])
        seats[seat]=dict(instance=ident,node=nodes[seat],root_volume=devices['/dev/sda1'],
                         volume=devices['/dev/sdf'])
        keys[ident]=value
    need(set(seats)==set(SEATS) and set(keys)==set(cfg['hosts'])-{cfg['gateway']})
    keys[cfg['gateway']]=g.read_text().split()[2]
    common=dict(account=cfg['account'],operator=cfg['operator'],endpoint=cfg['endpoint'],
                identity=str(w/'operator'),aws='/usr/local/bin/aws')
    tr=dict(common,known_hosts=str(known),known_hosts_sha=keys_pin,seats=seats)
    gateway=dict(common,known_hosts=str(g),known_hosts_sha=host_pin,instance=cfg['gateway'])
    files={str(p.relative_to(guest)):p.read_bytes() for p in
           [guest/'payment_guest_bootstrap.py',*(guest/'sources').iterdir()] if p.is_file()}
    need(len(files)==34 and h(files['payment_guest_bootstrap.py'])==BOOT and
         h(files['sources/SHA256SUMS'])==SOURCE)
    for line in files['sources/SHA256SUMS'].decode().splitlines():
        tag,name=line.split()
        need(h(files['sources/'+name])==tag)
    derive((stage/'payment_boot_source_stage.py').read_bytes(),(stage/'payment_boot_delivery.py').read_bytes())
    need(h((stage/'pending_boot_installer.py').read_bytes())=='4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd')
    claims=base/'h45-controller-claims'
    need(not any(base.rglob('fresh-controller-admit-*.claim'))
         and not any(base.rglob('fresh-controller-resume-*.claim')))
    reserved=list(base.rglob('fresh-controller-sponsor-*.claim'))
    if resume is None:
        need(not reserved)
    else:
        need(len(reserved)==1 and reserved[0].parent==claims)
    claims.mkdir(mode=0o700,exist_ok=True)
    need(claims.resolve()==claims and not claims.stat().st_mode&0o077)
    paths=dict(source=str(source),inputs=str(w/'inputs'),archive_path=str(Path.home()/'b4-inactive-private-stage.zip'),
               index_path=str(next(base.rglob('seat-index.json'))),wal_path=str(guest/'sources/wal.py'),
               guest=str(guest),templates=str(stage),claims=str(claims))
    inputs,floor=original(paths,tr)
    if resume is not None:
        from fresh_h45_resume import from_record
        from_record(claims,inputs['funded'],resume)
    src={}
    for n in ['gateway.py','guided_render.py','entrance.mjs']+['fresh_h45_'+m+'.py' for m in
        [*MODULES,'gateway_install','measure','phase_read']]:
        p=next(Path(d)/n for d in sys.path if (Path(d)/n).is_file())
        src[n]=p.read_bytes()
    socket_edge(src['gateway.py'],inputs['funded']['grant_account'])
    source.mkdir(mode=0o700)
    for n,data in src.items():(source/n).write_bytes(data)
    with ZipFile(paths['archive_path']) as outer,ZipFile(io.BytesIO(outer.read('return-browser-inputs.zip'))) as z:
        unpack(z,OUTER,w/'inputs')
    data=dict(cfg=cfg,keys=keys,transport=tr,gateway=gateway,paths=paths,
        guest_pin=digest({k:h(v) for k,v in files.items()}),pins={k:h(v) for k,v in src.items()},
        access=(w/'entry.sha256').read_text(),room=secrets.token_hex(32))
    if resume is not None:data['resume']=resume
    need(len(data['access'])==64)
    print('OPERATOR RECORD',record(w/'operator.json',data)[1],flush=True)

def remote(w,data,session,mode):
    cfg=data['gateway']
    run,ip,stop=session['run'],session['ip'],session['stop']
    plan=dict(run=run,approved_from=session['start'],stop=dict(at=stop),gateway=dict(
        host=digest(dict(host=cfg['instance'])),fingerprint=h(base64.b64decode(data['keys'][cfg['instance']]))))
    code=Path(__file__).with_name('fresh_h45_certificate.py').read_bytes()
    need(h(code)==session['certificate_source'])
    cmd=shlex.join(['sudo','-n','--','/usr/bin/python3','-ISB','-c',code.decode(),mode,run,ip,str(stop)])
    argv=transport(cfg,plan,cmd,stop-int(time.time()))
    refresh(cfg,plan)
    if mode=='issue':
        raw=Path(session['archive']).read_bytes()
        need(h(raw)==ARCHIVE)
        p=subprocess.run(argv,input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=150)
        if p.returncode:
            print('CERT HOLD',p.returncode,[x for x in ('Permission denied','Host key verification failed',
                'Connection refused','timed out','AccessDenied','KeyError','FileNotFoundError',
                'TimeoutExpired','ValueError','rate limit','retry-after') if x.encode() in p.stderr+p.stdout])
        need(p.returncode==0 and p.stdout==b'certificate installed\n')
        print('CERTIFICATE INSTALLED')
        return
    need(mode=='probe')
    probe=next(Path(d)/'payment_h4_tls_probe.py' for d in sys.path if (Path(d)/'payment_h4_tls_probe.py').is_file())
    need(h(probe.read_bytes())==PROBE)
    token,ack=secrets.token_hex(32),secrets.token_hex(32)
    with subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
        p.stdin.write(encode(dict(token=token,ack=ack,source=probe.read_text()))+b'\n')
        p.stdin.flush()
        need(select.select([p.stdout],[],[],30)[0])
        observed=json.loads(p.stdout.readline(2048))
        need(observed['result']['qualified'] is True)
        challenge=h(token.encode())
        shared=dict(run=run,gateway=plan['gateway']['host'],challenge=challenge,guards=session['guards'])
        placement=dict(shared,schema='community-00001-gateway-mac-probe-placement/1',
            purpose='private-readiness-only',not_before=session['start'],stop=stop,egress=session['mac'])
        from payment_h4_gateway_readback import bind_gateway_observation
        loop=dict(schema='community-00001-gateway-probe-loopback/1',run=run,challenge=challenge,
                  ipv4=ip,observed_at=observed['observed_at'],result=observed['result'])
        def aws(*args):
            return json.loads(subprocess.check_output([cfg['aws'],'--region','us-east-2','--no-cli-pager',
                '--output','json',*args],timeout=10))
        c=data['cfg']
        rows=aws('ec2','describe-instances','--instance-ids',*sorted(c['hosts']))['Reservations']
        need(all(r['OwnerId']==cfg['account'] for r in rows))
        hosts={v['InstanceId']:v for r in rows for v in r['Instances']}
        need(set(hosts)==set(c['hosts']))
        gw=hosts.pop(cfg['instance'])
        need(gw['State']['Name']=='running' and gw['PublicIpAddress']==ip and
             all(x['State']['Name']=='stopped' for x in hosts.values()) and len(hosts)==4)
        rules=aws('ec2','describe-security-group-rules','--filters','Name=group-id,Values='+
            c['gateway_group']+','+c['endpoint_group'])['SecurityGroupRules']
        need(digest(sorted(rules,key=lambda r:r['SecurityGroupRuleId']))==session['rules'])
        ingress=[r for r in rules if r['GroupId']==c['gateway_group'] and not r['IsEgress']]
        need(all(r['IpProtocol']=='tcp' and r['FromPort']==r['ToPort'] in (22,443) for r in ingress))
        https,=[r for r in ingress if r['FromPort']==443]
        need(https['CidrIpv4']==session['mac']+'/32')
        actual=dict(ipv4=ip,observed_at=int(time.time()),state=gw['State']['Name'],
            rule=dict(source=https['CidrIpv4'],port=https['FromPort'],protocol=https['IpProtocol'],only_route=True),
            acme_removed=True,validator_count=len(hosts),validators_stopped=len(hosts))
        cloud=dict(shared,schema='community-00001-gateway-probe-provider-observation/1',**actual)
        pairs=[part for row in (placement,cloud,loop) for part in (encode(row),h(encode(row)))]
        answer=json.loads(bind_gateway_observation(*pairs,earliest=session['start'],now=int(time.time())))
        record(w/'observed.json',dict(placement=placement,readback=answer,cert=observed['cert']))
        file=w/('H45-'+run[:10]+'.json')
        print('MAC FILE',file.name,record(file,dict(placement=placement,readback=answer,
            challenge=token,acknowledgement=ack))[1],flush=True)
        need(select.select([sys.stdin],[],[],max(0,stop-time.time()-120))[0] and input().strip()=='CLOSE')
        p.stdin.write(b'close\n')
        p.stdin.flush()
        need(p.stdout.readline(40)==b'preview closed\n' and p.wait(timeout=10)==0)
        file.unlink()
        print('READINESS CLOSED')
