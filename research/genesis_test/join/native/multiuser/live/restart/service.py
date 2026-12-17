"""Single-host TEST process lifecycle. Local fixtures only. No public signer interface."""
import argparse
import asyncio
import fcntl
import hmac
import json
import os
from pathlib import Path
import secrets
import signal
import time
from urllib.parse import urlsplit

from drill import laboratory, drain, HERE
from intake import consume
from memory_watch import configured
from exchange import Exchange
from exercise import cid, raw, sha
from port import c, digest, history, replay
from pins import check as verify_sources


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def write(path, data):
    tmp=path.with_suffix('.new')
    with tmp.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(store, data):
    payload=raw(data)
    mac=hmac.digest((store/'local-key').read_bytes(),payload,'sha256').hex()
    write(store/'checkpoint',raw(dict(body=data,mac=mac)))


def authenticate(store):
    envelope=json.loads((store/'checkpoint').read_bytes())
    key=(store/'local-key').read_bytes()
    mac=hmac.digest(key,raw(envelope['body']),'sha256').hex()
    require(len(key)==32 and hmac.compare_digest(envelope['mac'],mac),'Checkpoint authentication failed')
    body=envelope['body']
    require(body['phase']=='clean','Unclean stop or already active')
    require(body['identity']==json.loads((store/'identity').read_bytes()),'Wrong TEST genesis or port')
    return body


def identical(a, b):
    """Compare decoded proof values without accepting Python bool/int equivalence."""
    if type(a) is not type(b):
        return False
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(identical(v,b[k]) for k,v in a.items())
    if isinstance(a,list):
        return len(a)==len(b) and all(identical(x,y) for x,y in zip(a,b,strict=True))
    if isinstance(a,float):
        return False
    return a==b


def extension(prior, doc, height, pins):
    # Only an in-process prefix already accepted by rebuild can be reused.
    # The full native replay below still authenticates every settlement.
    m=prior['manifest']
    parts=('seals','receipts','checkpoints')
    if (height<2 or cid(raw(m))!=prior['root'] or not identical(prior['pins'],pins)
            or any(not identical(prior['doc'][k],doc[k]) for k in ('chain','pin','policy','genesis'))):
        raise ValueError('Different projection base')
    for k in parts:
        if (len(m[k])!=height-1 or len(doc[k])!=height or
                not identical(prior['doc'][k],doc[k][:-1])):
            raise ValueError('Projection history changed')
    return dict(m,**{k:list(m[k]) for k in parts})


def rebuild(saved, *, prior=None):
    doc=saved['doc']
    pins=saved['pins']
    chain,_,rows=replay(doc,False,recover=True)
    require(chain.chain_id==pins['chain']==doc['chain'] and pins['height']==1 and
            doc['pin']==pins['pin'] and pins['tip']==rows[0]['receipt']['block_hash'] and
            pins['head']==digest(doc['checkpoints'][0]),'Anchor mismatch')
    require(chain.tip==saved['states'][-1]['tip'],'Wrong controller tip')
    blocks={}
    def put(value):
        buf=raw(value)
        key=cid(buf)
        blocks[key]=buf.decode()
        return key
    if prior is None:
        m=dict(schema='join-native-history-1',profile=put({k:doc[k] for k in ('chain','pin','policy','genesis')}),
               receipts=[],seals=[],checkpoints=[])
        start=0
    else:
        m=extension(prior,doc,chain.height,pins)
        start=chain.height-1
    for i in range(start,chain.height):
        for k in ('seals','checkpoints','receipts'):
            m[k].append(put(doc[k][i]))
        root=put(m)
        require(i or root==pins['cid'],'Wrong first root')
    require(root==saved['root'] and m==saved['manifest'],'Wrong manifest')
    require(all(r['certificate']==['seat-a','seat-b','seat-c'] for r in rows),'Wrong signing set')
    require(len(set(tx for r in rows for tx in r['ids']))==chain.height,'Duplicate or missing transaction')
    return saved,dict(cid=root,pins=pins,height=chain.height,tip=chain.tip),blocks


