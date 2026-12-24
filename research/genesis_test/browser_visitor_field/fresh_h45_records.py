"""Build two separate private records from the protected operator's observations.
No timers or authority are synthesized. The submitted evidence must be
independently pinned by the operator before either protected process starts.
"""
from pathlib import Path
import os,time
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import encode
from fresh_h45_provider import digest,GENESIS,pin
from fresh_h45_live_plan import compose
from fresh_h45_route import bind
from fresh_h45_settlement_page import Page


def record(path,data):
    need(path.resolve()==path and not path.parent.stat().st_mode&0o077)
    raw=encode(data)
    with path.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return str(path),fingerprint(raw)


def prepare(*,folder,inputs,floor,live,mac_proof,readback,challenge,earliest,
            room,paths,gateway_cfg,gateway_pin,access,source_pins,guest_pin,
            independent_build,independent_recipe,independent_mac,resume=None,checkpoint=None):
    need(all(pin(i) for i in (access,room,guest_pin,independent_build,
         independent_recipe,independent_mac)) and digest(gateway_cfg)==gateway_pin)
    need(set(paths)==set('source inputs index_path wal_path archive_path guest templates claims'.split()))
    need(all(Path(v).is_absolute() and str(Path(v).resolve(strict=True))==v for v in paths.values()))
    need(live['ttl']==1 and live['expected_pin']==inputs['expected_pin'])
    funded=inputs['funded']
    template,scope,close=compose(**live,expected=inputs['expected'],funded=funded)
    run=template['run']
    stop=template['stop']['at']
    deadline=template['cleanup']['at']+120
    cloud=scope['cloud']
    need(folder.resolve(strict=True)==folder and not folder.stat().st_mode&0o077
         and gateway_cfg['instance']==cloud['gateway'] and independent_mac==mac_proof['verdict_pin']
         and readback['public_ipv4']==scope['gateway_ip'] and stop<deadline<cloud['expires'])
    recipe=dict(walletFloor=floor,readerPins=inputs['archive']['prior']['readerPins'],
                genesisSha256=GENESIS,sponsorTTLBlocks=1,room=room,recipient='alice')
    need(digest(recipe)==independent_recipe)
    route=dict(recipe_pin=independent_recipe,reproduced_pin=independent_build,
        readback=readback,instance=cloud['gateway'],certificate=live['server'],
        challenge=challenge,mac_proof=mac_proof,earliest=earliest)
    import tempfile
    preview=Path(tempfile.mkdtemp(prefix='h45-preview-',dir='/tmp'))
    page=Page(Path(paths['source']),Path(paths['inputs']),preview,
              dict(recipe,origin=readback['origin']),funded['grant_account'],stop)
    plan=bind(funded=funded,manifest=page.raw,now=int(time.time()),template=template,
              template_pin=digest(template),recipe=recipe,phone=None,**route)['plan']
    need(fingerprint(page.raw)==independent_build and readback['build']==independent_build)
    route['template_pin']=digest(template)
    route['mac_proof']={k:(v.decode('ascii') if k.endswith('_raw') else v) for k,v in mac_proof.items()}
    tr=live['transport']
    pins=dict(scope=digest(scope),transport=live['transport_pin'],backups=live['backup_pin'],
        client=live['client'],server=live['server'],known=tr['known_hosts_sha'],
        template=digest(template),recipe=independent_recipe,mac=independent_mac,
        build=independent_build,expected=live['expected_pin'],owner=live['owner_source'])
    common=dict(scope=scope,backups=live['backups'],transport=tr,client=live['client'],
        server=live['server'],template=template,deadline=deadline,room=room,route=route)
    if checkpoint is not None:common['checkpoint']=checkpoint
    review={k:paths[k] for k in ('source','inputs','archive_path','wal_path','index_path')}
    desk=dict(**paths,closeout=close,closeout_pin=digest(close),gateway_cfg=gateway_cfg,
        gateway_pin=gateway_pin,private=live['snapshot']['hosts'][cloud['gateway']]['private'],
        access=access,pins=source_pins,guest_pin=guest_pin)
    if resume is not None:desk['resume']=resume
    result=[]
    for role,details in [('review',dict(review,pins=pins)),('desk',desk)]:
        out=folder/role
        out.mkdir(mode=0o700)
        result.append(record(folder/(role+'.json'),dict(common,**details,role=role,output=str(out))))
    return result,plan,page
