"""Outbound-only TEST bootstrap. Only an authenticated installer supplies the network."""
from contextlib import closing
from http.client import HTTPSConnection, HTTPException
from pathlib import Path
import re
import ssl
import time
from urllib.parse import urlsplit

from engine import Node, Stale, codec, digest, history, require, scope, sha

ROOT = Path(__file__).resolve().parent
NETWORK = ROOT/'network.json'


def validate(policy):
    require(set(policy)=={'schema','chain','profile','first','floor_height','floor_sha256',
                          'decision','expires','paths'} and policy['schema']=='omega-observer-test-v1',
            'approved TEST network required')
    for field in ('chain','profile'):
        require(re.fullmatch('[0-9a-f]{96}:[0-9a-f]{96}',policy[field]),'bad chain pin')
    for field in ('first','floor_sha256','decision'):
        require(re.fullmatch('[0-9a-f]{64}',policy[field]) and int(policy[field],16),'missing review pin')
    require(type(policy['expires']) is int and time.time()<policy['expires'] and
            type(policy['floor_height']) is int and policy['floor_height']>=1,'roster unavailable')
    paths=policy['paths']
    require(type(paths) is list and 2<=len(paths)<=8,'discovery paths')
    hosts=set()
    owners=set()
    for item in paths:
        require(set(item)=={'origin','operator','kind'} and item['kind'] in ('peer','relay'),
                'unknown discovery role')
        require(re.fullmatch('[0-9a-f]{64}',item['operator']) and int(item['operator'],16),'operator pin')
        origin=item['origin']
        u=urlsplit(origin)
        require(re.fullmatch(r'https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?',origin)
                and u.hostname and u.hostname not in hosts and not u.hostname.endswith('.')
                and u.port not in (0,443),'distinct exact HTTPS hosts required')
        hosts.add(u.hostname)
        owners.add(item['operator'])
    require(len(owners)>=2 and any(a['kind']=='peer' and b['kind']=='relay' and
            a['operator']!=b['operator'] for a in paths for b in paths),'independent relay required')
    return policy


def configured():
    if not NETWORK.exists():
        return None
    # Must be included by the trusted packager. Never accept an unlisted sidecar.
    raw=NETWORK.read_bytes()
    entries=[s for s in (ROOT/'KIT.sha256').read_text().splitlines() if s.endswith('  network.json')]
    require(entries==[sha(raw)+'  network.json'],'unbound discovery configuration')
    return validate(codec.loads(raw))


class Stopped(Exception):
    """Unwind the active SQLite transaction before returning control."""


def check_stop(cancel):
    if cancel is not None and cancel():
        raise Stopped()


class RateLimited(OSError):
    pass


def get(origin,path):
    u=urlsplit(origin)
    try:
        with closing(HTTPSConnection(u.hostname,u.port,timeout=5,context=ssl.create_default_context())) as conn:
            conn.request('GET',path,headers={'Accept':'application/json','Connection':'close'})
            response=conn.getresponse()
            if response.status==429:
                raise RateLimited('read budget exhausted')
            if response.status!=200:
                raise OSError('feed unavailable')
            require(response.getheader('Content-Type')=='application/json' and
                    not response.getheader('Content-Encoding') and
                    not response.getheader('Transfer-Encoding'),'bad response type')
            size=int(response.getheader('Content-Length','-1'))
            require(0<size<=codec.MAX_BYTES,'bad response length')
            raw=response.read(size)
            if len(raw)!=size:
                raise OSError('interrupted response')
            return codec.loads(raw)
    except HTTPException as exc:
        raise OSError('incomplete peer response') from exc


def inspect(paths,policy,health,known,cancel=None):
    available=[]
    stale=False
    for i,row in paths:
        check_stop(cancel)
        origin=row['origin']
        health[i]='unavailable'
        try:
            head=get(origin,'/head')
            check_stop(cancel)
            profile=known if known is not None else get(origin,'/profile')
        except OSError:
            continue
        chain=scope(profile,policy['profile'])
        require(chain.chain_id==policy['chain'],'different origin')
        stmt=head['statement']
        args=(profile['witness_policy'],profile['witness_pin'],head)
        tip,_=history.authenticate(*args,at_unix=stmt['issued_at'],minimum_height=1)
        if time.time()>=stmt['valid_until'] or tip['height']<policy['floor_height']:
            health[i]='expired' if time.time()>=stmt['valid_until'] else 'behind'
            stale=True
            continue
        history.authenticate(*args,at_unix=int(time.time()),minimum_height=1)
        health[i]='signed'
        available.append((tip['height'],tip['issued_at'],i,origin,profile,head))
    if not available:
        if stale:
            raise Stale('no current discovery response')
        raise OSError('no peers')
    return sorted(available,reverse=True)


