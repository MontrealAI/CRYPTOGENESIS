"""Read back participant and proof bytes from one privately approved entry.

Inputs stay local. No cookies, redirects, writes, WebSockets or shutdown API.
Verify authorization and the real host dependency map separately.
"""
from pathlib import Path
from urllib.parse import urlsplit
import asyncio,json,hashlib,sys,time
from aiohttp import ClientSession,ClientTimeout,DummyCookieJar
from check import read,identity,require

OMIT={'lab.js','operators.html','operators.js','recovery.js','role.html','role.js'}


def placement(services,origin):
    require(bool(origin),'missing origin')
    for kind,minimum in [('validators',3),('witnesses',2),('entry',1),('relays',1),('ipfs',1),('sponsor',1)]:
        group=services[kind]
        require(isinstance(group,dict) and all(isinstance(v,list) and v and all(v) for v in group.values()),
                'missing dependency information')
        if kind=='validators':
            require(set(group)=={'seat-a','seat-b','seat-c','seat-d'},'wrong seats')
        if kind=='witnesses':
            require(set(group)=={'witness-1','witness-2','witness-3'},'wrong witness roster')
        require(sum(origin not in deps for deps in group.values())>=minimum,'lost '+kind)
        if kind=='witnesses':
            require(all(origin not in group[w] for w in ('witness-1','witness-2')),'configured approver lost')


async def inspect_entry(plan,*,local=False):
    files=read('build.json')
    require(plan['build']==identity(files),'changed build')
    placement(plan['services'],plan['origin'])
    entry=plan['entry']
    u=urlsplit(entry)
    scheme='http' if local else 'https'
    require(u.scheme==scheme and u.hostname and not u.username and not u.password and not u.query
            and not u.fragment and u.path=='/v/'+plan['scope']+'/' and len(plan['scope'])==64,'entry')
    if local:
        require(u.hostname=='127.0.0.1','loopback required')
    base=scheme+'://'+u.netloc
    require(base in plan['services']['entry'] and plan['origin'] not in plan['services']['entry'][base],
            'shared entry dependency')
    total=0
    async with ClientSession(cookie_jar=DummyCookieJar(),trust_env=False,
                             timeout=ClientTimeout(total=40)) as session:
        async def get(url,limit):
            nonlocal total
            async with session.get(url,allow_redirects=False,headers={'Cache-Control':'no-cache'}) as res:
                require(res.status==200,'unavailable asset')
                buf=bytearray()
                async for chunk in res.content.iter_chunked(65536):
                    require(len(buf)+len(chunk)<=limit,'oversize')
                    buf.extend(chunk)
                total+=len(buf)
                return buf
        session_raw=await get(entry+'session.json',1048576)
        require(hashlib.sha256(session_raw).hexdigest()==plan['scope'],'session changed')
        cfg=json.loads(session_raw)
        descriptor=json.loads(await get(base+'/chain.json',1048576))
        require(cfg['pins']==descriptor['pins']==plan['pins'] and cfg['pins']['height']==1,'untrusted chain')
        require(cfg['source']=='e555d866a85fbebf918fcf0761ec62bbf0dba388' and
                cfg['rounds']=='standard-dual-pq-rounds-v2' and cfg['launch']=='pq-only-valueless-v1','profile')
        for key,values in [('relays',cfg['relays']),('ipfs',cfg['providers']),('ipfs',descriptor['providers'])]:
            routes=plan['services'][key]
            require(all(v in routes and urlsplit(v).scheme==scheme for v in values) and
                    any(plan['origin'] not in routes[v] for v in values),'no approved survivor')
        for directory in (entry,base+'/proof/'):
            for name,sha in files.items():
                if name in OMIT:
                    continue
                raw=await get(directory+('' if name=='index.html' else name),33554432)
                require(hashlib.sha256(raw).hexdigest()==sha,'asset changed '+name)
    now=int(time.time()*1000)
    require(now<plan['startMs']<plan['endMs']<=min(cfg['expiry'],plan['checkpointExpiryMs']),
            'insufficient time')
    return dict(bundle=identity(files),assets=2*(len(files)-len(OMIT)),bytes=total,
                decision='Bytes and declared dependencies only. No outage authorization.')


if __name__=='__main__':
    try:
        print(json.dumps(asyncio.run(inspect_entry(json.loads(Path(sys.argv[1]).read_bytes())))))
    except Exception:
        sys.exit('HOLD. Verify the private entry, placement, time and file hashes with the operator.')