def validate_renewal(saved, bundle, previous, now):
    doc=saved['doc']
    original=doc['checkpoints'][-1]['statement']
    base=history.retained_anchor(original)
    history._check_previous(previous,base)
    anchor,_=history.authenticate(doc['policy'],saved['pins']['pin'],bundle,at_unix=now,
                                  minimum_height=len(doc['seals']),previous=previous,backend=c)
    require(anchor['height']==base['height'] and anchor['block_id']==base['block_id'] and
            anchor['state_root']==base['state_root'],'Renewal changed the certified tip')
    return anchor


async def maintain(page, saved, stop, folder, probe=False, feed=None, blocks=None, exchange=None, watch=None, incremental=False):
    previous=history.retained_anchor(saved['doc']['checkpoints'][-1]['statement'])
    tip=previous['block_id']
    initial=previous['height']
    issued=[]
    while not stop.is_set():
        if (folder/'STOP').exists():
            break
        # Never interrupt execute(), replay or journal writes. The next probe
        # runs only between intents, including just after a certified projection.
        if watch:
            try:
                high=watch.sample('ready',previous['height'])
            except ValueError:
                print('Signer memory counters lost, draining without restart',flush=True)
                return False
            if high:
                # An oversized baseline must stay paused instead of looping at boot.
                return previous['height'] > initial
        tips=await asyncio.wait_for(page.evaluate("call(active,'ping_seat')"),30)
        require(tips==[tip]*3,'Quorum unavailable or stale')
        if not issued or time.time()>=issued[-1]+(1 if probe else 1200):
            bundle=await asyncio.wait_for(page.evaluate("tip=>gov('renew_confirmed_tip',tip)",tip),60)
            previous=validate_renewal(saved,bundle,previous,int(time.time()))
            write(folder/"freshness",raw(bundle))
            issued[:]=[previous['issued_at']] if not probe else issued+[previous['issued_at']]
            print('Renewed',previous['height'],issued[-1],cid(raw(bundle)),flush=True)
            if probe and len(issued)==2:
                require(issued[0]<issued[1],'Renewal did not advance')
                try:
                    validate_renewal(saved,bundle,previous,bundle['statement']['valid_until'])
                except history.HistoryError:
                    print('Expired renewal refused',flush=True)
                    return
                raise ValueError('Accepted expired renewal')
        if exchange:
            exchange.ready(saved,bundle)
            if exchange.take():
                def publish_result(path,data):
                    write(path,data)
                    if path.name=='response':
                        exchange.respond(data)
                publication={'append':exchange.append} if incremental else {}
                changed=await consume(page,saved,folder,feed,blocks,rebuild,publish_result,**publication)
                exchange.inbox.unlink()
                if changed:
                    if not incremental:
                        exchange.certified(saved)
                    previous=history.retained_anchor(saved['doc']['checkpoints'][-1]['statement'])
                    tip=previous['block_id']
                    issued.clear()
                    continue
        elif not probe and (folder/'inbox').exists():
            if await consume(page,saved,folder,feed,blocks,rebuild,write):
                previous=history.retained_anchor(saved['doc']['checkpoints'][-1]['statement'])
                tip=previous['block_id']
                issued.clear()
                continue
        try:
            await asyncio.wait_for(stop.wait(),2)
        except TimeoutError:
            pass


def verify_controller(root):
    # Both scripts are loaded by path, outside the browser kit. Refuse
    # incomplete installations before consuming a clean signing handoff.
    for relative,expected in [('restart/client.js', '3483b3ebf2c89397fa8319c032c15f5988cd7eceac83a876be7ee74db8316b11'), ('sequence.js', 'a9381f5e31d22c0a262cae1ec07598cb1bee332ea4a12a866db3d39be97f05fb')]:
        f=root/relative
        require(f.is_file() and not f.is_symlink() and sha(f.read_bytes())==expected,
                'Missing or changed controller script '+relative)