class Feed:
    """Fetch a checkpoint and its matching seal once per height, never a state image."""
    def __init__(self,origins,profile,head,policy,health,cancel=None):
        self.cancel=cancel
        self.origins,self.profile,self.head,self.policy,self.health=origins,profile,head,policy,health
        self.height=None

    def fetch(self,key):
        check_stop(self.cancel)
        if key.name=='profile.json':
            return self.profile
        if key.name=='head.json':
            return self.head
        height=int(key.stem.removeprefix('seal-'))
        if self.height!=height:
            self.load_round(height)
        return self.record['seal' if key.name.startswith('seal-') else 'checkpoint']

    def load_round(self,height):
        # A new observer may need hundreds of rounds from one surviving
        # edge. Keep this transaction private and retry the same height once
        # after a full rate window. Never wait past either signed deadline.
        deadline=min(self.policy['expires'],self.head['statement']['valid_until'])
        for attempt in range(2):
            limited=False
            for index,origin in self.origins:
                check_stop(self.cancel)
                if time.time()>=deadline:
                    raise Stale('discovery or checkpoint expired')
                try:
                    row=get(origin,'/round/'+str(height))
                except RateLimited:
                    limited=True
                    self.health[index]='limited'
                    continue
                except OSError:
                    self.health[index]='unavailable'
                    continue
                require(set(row)=={'checkpoint','seal'},'invalid round')
                self.record=row
                self.height=height
                self.health[index]='selected'
                return
            if not limited or attempt:
                raise OSError('missing certified round')
            if time.time()+61>=deadline:
                raise Stale('insufficient time for another read window')
            if self.cancel is None:
                time.sleep(61)
            else:
                until=time.monotonic()+61
                while True:
                    check_stop(self.cancel)
                    remaining=until-time.monotonic()
                    if remaining<=0:
                        break
                    time.sleep(min(.2,remaining))



def sync(db,node,policy,health,progress=None,*,cancel=None):
    check_stop(cancel)
    validate(policy)
    paths=[(str(i),r) for i,r in enumerate(policy['paths'],1)]
    # Inspect every reachable signed head, including the relay, before selecting.
    # Prefer a direct peer when equally current. Never ignore a contradictory vote.
    heads=inspect(paths,policy,health,node.identity['profile'] if node else None,cancel)
    heads.sort(key=lambda x:(-x[0],-x[1],policy['paths'][int(x[2])-1]['kind']!='peer'))
    height,_,chosen,_,profile,head=heads[0]
    identity=dict(profile=profile,pin=policy['profile'],first=policy['first'],
                  archive=False,origin=policy['floor_sha256'],discovery=digest(policy))
    if node is None:
        node=Node(db,identity)
    require(node.identity==identity,'different discovery binding')
    require(height>=node.chain.height,'peer behind retained head')
    observations=[(h,w['statement']) for h,_,_,_,_,w in heads]
    origins=[(i,url) for h,_,i,url,_,_ in heads if h==height]
    feed=Feed(origins,profile,head,policy,health,cancel)
    # The accepted floor is an original numbered checkpoint, never an expiring renewal.
    def floor():
        check_stop(cancel)
        row=db.execute('SELECT cp FROM blocks WHERE height=?',(policy['floor_height'],)).fetchone()
        require(row and sha(row[0])==policy['floor_sha256'],'wrong independent checkpoint')
        require(time.time()<policy['expires'],'discovery approval expired')
    health[chosen]='selected'
    if node.head==head:
        # A renewed observation need not redownload an unchanged block.
        for h,statement in observations:
            cp,=db.execute('SELECT cp FROM blocks WHERE height=?',(h,)).fetchone()
            retained=codec.loads(cp)['statement']
            require(all(retained[k]==statement[k] for k in ('block_id','state_root')),'conflicting heads')
        floor()
        node.authenticate(head,archived=False)
        return node
    node.sync(ROOT,expected=digest(head),observations=observations,progress=progress,
              fetch=feed.fetch,before_commit=floor)
    return node
