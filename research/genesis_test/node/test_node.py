"""Signer-free local regression checks, with explicit archive time only."""
from contextlib import closing
from pathlib import Path
import os
import shutil
import tempfile
from unittest.mock import patch
import sources
from engine import (Node, Stale, codec, connect, data, digest, keyless, read, require,
                    validate_archive, wallet)


def fail(name,fn,types=(ValueError,FileNotFoundError)):
    try:
        fn()
    except types:
        print('REFUSED',name)
        return
    raise RuntimeError('unexpected acceptance '+name)


def test(sample):
    keyless()
    pins=read(sample/'pins.json')
    report,balances=validate_archive(sample)
    require(report['height']==6 and balances['alice']==87 and balances['bob']==95 and balances['fees']==45,'result')
    with tempfile.TemporaryDirectory() as work:
        d=Path(work)
        feed=d/'feed'
        shutil.copytree(sample,feed)
        dbpath=d/'test.sqlite'
        identity=dict(profile=read(feed/'profile.json'),pin=pins['profile'],first=pins['first'],
                      archive=False,origin=pins['head'])
        t=read(feed/'head.json')['statement']['issued_at']+1
        with closing(connect(dbpath,True)) as db,patch('time.time',return_value=t):
            def select(h):
                shutil.copyfile(feed/f'{h}.json',feed/'head.json')
            select(2)
            fail('wrong initial pin',lambda: Node(db,dict(identity,first='0'*64)).sync(feed))
            fail('wrong profile',lambda: Node(db,dict(identity,pin='bad')))
            fail('head mismatch',lambda: Node(db,identity).sync(feed,expected=pins['head']))
            node=Node(db,identity,pins['before'])
            node.sync(feed)
            floor=node.floor()
            require(node.report()['included'] is None,'settled before inclusion')
            select(6)
            missing=feed/'seal-4.json'
            original=data(missing)
            missing.unlink()
            fail('missing transition',lambda: node.sync(feed))
            require(Node.load(db).floor()==floor,'partial update')
            missing.write_bytes(original)
            bad=read(missing)
            bad['native_block']['certificate'].popitem()
            wallet.write_json(missing,bad,replace=True)
            fail('missing vote',lambda: Node.load(db).sync(feed))
            missing.write_bytes(original)
            n=Node.load(db)
            n.sync(feed)
            require(n.report()['included']==3 and n.chain.state_commitment()==report['root'],'tip')
            for name in ('before','change','after'):
                require(n.receipt(pins[name])==data(sample/(name+'.json')),'receipt bytes')
            select(2)
            fail('rollback',lambda: n.sync(feed))
            select(6)
            with patch('time.time',return_value=n.report()['expires']):
                fail('expiry',lambda: n.sync(feed),(Stale,))
            require(n.report()['retired']==['seat-d'],'retired seat')
            alt=d/'second'
            shutil.copytree(feed,alt)
            with closing(connect(d/'multi.sqlite',True)) as multi:
                fresh=Node(multi,identity,pins['before'])
                paths=sources.sources(feed,[alt])
                select(2)
                shutil.copyfile(alt/'2.json',alt/'head.json')
                health={}
                sources.sync(fresh,paths,expected=digest(read(feed/'head.json')),health=health)
                require(fresh.chain.height==2 and health['1']=='selected','bootstrap')
                shutil.copyfile(alt/'6.json',alt/'head.json')
                (feed/'head.json').unlink()
                fresh=Node.load(multi)
                sources.sync(fresh,paths,health=health)
                require(health=={'1':'unavailable','2':'selected'} and fresh.floor()==n.floor(),'second feed')
                require(fresh.receipt(pins['before'])==data(sample/'before.json'),'payment carried forward')
                select(2)
                sources.sync(fresh,paths,health=health)
                require(health=={'1':'behind','2':'selected'},'lagging feed')
                select(6)
                (feed/'head.json').write_bytes(b'{}')
                fail('malformed source alongside healthy feed',lambda:sources.sync(fresh,paths),(KeyError,ValueError))
                require(Node.load(multi).floor()==n.floor(),'failed read altered floor')
                select(6)
            print('PASS cold failover h2 to h6 across handover, offline and lagging sources, identical receipt')
            db.execute('PRAGMA user_version=99')
        fail('unsupported database',lambda: connect(dbpath))
        print('PASS signer-free catch-up, rollback refusal, historical receipt bytes and retired roster')


if __name__=='__main__':
    os.umask(0o077)
    import sys
    test(Path(sys.argv[1] if len(sys.argv)>1 else 'sample'))
