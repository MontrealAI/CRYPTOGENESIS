"""Historical TEST clock, simulated paths. Never contact a network or start a service."""
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tempfile
import os
import time

import control
import discovery
from engine import Node, connect, digest, keyless, read, require, sha
from test_node import fail


def budget():
    # Simulated reads only. The normal exercise below verifies real signatures.
    now=[1000]
    reads=[]
    def wait(seconds):
        now[0]+=seconds
    def answer(origin,path):
        if len(reads)>=160 and now[0]-reads[-160][0]<60:
            raise discovery.RateLimited()
        reads.append((now[0],path))
        return dict(checkpoint=path,seal=path)
    def feed(expires=2000):
        return discovery.Feed([('2','https://relay.invalid')],None,
            {'statement':{'valid_until':expires}},{'expires':2000},{})
    with patch('time.time',side_effect=lambda:now[0]),patch('time.sleep',wait),patch.object(discovery,'get',answer):
        source=feed()
        for h in range(1,653):
            require(source.fetch(Path(f'{h}.json'))==source.fetch(Path(f'seal-{h}.json'))==f'/round/{h}','gap')
        require(len(reads)==652 and now[0]==1244,'rate windows')
        with patch.object(discovery,'get',side_effect=discovery.RateLimited) as get:
            try:
                feed(1300).fetch(Path('1.json'))
            except discovery.Stale:
                pass
            else:
                raise AssertionError('expired read')
            require(get.call_count==1 and now[0]==1244,'waited beyond validity')
            try:
                feed().fetch(Path('1.json'))
            except OSError:
                pass
            else:
                raise AssertionError('accepted missing round')
            require(get.call_count==3 and now[0]==1305,'unbounded retry')
    print('PASS simulated 652-height relay budget, expiry and retry ceiling')


