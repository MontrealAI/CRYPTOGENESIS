"""Signer-free loopback transport of the archived commissioning payments."""
import asyncio
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path[:0]=[str(BASE/'quorum/challenge'),str(BASE/'node_access')]
from propagate import bind, check, QUOTA, receive
from helia_receipt import replay
from mirror import Mirror


def produce(reader, source, height, previous, profile, refs):
    """Submit one sealed row. The authenticated observer publishes only after replay.

    No v1 head manifest or feed required after the initial anchor. The caller
    supplies three public references, one profile and the checkpoint objects.
    A failed call requires recovery of a new reader from the durable floor.
    """
    from follow import cid, raw, local, native, PARTS
    check(height==reader.height+1 and previous==reader.target,'Stale production cursor')
    check(set(refs)==set(PARTS) and all(native.ref(x) for x in refs.values()),'References')
    header=raw(dict(schema='node-native-chunk-1',profile=profile,height=height,
                    previous=previous['root'] if previous else None,**refs))
    check(len(header)<=4096,'Header')
    key=cid(header)
    cp=json.loads(local(source,refs['checkpoints']))['statement']
    pins=reader.pins
    hint=dict(schema='node-native-target-1',first=pins['cid'],chain=pins['chain'],
              height=height,root=key,tip=cp['block_id'])
    class Row:
        def fetch(self, requested):
            return header if requested==key else local(source,requested)
    event=reader.accept(Row(),hint)
    check(event['executed']==1 and not event['writes'] and event['current_balance'] is None,'Replay')
    return event['target']


async def exercise(app, source, work):
    bind(app)
    from follow import Follower, Peer, raw, local, PARTS
    report=json.loads((HERE/'evidence/height13.json').read_bytes())
    blocks=report['blocks']
    def load(key):
        return json.loads(local(source,key))
    first=blocks[0]['root']
    initial=load(first)
    profile=load(initial['profile'])
    cp=load(initial['checkpoints'][0])
    pins=dict(height=1,chain=report['chain'],cid=first,pin=profile['pin'],
              head=sha256(raw(cp)).hexdigest(),tip=cp['statement']['block_id'])
    # Fixture extraction alone uses the final v1 index. The producer below
    # receives no cumulative history and writes a single linked header per block.
    manifest=load(blocks[-1]['root'])
    payment=manifest['receipts'][3]
    for name in ('publisher','helia','verified'):
        (work/name).mkdir(mode=0o700)
    publisher,store=work/'publisher',work/'verified'
    mirror=await Mirror.open(work,app,first)
    prior=None
    notices=[]
    try:
        with closing(Peer('loop.mjs',str(publisher),first,pins['chain'],'direct')) as peer:
            for start,end in ((1,4),(5,12),(13,13)):
                with closing(Follower(publisher,pins,QUOTA,payment,floor=prior)) as producer:
                    if prior:
                        check(producer.recover()['target']==prior,'Publisher recovery')
                    target=prior
                    for h in range(start,end+1):
                        refs={name:manifest[name][h-1] for name in PARTS}
                        target=produce(producer,source,h,target,manifest['profile'],refs)
                    check(producer.match['height']==4,'Missing early payment')
                if start==5:
                    peer.ask('replace',mode='relay')
                with closing(Follower(store,pins,QUOTA,payment,floor=prior)) as reader:
                    if prior:
                        check(reader.recover()['target']==prior,'Subscriber recovery')
                    paths=peer.paths.copy()
                    event=receive(peer,target,reader)
                    fetched=dict(peer.paths-paths)
                    delta=end-start+1
                    check(fetched=={'direct' if start==1 else 'relay':4*delta+(2 if start==1 else 0)},
                          'Wrong retrieval path')
                    check(event['target']==target and event['executed']==delta and
                          event['proof']['ids']==[blocks[3]['txid']] and not event['writes']
                          and event['current_balance'] is None,'Subscriber proof')
                    check(await mirror.read('audit')==target,'Mirror mismatch')
                    if prior:
                        try:
                            reader.accept(None,prior)
                        except ValueError as exc:
                            check(str(exc)=='Stale head','Unexpected rejection')
                        else:
                            raise ValueError('Stale head accepted')
                    notices.append(dict(height=end,executed=delta,fetched=fetched))
                    prior=target
            stats=peer.ask('stop')['stats']
            check(stats['announcements']>=3 and stats['bootstrapUnavailable'] and
                  stats['direct']==18 and stats['relay']==36,'Transport totals')
    finally:
        await mirror.close()
    # No reachable publisher, observer, transport or active Helia reader.
    cold=replay(app,work/'helia',QUOTA,pins,target,payment,blocks[3]['txid'])
    check(cold['proof']['height']==4 and cold['height']==13,'Cold lookup')
    return dict(first=first,notices=notices,transport=stats,stale_rejections=2,
                cold=cold,field_verified=False,network='private loopback',history='closed TEST')


if __name__=='__main__':
    os.umask(0o077)
    check(os.geteuid()!=0 and len(sys.argv)==3,'Use python -I -B mesh.py APP REPLAY/height13')
    with tempfile.TemporaryDirectory() as temp:
        result=asyncio.run(exercise(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(temp)))
        print(json.dumps(result,indent=2))
