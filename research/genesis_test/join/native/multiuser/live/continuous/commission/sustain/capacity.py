"""Deny-only capacity overlay for the pinned single-host TEST payment profile."""
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import sys
from aiohttp import web

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'single_host'))
from edge import linked_front as link, require, raw, digest


@dataclass(frozen=True)
class Limits:
    grants: int
    reserve: int
    free_bytes: int
    operation: int
    feed_bytes: int
    feed_growth: int

    def __post_init__(self):
        require(all(type(v) is int and v>=0 for v in vars(self).values()) and
                self.free_bytes and self.operation and 0<self.feed_growth<self.feed_bytes<=link.LIMIT,
                'Explicit limits required')


class Capacity:
    """Count grants from the signer-owned public projection. Never change native state."""
    def __init__(self,out,session,limits):
        self.out=link.directory(out)
        self.room=digest(raw(session))
        self.pins=session['pins']
        self.limits=limits
        self.cursor=None
        require(session['purpose']=='continuous-test' and session['launch']=='pq-only-valueless-v1','Scope')

    def load(self,key):
        require(link.CID.fullmatch(key),'Key')
        data=link.read(self.out/key)
        require(link.cid(data)==key,'CID')
        return json.loads(data)

    def count(self,entries):
        n=len(entries)
        require(n and entries[0]['cid']==self.pins['cid'] and entries[-1]['height']==n and
                entries[-1]['chain']==self.pins['chain'],'Enrollment')
        root=entries[-1]['cid']
        prior,anchor,budget,count=self.cursor or (0,None,9799,0)
        if n==prior:
            require(root==anchor,'Conflicting projection')
            return budget,count
        m=self.load(root)
        require(n>prior and m['schema']=='join-native-history-1' and all(len(m[p])==n for p in link.PARTS),'History')
        def prefix(h):
            return link.cid(raw(dict(m,**{k:m[k][:h] for k in link.PARTS})))
        require(prefix(1)==self.pins['cid'] and (not prior or prefix(prior)==anchor),'Changed prefix')
        if not prior:
            profile=self.load(m['profile'])
            accounts=profile['genesis']['accounts']
            require(profile['chain']==self.pins['chain'] and accounts['sponsor']['balance']==budget and
                    sum(a['balance'] for a in accounts.values())==10000,'Starting balances')
        for i in range(prior,n):
            item,=self.load(m['seals'][i])['native_block']['body']['transactions']
            tx=item['body']
            p=tx['payload']
            require(tx['chain_id']==self.pins['chain'],'Chain')
            if i==0:
                require(tx['kind']=='advance_profile' and p['stage']=='compute','Start')
            elif tx['kind']=='sponsor_account':
                require(tx['actor']=='sponsor' and p['amount']==100 and p['fee']==14,'Grant')
                budget-=114
                count+=1
            else:
                require(tx['kind']=='transfer' and tx['actor'].startswith('guest-') and p['fee']==9
                        and type(p['amount']) is int and p['amount']>0,'Unsupported operation')
                if p['to']=='sponsor':
                    budget+=p['amount']
            require(0<=budget<=10000,'Budget')
        self.cursor=n,root,budget,count
        return budget,count

    def inspect(self):
        lim=self.limits
        data=link.read(self.out/'feed')
        rows=json.loads(data)['entries']
        budget,count=self.count(rows)
        return dict(height=len(rows),sponsor=budget,grants=count,
                    available=max(0,min(lim.grants-count,(budget-lim.reserve)//114)),
                    headroom=(shutil.disk_usage(self.out).free>=lim.free_bytes+lim.operation and
                              len(data)+lim.feed_growth<=lim.feed_bytes))

    @property
    def guard(self):
        @web.middleware
        async def check(req,handler):
            if req.method!='POST' or (req.path=='/turn/'+self.room and req.headers.get('X-TEST-Turn')):
                return await handler(req)
            try:
                status=self.inspect()
                if not status['headroom']:
                    raise web.HTTPServiceUnavailable()
                if req.path=='/submit/'+self.room and not status['available'] and (await req.json())['key']=='request':
                    raise web.HTTPForbidden(reason='TEST grants paused')
            except (OSError,TypeError,ValueError,IndexError,KeyError,AttributeError,RecursionError):
                raise web.HTTPServiceUnavailable() from None
            return await handler(req)
        return check