def exercise(sample):
    keyless()
    pins=read(sample/'pins.json')
    now=read(sample/'head.json')['statement']['issued_at']
    paths=[dict(origin=f'https://{role}.invalid',operator=sha(role.encode()),kind=role)
           for role in ('peer','relay')]
    p=dict(schema='omega-observer-test-v1',paths=paths,expires=now+4000,
           first=pins['first'],chain=pins['chain'],profile=pins['profile'],
           floor_height=2,floor_sha256=digest(read(sample/'2.json')),decision=sha(b'fixture'))
    def answer(origin,path):
        if origin==paths[0]['origin']:
            if offline:
                raise OSError('offline')
            if path.startswith('/round/'):
                raise discovery.RateLimited()
        if path=='/head':
            return read(sample/f'{tip}.json')
        if path=='/profile':
            return read(sample/'profile.json')
        h=int(path.removeprefix('/round/'))
        calls.append(h)
        seal=read(sample/f'seal-{h}.json')
        if h==damage:
            seal['native_block']['certificate'].popitem()
        return dict(seal=seal,checkpoint=read(sample/f'{h}.json'))

    tip,offline,damage,calls=3,True,None,[]
    with tempfile.TemporaryDirectory() as tmp,patch('time.time',return_value=now),patch.object(discovery,'get',answer):
        file=Path(tmp)/'observer.sqlite'
        with closing(connect(file,True)) as db:
            for changes in (dict(first=sha(b'wrong')),dict(chain=pins['profile']),
                            dict(floor_sha256=sha(b'wrong')),dict(expires=now),
                            dict(paths=[paths[0],dict(paths[1],operator=paths[0]['operator'])])):
                fail('different pins or administration',lambda:discovery.sync(db,None,dict(p,**changes),{}))
                require(db.execute('SELECT count(*) FROM blocks').fetchone()==(0,),'partial sync')
            calls.clear()
            health={}
            node=discovery.sync(db,None,p,health)
            require(calls==[1,2,3] and health=={'1':'unavailable','2':'selected'},'fallback')
            old=node.floor()
        with closing(connect(file)) as db:
            tip=2
            fail('retained height',lambda:discovery.sync(db,Node.load(db),p,{}))
            tip,offline,damage=6,False,5
            fail('changed round',lambda:discovery.sync(db,Node.load(db),p,{}))
            require(Node.load(db).floor()==old,'partial advance')
            damage=None
            # Run the real writer against a signed feed. Stop during a 429
            # after round four has been inserted into the private transaction.
            marker=Path(tmp)/'STOP'
            (Path(tmp)/'network').write_text(digest(p))
            # The parent drops the writer lock before its detached child starts.
            # Reproduce a STOP acknowledged inside that gap, then run the actual
            # child command. A second unlink would discard the acknowledged STOP.
            def launch(argv,**kwargs):
                require(not control.running(),'parent retained the writer')
                control.write(marker,b'')
                with patch.object(control.sys,'argv',argv[2:]):
                    control.cli()
                return SimpleNamespace(poll=lambda:0)
            with patch.object(control,'HOME',Path(tmp)),patch.object(control,'BASE',file), \
                    patch.object(control,'subprocess',SimpleNamespace(Popen=launch,DEVNULL=control.subprocess.DEVNULL)), \
                    patch.object(discovery,'configured',side_effect=AssertionError('lost STOP during startup')):
                try:
                    control.startup(SimpleNamespace(peer=None))
                except ValueError as exc:
                    require(str(exc).startswith('start failed'),'unexpected startup error')
                else:
                    raise AssertionError('reported running after STOP')
                state=read(Path(tmp)/'status.json')
                require(marker.exists() and state['stage']=='stopped' and state['floor']==old,'startup STOP lost')
                require(not control.running(),'startup retained writer lock')
            marker.unlink()
            print('PASS STOP acknowledged between parent and child survives detached startup')
            waits=[]
            requests=[]
            def interrupt(seconds):
                waits.append(seconds)
                if requests[-1:]!=["/round/5"]: raise AssertionError((requests,read(Path(tmp)/"status.json")["stage"]))
                marker.touch()
                if seconds>.25 or len(waits)!=1: raise AssertionError(('uninterruptible retry',seconds))
            def limited(origin,path):
                requests.append(path)
                if path=='/round/5':
                    raise discovery.RateLimited()
                return answer(origin,path)
            with patch.object(control,'HOME',Path(tmp)),patch.object(control,'BASE',file), \
                    patch.object(discovery,'configured',return_value=p), \
                    patch.object(discovery,'get',limited),patch.object(discovery,'time',SimpleNamespace(time=time.time,monotonic=time.monotonic,sleep=interrupt)):
                control.follow(SimpleNamespace(cmd='resume',peer=None))
                state=read(Path(tmp)/'status.json')
                require(waits and state['stage']=='stopped' and state['floor']==old,'wrong stop status')
                require(not control.running(),'writer lock retained')
                require(db.execute('SELECT max(height) FROM blocks').fetchone()==(3,),'partial commit')
                require(Node.load(db).floor()==old,'changed retained floor')
            marker.unlink()
            print('PASS STOP during 429 rolls back provisional round and releases writer')
            health={}
            node=discovery.sync(db,Node.load(db),p,health)
            require(node.chain.height==6 and node.floor()==Node.load(db).floor(),'restart')
            require(health=={'1':'limited','2':'selected'},'limited donor')
            with patch.object(control,'HOME',Path(tmp)):
                control.display('following',node,feeds=health)
                require('limited' in (Path(tmp)/'index.html').read_text(),'English snapshot')
                french=(Path(tmp)/'fr.html').read_text()
                require('limite atteinte' in french and 'sélectionnée' in french,'French snapshot')
            print('PASS both snapshots after a 429 and successful relay catch-up')
            calls.clear()
            discovery.sync(db,node,p,{})
            require(not calls,'redownloaded stable rounds')
            print('PASS pinned join, relay after discovery loss, interruption, cold catch-up, no signer')


if __name__=='__main__':
    os.umask(0o077)
    budget()
    exercise(Path(__file__).resolve().parent/'sample')