def check_kit(kit):
    expected=json.loads((HERE/'evidence/r4/kit.json').read_bytes())
    actual={str(p.relative_to(kit)):sha(p.read_bytes()) for p in kit.rglob('*') if p.is_file()}
    service=json.loads((HERE/'evidence/r4/service-kit.json').read_bytes())
    idle=json.loads((HERE.parent/'continuous/evidence/idle.json').read_bytes())
    if actual==json.loads((HERE.parent/'continuous/evidence/bounded.json').read_bytes()):
        return 'bounded'
    if actual==idle:
        return 'idle'
    require(actual in (expected,service),'Unexpected TEST runtime')
    return 'service' if actual==service else 'recovery'


async def operate(args):
    os.umask(0o077)
    require(__debug__,'Assertions required')
    build=check_kit(args.kit)
    verify_sources(args.kit)
    if args.action!='verify':
        verify_controller(HERE.parent)
    incremental=getattr(args,'incremental_exchange',False)
    require(not incremental or (args.action=='resume' and args.exchange),
            'Incremental publication requires the established exchange')
    trial=args.action=='trial-commerce'
    if trial and not args.exchange:
        raise ValueError('Trial requires paused projection')
    if args.action in ('resume','probe','trial-commerce'):
        require(build in ('idle','service','bounded'),'Freshness capability unavailable on this build')
    watch=configured() if args.action=='resume' and args.exchange else None
    rotate=False
    folder=args.state.resolve()
    require(not folder.is_relative_to(args.kit.resolve()),'State must be outside the kit')
    exchange=None
    if args.action=='resume' or trial:
        require(not (folder/'STOP').exists(),'Service paused')
    if args.exchange:
        require((args.action=='resume' or trial) and not (folder/'inbox').exists(),'Unresolved mailbox')
        exchange=Exchange(args.exchange,folder,write)
    new=args.action in ('commission','commission-room')
    if new:
        folder.mkdir(mode=0o700)
    require(folder.stat().st_mode&0o077==0 and folder.stat().st_uid==os.getuid(),'Private state required')
    with (folder/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if new:
            write(folder/'local-key',secrets.token_bytes(32))
            port,handoff=0,None
        else:
            body=authenticate(folder)
            identity=body['identity']
            require(identity['build']==build,'Runtime changed')
            port=identity['port']
            require(type(port) is int and 1024<=port<=65535,'Wrong port')
            require(identity['pins']==body['saved']['pins'],'Session mismatch')
            handoff=rebuild(body['saved'])
            if watch and watch.sample('preflight',handoff[1]['height']):
                raise ValueError('Insufficient memory headroom before starting signers')
            if args.action=='finish-fixture':
                require(handoff[1]['height']==2,'Fixture sequence already advanced')
            if trial:
                from room_trial import gap,validate_parent
                original=replay(handoff[0]['doc'],False,recover=True)[0]
                locked=validate_parent(handoff[0],args.parent,original)
                require(not exchange.inbox.exists(),'Unresolved TEST intent')
            if args.action=='verify':
                print('Verified',handoff[1]['height'],handoff[1]['cid'])
                return
            write(folder/'reader.json',raw(dict(pins=identity['pins'],root=handoff[1]['cid'],blocks=handoff[2])))
            # Consume permission before touching any browser profile. No fallback to setup.
            publish(folder,dict(phase='active',identity=identity))
        stop=asyncio.Event()
        loop=asyncio.get_running_loop()
        for sig in (signal.SIGTERM,signal.SIGINT):
            loop.add_signal_handler(sig,stop.set)
        async with laboratory(args.kit.resolve(),args.chromium,folder/'seats',
                              port=port,handoff=handoff,compact=build in ('idle','bounded'),bounded=build=='bounded') as lab:
            page,panels,_,url,feed,blocks,*_=lab
            if new:
                steps=['compute'] if args.action=='commission-room' else ['compute','job_commission']
            elif trial:
                await gap(page,panels,handoff[0],exchange)
                steps=['commerce']
            elif args.action=='finish-fixture':
                require(handoff[1]['height']==2,'Fixture sequence already advanced')
                # Recompute the assignment from the certified pre-funding prefix.
                await page.evaluate("""async()=>{
                  const history={...doc}
                  for(const k of ['seals','receipts','checkpoints'])history[k]=doc[k].slice(0,1)
                  const a={history,anchor:pins,tip:pins.tip,root:pins.cid}
                  const reports=await call(wallets.slice(0,3),'assess',a)
                  need(reports.every(x=>canon(x)===canon(work)))
                }""")
                steps=['job_submit','job_review','job_accept','job_settle']
            else:
                steps=[]
                print('Ready on original TEST tip',handoff[1]['height'],flush=True)
                try:
                    rotate=await maintain(page,handoff[0],stop,folder,probe=args.action=='probe',
                                          feed=feed,blocks=blocks,exchange=exchange,watch=watch,
                                          incremental=incremental)
                finally:
                    if exchange:
                        exchange.close()
            for step in steps:
                tx=await page.evaluate('prepare',step)
                result=await page.evaluate('execute',tx)
                require(result['ids']==[sha(raw(tx))],'Transaction mismatch')
                feed.update(root=result['cid'],pending=None)
                blocks.update(result['blocks'])
                print(step,result['height'],result['cid'],flush=True)
            seats={}
            for i,name in enumerate(('seat-a','seat-b','seat-c')):
                seats[name]=await drain(panels[i])
            saved=json.loads(await page.evaluate('JSON.stringify({doc,pins,root,manifest,work,states,checks})'))
            saved['authority']=dict(seats=seats,fixture=lab[-1],roster=await page.evaluate('seats'))
            _,check,objects=rebuild(saved)
            write(folder/'reader.json',raw(dict(pins=saved['pins'],root=check['cid'],blocks=objects)))
            if new:
                identity=dict(port=urlsplit(url).port,pins=saved['pins'],build=build)
                write(folder/'identity',raw(identity))
            require(identity['pins']==saved['pins'],'Changed chain')
            require(all(x['boundary']['tip']==check['tip'] for x in seats.values()),'Stale signer')
            if trial:
                changed=replay(saved['doc'],False,recover=True)[0]
                require(changed.height==7 and changed.state['compute']['jobs']['fee-audit']==locked
                        and saved['states'][-1]['stages']==['compute','commerce'],'Escrow changed')
            if args.action=='finish-fixture':
                require(saved['states'][-1]['job']['status']=='settled','Settlement failed')
        # Every browser and the local proof server have closed before the clean marker.
        publish(folder,dict(phase='clean',identity=identity,saved=saved))
        print('Clean',check['height'],check['cid'],flush=True)
        if rotate:
            return planned_restart(folder,identity,check,stop)


def planned_restart(folder,identity,check,stop):
    # Exit 75 is reserved for the service manager's clean turnover path.
    if stop.is_set() or (folder/'STOP').exists():
        return 0
    body=authenticate(folder)
    require(body['identity']==identity and body['saved']['root']==check['cid']
            and body['saved']['pins']==check['pins'],'Unexpected clean handoff')
    require(not (folder/'inbox').exists(),'Unresolved controller request')
    return 75


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['commission','commission-room','trial-commerce','resume','probe','finish-fixture','verify'])
    parser.add_argument('kit',type=Path)
    parser.add_argument('state',type=Path)
    parser.add_argument('chromium')
    parser.add_argument('--parent')
    parser.add_argument('--exchange',type=Path)
    parser.add_argument('--incremental-exchange',action='store_true')
    raise SystemExit(asyncio.run(operate(parser.parse_args())))
