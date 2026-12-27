"""Attended H45 process launcher. No starts, rule changes or signer material.
The operator supplies separate pinned canonical files for each role. The outer
controller retains independent STOP until verified closeout, including on error.
"""
import os,sys,time,stat,subprocess
from pathlib import Path
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import parse,encode
from fresh_h45_cloud import digest
from fresh_h45_supervise_desk import run,review_child,desk_child


def checked(path,tag):
    path=Path(path)
    st=path.lstat()
    need(path.is_absolute() and path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode)
         and st.st_uid==os.geteuid() and st.st_nlink==1 and not st.st_mode&0o077
         and 0<st.st_size<=4<<20)
    raw=path.read_bytes()
    need(fingerprint(raw)==tag)
    return parse(raw)


def spawn(role,command,env,record,tag,fds):
    need(role in ('review','desk') and len(fds)==len(set(fds))==(3 if role=='review' else 4)
         and all(type(i) is int and i>2 for i in fds))
    need(set(env)=={'PATH','CRYPTOGENESIS_BUNDLED_LIBCRYPTO','CRYPTOGENESIS_LIBSODIUM'}
         and env['PATH']=='/usr/bin:/bin' and Path(command[0]).is_absolute())
    return subprocess.Popen([*command,role,str(record),tag,*map(str,fds)],
        env=env,pass_fds=fds,close_fds=True)


def start(aws,command,env,review,desk):
    a,b=(checked(*v) for v in (review,desk))
    need(a['role']=='review' and b['role']=='desk' and review[0]!=desk[0])
    for k in ('scope','backups','transport','client','server','template','deadline'):
        need(a[k]==b[k])
    scope=b['scope']
    need(a['pins']['scope']==digest(scope) and a['pins']['backups']==digest(b['backups'])
         and a['pins']['transport']==digest(b['transport'])
         and a['pins']['template']==digest(b['template'])
         and a['pins']['server']==b['server'] and a['pins']['client']==b['client']
         and b['template']['run']==scope['run'])
    def reviewer(*fds):return spawn('review',command,env,*review,fds)
    def controller(*fds):return spawn('desk',command,env,*desk,fds)
    run(aws,scope,a['pins']['scope'],b['backups'],a['pins']['backups'],
        b['deadline'],reviewer,controller,closeout=b['closeout'],closeout_pin=b['closeout_pin'])


def notice(raw,tag):
    need(fingerprint(raw)==tag and parse(raw)['stop']>time.time() and sys.stdout.isatty())
    print('Independent controller descriptor SHA256',tag,flush=True)
    print('Private controller descriptor JSON',raw.decode('ascii'),flush=True)


