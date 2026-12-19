"""Private TEST proof-only listener. No live feed, resolver, upstream, submission or admin API."""
import asyncio
import base64
from hashlib import sha256
import json
from pathlib import Path
import ssl
import subprocess
import sys
from types import MappingProxyType
from aiohttp import web

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from gate import Gate, guard, raw, CID

FIRST='bafkreifozxybfeb4pa7akriuzl54rtc5uhjs46tn6l3cpawrcxvd2yjreq'
LAST='bafkreidogxtas2t43hziy2nxejcohs6xhqvrpyaas4s6gvu4guhgqk63ka'
HOST='participant.invalid'

def verify(kit,source,export):
    """Audit only the exact 13-block fixture. The native process exits before binding."""
    report=json.loads(subprocess.check_output(['bash',HERE/'../../overlap/audit.sh',kit,source,FIRST,LAST,export],
                                              timeout=180))
    if report['objects']!=53 or report['balances']!=[40,70,86] or len(report['blocks'])!=13:
        raise ValueError('Unverified archive')
    return report

def load(export):
    # Only traverse the anchored graph. Extra files in the export never become routable.
    data={}
    def take(key):
        if not CID.fullmatch('/ipfs/'+key):
            raise ValueError('CID required')
        path=export/key
        if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=1048576:
            raise ValueError('Object bounds')
        with path.open('rb') as f:
            b=f.read(1048577)
        if len(b)>1048576 or 'b'+base64.b32encode(b'\x01\x55\x12\x20'+sha256(b).digest()).decode().lower().rstrip('=')!=key:
            raise ValueError('Wrong bytes')
        data[key]=b
        return json.loads(b)
    m=take(LAST)
    profile=take(m['profile'])
    parts=('seals','receipts','checkpoints')
    for i in range(1,14):
        prefix=dict(m,**{k:m[k][:i] for k in parts})
        k='b'+base64.b32encode(b'\x01\x55\x12\x20'+sha256(raw(prefix)).digest()).decode().lower().rstrip('=')
        if take(k)!=prefix or (i==1 and k!=FIRST):
            raise ValueError('Prefix')
        for part in parts:take(m[part][i-1])
    if len(data)!=53 or sum(map(len,data.values()))!=8031816:
        raise ValueError('Incomplete')
    return MappingProxyType(data),profile['chain']

async def start(gate,records,tls,*,private_test=False):
    if private_test is not True or gate.host!=HOST:
        raise ValueError('Disposable loopback TEST only')
    gate.mode('off')
    @web.middleware
    async def proof_only(req,handler):
        if req.method!='GET' or not CID.fullmatch(req.path):
            raise web.HTTPForbidden()
        return await handler(req)
    async def proof(req):
        b=records.get(req.path[6:])
        return web.Response(body=b,status=200 if b else 404)
    app=web.Application(middlewares=[proof_only,guard(gate,8871)],client_max_size=1)
    app.router.add_get('/ipfs/{key}',proof,allow_head=False)
    runner=web.AppRunner(app,access_log=None,auto_decompress=False,shutdown_timeout=2)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',0,ssl_context=tls).start()
    return runner
