"""Select a complete feed from approved local handoffs. Never accept discovery as trust."""
import time
from pathlib import Path

from engine import Stale, digest, history, read, require


def sources(primary,mirrors):
    paths=[primary,*mirrors]
    require(len(paths)<=4 and len(set(paths))==len(paths) and all(
        p.is_absolute() and '..' not in p.parts for p in paths),'use one to four distinct absolute feeds')
    return paths


def configured(home):
    path=home/'mirrors.json'
    return [Path(s) for s in read(path)] if path.exists() else []


def choose(node,paths,expected,health):
    # Compare only authenticated statements. Missing/offline sources may drop
    # out, but an inconsistent chain, fork or malformed source must be surfaced.
    candidates=[]
    stale=False
    for i,p in enumerate(paths,1):
        health[str(i)]='unavailable'
        try:
            obj=read(p/'head.json')
            health[str(i)]='unverified'
            statement,_=history.authenticate(node.policy,node.pin,obj,
                         at_unix=obj['statement']['issued_at'],minimum_height=1)
            if obj['statement']['valid_until']<=int(time.time()):
                health[str(i)]='expired'
                stale=True
                continue
            history.authenticate(node.policy,node.pin,obj,at_unix=int(time.time()),minimum_height=1)
            require(read(p/'profile.json')==node.identity['profile'] and
                digest(read(p/'1.json'))==node.identity['first'],'wrong witness feed')
            candidates.append((statement['height'],statement['issued_at'],str(i),p,obj))
            health[str(i)]='signed'
        except OSError:
            health[str(i)]='unavailable'
    if not candidates:
        if stale:
            raise Stale('no fresh witness feed')
        raise FileNotFoundError('no witness feed')
    candidates.sort(key=lambda c:(-c[0],-c[1]))
    height,_,index,feed,head=candidates[0]
    tip=head['statement']
    require(expected is None or digest(head)==expected,'newest head differs from independent pin')
    for h,_,key,p,obj in candidates[1:]:
        a=obj['statement']
        # For an earlier observation only compare commitments. The trace actually
        # committed by Node.sync is checked again at the referenced heights.
        if h==height:
            require((a['block_id'],a['state_root'])==(tip['block_id'],tip['state_root']),
                    'different witness commitments')
        else:
            health[key]='behind'
    health[index]='selected'
    return feed,digest(head),[(h,o['statement']) for h,_,_,_,o in candidates[1:]]


def sync(node,paths,*,expected=None,health=None,**kwargs):
    if len(paths)==1:
        return node.sync(paths[0],expected=expected,**kwargs)
    require(not node.identity['archive'],'offline only')
    feed,pin,others=choose(node,paths,expected,health if health is not None else {})
    node.sync(feed,expected=pin,observations=others,**kwargs)
