"""Private bounded operator process. Transports public evidence and signed requests only."""
from exercise import *
import argparse,time,aiohttp,ssl
def append_history(history, entries, record, blocks):
    """Accumulate only the certified delta sent by the browser this round."""
    def take(key):
        value = blocks[key].encode()
        if cid(value) != key:
            raise ValueError('proof object differs')
        return json.loads(value)

    manifest = take(record['cid'])
    keys = ('seals', 'receipts', 'checkpoints')
    if not entries:
        history.update(take(manifest['profile']))
        history.update({k: [] for k in keys})
    else:
        prior = {**manifest, **{k: manifest[k][:-1] for k in keys}}
        if cid(raw(prior)) != entries[-1]['cid']:
            raise ValueError('published prefix changed')
    if history['chain'] != record['chain'] or any(len(manifest[k]) != len(entries)+1 for k in keys):
        raise ValueError('wrong history')
    delta = {k: take(manifest[k][-1]) for k in keys}
    for k in keys:
        history[k].append(delta[k])


class Link:
    def __init__(self,client,url,key):
        self.client,self.url,self.secret=client,url,key
    async def post(self,route,value):
        for i in range(4):
            try:
                async with self.client.post(self.url+'/'+route+'/'+self.room,data=raw(value),
                          headers={'X-Room-Owner':self.secret,'Content-Type':'application/json'},allow_redirects=False) as response:
                    if response.status==200:return await response.json(content_type=None)
                    raise RuntimeError(('upstream',response.status,route))
            except (aiohttp.ClientError,TimeoutError,RuntimeError):
                if i==3:raise
                await asyncio.sleep(1)
    async def start(self,pins,minutes):
        self.until=int((time.time()+60*minutes)*1000)
        data=dict(pins=pins,expiry=self.until,source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                  launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',
                  providers=[self.url],relays=[self.url],direct=False,ice=[])
        self.room=sha(raw(data))
        self.entries=[]
        self.history={}
        await self.post('session',data)
        return self.url+'/#room/'+self.room
    async def tick(self,n=4,pending=None,closed=False):
        await self.post('tick',dict(until=min(self.until,self.checkpoint_expiry,int(time.time()*1000)+1800000),entries=self.entries,pending=pending,online=n,closed=closed))
    async def publish(self,record,label,out):
        blocks=record.pop('blocks')
        assert all(cid(value.encode())==k for k,value in blocks.items())
        assert record['height']==len(self.entries)+1
        assert all(x['ids'][0]!=record['ids'][0] for x in self.entries)
        for k,v in blocks.items():(out/'blocks'/k).write_text(v)
        append_history(self.history, self.entries, record, blocks)
        record['track']=label
        await self.post('publish',blocks)
        manifest=json.loads(blocks[record['cid']])
        self.checkpoint_expiry=json.loads(blocks[manifest['checkpoints'][-1]])['statement']['valid_until']*1000
        self.entries.append(record)
        (out/'entries.json').write_bytes(raw(self.entries))
        await self.tick()
        print('certified',record['height'],label,record['ids'][0],flush=True)
def connection():
    return aiohttp.ClientSession(trust_env=True,timeout=aiohttp.ClientTimeout(total=22),
        connector=aiohttp.TCPConnector(ssl=ssl.create_default_context()))

def start_hold(link, now, minutes, remaining, online):
    """The standing URL can outlive both the session and the last checkpoint."""
    if online != 4:
        return 'controller seats unavailable'
    if minutes <= 0 or (now + minutes * 60) * 1000 >= min(link.until, link.checkpoint_expiry):
        return 'insufficient certified time for a full window'
    if len(link.entries) + remaining > 40:
        return 'insufficient room capacity'
    return None


