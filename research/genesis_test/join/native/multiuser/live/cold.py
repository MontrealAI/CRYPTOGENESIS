"""Fetch the complete prefix over HTTPS by CID without relying on a wallet or warm store."""
import asyncio, json, sys
from pathlib import Path
from exercise import cid,sha,raw
from host import connection
from port import replay,digest
def require(ok,label):
    if not ok: raise ValueError(label)
async def restore(link,out):
    out.mkdir()
    directory=out/'blocks'
    directory.mkdir()
    url,room=link.strip().split('/#room/')
    require(len(room)==64 and url.startswith('https://'),'room')
    async with connection() as client:
        limit=asyncio.Semaphore(4)
        async def get(path):
            async with limit:
                async with client.get(url+path,headers={'Cache-Control':'no-cache'},allow_redirects=False) as r:
                    require(r.status==200,'unavailable proof')
                    b=await r.read()
                    require(len(b)<=1048576,'oversized proof')
                    return b
        async def fetch(k):
            b=await get('/ipfs/'+k+'?format=raw')
            require(cid(b)==k,'wrong CID')
            (directory/k).write_bytes(b)
            return json.loads(b)
        conf=await get('/session/'+room)
        require(sha(conf)==room,'wrong bootstrap')
        pins=json.loads(conf)['pins']
        entries=json.loads(await get('/feed/'+room))['entries']
        roots=[x['cid'] for x in entries]
        manifest=await fetch(roots[-1])
        names=['seals','receipts','checkpoints']
        n=len(roots)
        require(0<n<=40 and all(len(manifest[k])==n for k in names),'wrong shape')
        data=await fetch(manifest['profile'])
        require(data['chain']==pins['chain'] and data['pin']==pins['pin'],'chain')
        for k in names:
            data[k]=await asyncio.gather(*(fetch(h) for h in manifest[k]))
        require(digest(data['checkpoints'][0])==pins['head'] and roots[0]==pins['cid'],'checkpoint')
        ch,_,rows=replay(data,False,recover=True)
        require(rows[0]['receipt']['block_hash']==pins['tip'],'wrong origin')
        for h,row in enumerate(rows,1):
            prefix=dict(manifest,**{k:manifest[k][:h] for k in names})
            require(cid(raw(prefix))==roots[h-1] and row['ids']==entries[h-1]['ids'],'false feed')
            (directory/roots[h-1]).write_bytes(raw(prefix))
        result=dict(chain=ch.chain_id,height=n,root=roots[-1],tip=ch.tip,fetched=2+3*n,
          first=rows[0]['settlements'],last=rows[-1]['settlements'],fees=ch.state['accounts']['fees']['balance'],
          escrow=sum(j['escrow'] for j in ch.state['compute']['jobs'].values()))
        (out/'result.json').write_bytes(raw(result))
        print(json.dumps(result))
if __name__=='__main__':asyncio.run(restore(Path(sys.argv[1]).read_text(),Path(sys.argv[2])))
