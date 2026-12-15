"""Historical TEST clock, simulated paths. Never contact a network or start a service."""
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import tempfile
import os
import time

import discovery
from engine import Node, connect, digest, keyless, read, require, sha
from test_node import fail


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
        if origin==paths[0]['origin'] and (offline or path.startswith('/round/')):
            raise OSError('offline')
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
            node=discovery.sync(db,Node.load(db),p,{})
            require(node.chain.height==6 and node.floor()==Node.load(db).floor(),'restart')
            calls.clear()
            discovery.sync(db,node,p,{})
            require(not calls,'redownloaded stable rounds')
            print('PASS pinned join, relay after discovery loss, interruption, cold catch-up, no signer')


if __name__=='__main__':
    os.umask(0o077)
    exercise(Path(__file__).resolve().parent/'sample')