async def run(args):
    out=args.out
    out.mkdir(mode=0o700)
    (out/'blocks').mkdir()
    async with browser(args.kit) as page,connection() as client:
        link=Link(client,args.url,args.key.read_text().strip())
        ev=page.evaluate
        first=await ev("async()=>execute(await prepare('compute'))")
        url=await link.start(await ev('pins'),args.minutes)
        await link.publish(first,'bootstrap',out)
        if args.standby:
            assert await ev('ping()')==4
            await link.post('standby',{})
            link.until=2**52
        (out/'link').write_text(url)
        print('room ready',flush=True)
        start=None
        steps=PILOT.copy() if args.preflight else SHOW.copy()
        last_tick=time.time()
        ack=None
        retry=False
        try:
            while time.time()*1000<link.until and not (out/'STOP').exists():
                if time.time()-last_tick>9:
                    last_tick=time.time()
                    await link.tick(await ev('ping()'))
                if start is None and (args.preflight or (out/'WATCHING').is_file()):
                    online = await ev('ping()')
                    await link.tick(online)
                    now = time.time()
                    reason = start_hold(link, now, args.window, len(steps), online)
                    if reason:
                        if args.preflight:
                            raise RuntimeError(reason)
                        # Do not bank a viewer signal across an expired window.
                        (out/'WATCHING').replace(out/'WATCHING-held')
                        print('viewing held:', reason, flush=True)
                        continue
                    start = now
                    print('preflight' if args.preflight else 'watching',flush=True)
                if start and not args.standby and time.time()>start+args.window*60:break
                req=await link.post('pull',dict(ack=ack))
                ack=None
                item=None
                if req and len(link.entries)<(40-len(steps)) and time.time()*1000<link.checkpoint_expiry:
                    ack=req['id']
                    candidate=req['item']
                    if not isinstance(candidate,dict) or not isinstance(candidate.get('body'),dict):continue
                    try:digest=sha(raw(candidate['body'] if req['key']=='request' else candidate))
                    except (ValueError,TypeError,RecursionError):continue
                    if digest==ack and not any(ack in e['requests']+e['ids'] for e in link.entries):
                        item=await ev("x=>wallets[0]('admission',x.key,x.item)",req)
                label='visitor'
                if not item and start and steps and time.time() < start + args.window*60:
                    label='pilot' if args.preflight else 'show'
                    step=steps.pop(0)
                    item=await ev("prepare",step)
                if not item:
                    await asyncio.sleep(4 if args.standby else 2)
                    continue
                txid=sha(raw(item))
                await link.tick(await ev('ping()'),txid)
                now = time.time()
                if now*1000 >= min(link.until, link.checkpoint_expiry) or (out/'STOP').exists():
                    break
                if label != 'visitor' and now >= start + args.window * 60:
                    break
                record=await asyncio.wait_for(ev('execute',item),90)
                assert record['ids']==[txid]
                await link.publish(record,label,out)
                last_tick=time.time()
                summary = await ev('({checks,states,work:work??null})')
                trial = out/'trial.tmp'
                trial.write_bytes(raw(dict(history=link.history, **summary)))
                trial.replace(out/'trial.json')
                if label != 'visitor' and item['body']['kind']=='transfer' and not retry:
                    before=await ev("gov('status')")
                    error=await ev("x=>gov('reject',x)",item)
                    matches=[entry for entry in link.entries if txid in entry['ids']]
                    assert len(matches)==1 and (await ev("gov('status')"))==before
                    (out/'retry.json').write_bytes(raw(dict(id=txid,found=matches[0],queueDuplicates=await ev('retryVotes'),refused=error,sameTip=before['tip'])))
                    retry=True
                if not steps and not (out/'DONE').exists():
                    (out/'DONE').touch()
                    print('sequence complete',flush=True)
                if len(link.entries)>=40:break
        finally:
            await link.tick(0,closed=True)
            print('session closed',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['kit','out','key']:p.add_argument(k,type=Path)
    p.add_argument('url')
    p.add_argument('--minutes',type=int,default=50,choices=range(25,56))
    p.add_argument('--window',type=int,default=20)
    p.add_argument('--preflight',action='store_true')
    p.add_argument('--standby',action='store_true')
    args=p.parse_args()
    if args.standby and args.preflight:p.error('Keep preflight separate')
    if not args.url.startswith('https://'):p.error('HTTPS required')
    asyncio.run(run(args))
