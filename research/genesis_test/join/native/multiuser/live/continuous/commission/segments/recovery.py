"""Signer-free TEST recovery. All network endpoints come from pinned or authenticated data."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import resource
import time
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from aiohttp import web
from gateway import check_origin, descriptor
from segments import canonical, checked, key, opened, raw, require, PAGE, LIMIT
from receipt import receipt
from transfer import transfer


def sha(data):
    return hashlib.sha256(data).hexdigest()


def origins(items, minimum=1):
    require(isinstance(items, list) and minimum <= len(items) <= 6 and len(set(items)) == len(items), 'Origin set')
    for item in items:
        check_origin(item)
    return items


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Reads:
    def __init__(self, budget):
        self.budget = budget
        self.bodies = 0
        self.attempts = 0
        self.client = build_opener(Direct(), ProxyHandler({}))

    def __call__(self, url, limit):
        self.attempts += 1
        require(self.bodies < self.budget, 'Body budget')
        with self.client.open(url, timeout=8) as r:
            require(r.status==200 and not r.headers.get('Content-Encoding'), 'Unexpected transport')
            data = r.read(min(limit+1, self.budget-self.bodies))
            self.bodies += len(data)
            require(len(data)<=limit and self.bodies < self.budget, 'Body budget exhausted')
            return data


def discover(trust, pin, read, now):
    require(len(trust)<=16384 and sha(trust)==pin, 'Independent trust digest')
    t=json.loads(trust)
    s=t['session']
    require(t['schema']=='join-trust-1' and type(t['minimum']) is int and t['minimum']>=1,'Profile')
    origin=origins(s['providers'])[0]
    require(raw(s)==descriptor(s['pins'],origin), 'Unsupported session')
    authority=Ed25519PublicKey.from_public_bytes(base64.b64decode(t['key'],validate=True))
    candidates=[]
    for endpoint in origins(t['bootstrap'],2):
        try:
            env=json.loads(read(endpoint+'/routes.json',16384))
            b=env['body']
            authority.verify(base64.b64decode(env['signature'],validate=True),raw(b))
            require(b['schema']=='join-routes-1' and b['room']==sha(raw(s)) and
                    b['chain']==s['pins']['chain'], 'Binding')
            require(all(type(b[k]) is int and 0<b[k]<2**53 for k in ('issued','expires','version','height'))
                    and b['issued']<=now<b['expires']<=b['issued']+21600000 and b['version']>=t['minimum'],'Expiry')
            key(b['root'])
            origins(b['proofs'])
            candidates.append(b)
        except (OSError, ValueError, KeyError, TypeError, InvalidSignature, AttributeError, RecursionError):
            continue
    require(candidates,'No signed directory')
    best=max(candidates,key=lambda d:d['version'])
    for b in candidates:
        require((b['version']!=best['version'] or raw(b)==raw(best)) and b['height']<=best['height']
                and (b['height']!=best['height'] or b['root']==best['root']), 'Conflicting directories')
    return s['pins'],best,candidates


def download(store, directory, anchors, read, now):
    providers=directory['proofs'][:]
    def take(path, bound, validate):
        for origin in providers[:]:
            require(now()<directory['expires'], 'Renew the directory')
            try:
                result=validate(read(origin+path,bound))
                require(now()<directory['expires'], 'Expired during read')
                return result
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                providers.remove(origin)
                providers.append(origin)
        raise ValueError('No valid copy')
    def page(first,count):
        def validate(data):
            p=canonical(data)
            require(p['first']==first and len(p['triples'])==count, 'Page disagreement')
            return data
        return take('/join-pages/1/%d/%d'%(first,count),16384,validate)
    def get(k):
        return take('/ipfs/'+key(k),LIMIT,lambda data:checked(k,data))
    report=transfer(store,directory['height'],directory['root'],page,get)
    for b in anchors:
        store.confirm(b['height'], b['root'])
    require(now()<directory['expires'],'Expired during verification')
    return report


def reader(store):
    """Optional local edge. Exclusive open, no admission or signer route."""
    app=web.Application(client_max_size=1024)
    async def page(req):
        try:
            return web.Response(body=store.page(int(req.match_info['first']),int(req.match_info['count'])))
        except ValueError:
            raise web.HTTPNotFound() from None
    async def block(req):
        try:
            return web.Response(body=store.get(key(req.match_info['id'])))
        except ValueError:
            raise web.HTTPNotFound() from None
    app.router.add_get('/join-pages/1/{first:[0-9]+}/{count:[0-9]+}',page)
    app.router.add_get('/ipfs/{id}',block)
    return app


def main():
    p=argparse.ArgumentParser()
    p.add_argument('store',type=Path)
    p.add_argument('database_budget',type=int)
    p.add_argument('trust',type=Path)
    p.add_argument('pin')
    p.add_argument('body_budget',type=int)
    p.add_argument('--prior',nargs=4,metavar=('VERSION','HEIGHT','ROOT','DIRECTORY_SHA256'))
    p.add_argument('--receipt')
    p.add_argument('--serve',type=int)
    args=p.parse_args()
    start,cpu=time.monotonic(),time.process_time()
    now=lambda:int(time.time()*1000)
    read=Reads(args.body_budget)
    with args.trust.open('rb') as f:
        pins,d,anchors=discover(f.read(16385),args.pin,read,now())
    floor=None
    if args.prior:
        version,h,root,previous=args.prior
        floor=int(h),key(root)
        require(d['version']>int(version) or (d['version']==int(version) and sha(raw(d))==previous),'Directory regression')
    with opened(args.store,pins,args.database_budget,floor) as store:
        report=download(store,d,anchors,read,now)
        if args.receipt:
            report['early']=receipt(store,args.receipt)
        report.update(version=d['version'],directory=sha(raw(d)),seconds=round(time.monotonic()-start,3),
                      cpu_seconds=round(time.process_time()-cpu,3),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      successful_response_stream_bytes=read.bodies,attempts=read.attempts,
                      sqlite_bytes=(args.store/'archive.sqlite').stat().st_size)
        print(json.dumps(report),flush=True)
        if args.serve is not None:
            require(1024<=args.serve<=65535,'Loopback port')
            web.run_app(reader(store),host='127.0.0.1',port=args.serve,access_log=None)


if __name__=='__main__':
    main()