def child(role,path,tag,*descriptors):
    from cryptogenesis.crypto import OpenSSLCrypto
    from fresh_h45_original_inputs import load
    from fresh_h45_desk import prompt
    from fresh_h45_route import bind
    from fresh_h45_settlement_page import Page,assets
    from fresh_h45_https import socket_edge
    from fresh_h45_provider import GENESIS
    os.umask(0o077)
    cfg=checked(path,tag)
    need(role==cfg['role'] and role in ('review','desk'))
    fds=[int(i) for i in descriptors]
    for fd in fds:os.set_inheritable(fd,False)
    template=cfg['template']
    stop=template['stop']['at']
    need(template['approved_from']<=time.time()<stop)
    tr=cfg['transport']
    known=Path(tr['known_hosts']).read_bytes()
    need(fingerprint(known)==tr['known_hosts_sha'])
    backend=OpenSSLCrypto()
    devices={s:digest(dict(volume=v['volume'])) for s,v in tr['seats'].items()}
    kw,floor=load(Path(cfg['archive_path']),Path(cfg['index_path']).read_bytes(),
                  Path(cfg['wal_path']).read_bytes(),devices,backend)
    if 'checkpoint' in cfg:
        from fresh_h45_checkpoint import advance
        kw,floor=advance(kw,floor,cfg['checkpoint'])
    funded=kw['funded']
    recipe=dict(walletFloor=floor,readerPins=kw['archive']['prior']['readerPins'],
                genesisSha256=GENESIS,sponsorTTLBlocks=1,room=cfg['room'],recipient='alice')
    route=dict(cfg['route'],template=template,recipe=recipe,phone=None)
    for name in ('placement_raw','observer_raw','verdict_raw'):
        route['mac_proof'][name]=route['mac_proof'][name].encode('ascii')
    src=Path(cfg['source'])
    out=Path(cfg['output'])
    need(out.is_absolute() and out.resolve(strict=True)==out and not out.stat().st_mode&0o077)
    import tempfile
    browser=Path(tempfile.mkdtemp(prefix='h45-'+role+'-',dir='/tmp'))
    page=Page(src,Path(cfg['inputs']),browser,dict(recipe,origin=route['readback']['origin']),
              funded['grant_account'],stop)
    shared={k:cfg[k] for k in ('scope','transport','backups','client','server')}
    if role=='review':
        def owner_read(run,end):
            return prompt('Ubuntu prior authority',run,end,None),prompt('Ubuntu rebuilt decision',run,end,None)
        return review_child(*fds,stop=stop,backend=backend,owner_read=owner_read,
            initial=dict(funded=funded,route=route,manifest=page.raw,
                         assets=assets(page.output/'initial',page.raw),expected=kw['expected']),
            review_args=dict(shared,known=known,pins=cfg['pins']))
    plan=bind(funded=funded,manifest=page.raw,now=int(time.time()),**route)['plan']
    edge=socket_edge((src/'gateway.py').read_bytes(),funded['grant_account'])
    unit_args=dict(run=plan['run'],channel=plan['owner_channel'],private=cfg['private'],
        mac=cfg['scope']['addresses'][0],cellular=None,stop=stop,expires=stop-10,
        edge=edge,edge_sha=fingerprint(edge),client=cfg['client'],server=cfg['server'])
    folder=Path(cfg['templates'])
    templates={n:(folder/n).read_bytes() for n in
        ('payment_boot_source_stage.py','payment_boot_delivery.py','pending_boot_installer.py')}
    root=Path(cfg['guest'])
    guest={str(p.relative_to(root)):p.read_bytes() for p in
           [root/'payment_guest_bootstrap.py',*(root/'sources').iterdir()] if p.is_file()}
    need(len(guest)==34 and digest({k:fingerprint(v) for k,v in guest.items()})==cfg['guest_pin'])
    claims=Path(cfg['claims'])
    need(claims.resolve(strict=True)==claims and claims.is_dir()
         and not any(claims.glob('fresh-controller-admit-*.claim'))
         and not any(claims.glob('fresh-controller-resume-*.claim')))
    if 'resume' in cfg:
        from fresh_h45_resume import from_record
        kw['reservation']=from_record(claims,funded,cfg['resume'])
    else:
        need(not any(claims.glob('fresh-controller-sponsor-*.claim')))
    result=desk_child(*fds,**shared,**kw,plan=plan,route=route,known_hosts=known,source=src,
        scope_pin=digest(cfg['scope']),backup_pin=digest(cfg['backups']),notice=notice,
        unit_args=unit_args,templates=templates,guest=guest,ttl=1,claims=claims,page=page,
        output=out,**{k:cfg[k] for k in ('closeout','closeout_pin','deadline','gateway_cfg',
                                        'gateway_pin','access','pins')})
    with (out/'settlement.json').open('xb') as f:
        f.write(encode(result))
        f.flush()
        os.fsync(f.fileno())
    print('Native settlement',result['registration']['id'],result['payment']['id'],flush=True)


def native(stock,abi,paths,entry_pin):
    # Only previously authenticated roots. Never inherit the parent SDK environment.
    lib=stock/'candidate/lib'
    python=stock/'python'
    roots=[str(p) for p in paths]
    need(all(p.is_absolute() and p.is_dir() and p.resolve()==p for p in paths))
    code="""import hashlib,sys,pathlib
n=int(sys.argv[1])
roots=sys.argv[3:3+n]
p=pathlib.Path(roots[0])/'fresh_h45_launch.py'
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!=sys.argv[2]: raise SystemExit('entry mismatch')
sys.path[:0]=roots
ns={'__name__':'attended_launch','__file__':str(p)}
exec(compile(raw,str(p),'exec'),ns)
ns['child'](*sys.argv[3+n:])"""
    env=dict(PATH='/usr/bin:/bin',CRYPTOGENESIS_BUNDLED_LIBCRYPTO=str(lib/'libcrypto.so.3'),
             CRYPTOGENESIS_LIBSODIUM=str(lib/'libsodium.so.23'))
    return [str(abi/'ld-linux-x86-64.so.2'),'--library-path',
            ':'.join(map(str,[abi,lib,python/'lib'])),str(python/'bin/python3.12'),
            '-ISB','-c',code,str(len(roots)),entry_pin,*roots],env
