"""Connect a public, read-only TEST spool to the installed observer over loopback peers.
No signer input, wallet path, journal access, admission queue or authorization.
"""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from follow import Follower, Peer, emit, native, require
from prefix import recover_link


def observe(a):
    pins = native.pinned(a.pins,a.pin)
    first_verified = None
    with closing(Follower(a.store,pins,a.quota,a.receipt)) as observer, closing(
            Peer('loop.mjs',str(a.verified),pins['cid'],pins['chain'],'direct')) as link:
        for msg in sys.stdin:
            report = json.loads(msg)
            if report['state']!='verified_history':
                emit(report)
                continue
            t = report['target']
            started = time.monotonic()
            if first_verified and observer.height==first_verified:
                link.ask('replace',mode='relay')
            require(link.ask('announce',target=t)['target']==t,'GossipSub')
            received = link.ask('next',after=observer.height,wait=5000)['target']
            before = link.paths.copy()
            newer = observer.accept(link,received)
            require(newer['target']==t and newer['proof']==report['proof'] and
                    newer['proof']['cid']==a.receipt,'Independent observer mismatch')
            v1 = recover_link(observer,a.original)
            require(sha256(v1).hexdigest()==a.prefix_hash,'Changed receipt link')
            if not first_verified:
                first_verified = observer.height
            emit(dict(event='independent_local_replay',observed_unix=int(time.time()),
                      path=link.paths-before,execution_s=newer['seconds'],
                      propagation_and_check_s=round(time.monotonic()-started,3),
                      v1_root=report['v1_root'],original_link=a.original,
                      height=observer.height,root=t['root'],tip=t['tip'],
                      executed=newer['executed'],receipt=newer['proof']['cid']))
            if observer.height>=a.until:
                emit(dict(event='stopped',stats=link.ask('stop')['stats']))
                return
        raise RuntimeError('Projection stopped early')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for k in ['verified','store','pins']:
        p.add_argument(k,type=Path)
    for k in ['pin','receipt','original','prefix_hash']:
        p.add_argument(k)
    p.add_argument('until',type=int)
    p.add_argument('--quota',type=int,default=128<<20)
    observe(p.parse_args())
