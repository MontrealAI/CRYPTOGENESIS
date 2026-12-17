"""Use the original browser operator UI and relay its native round traffic."""
import asyncio,json,hashlib
from kit import web
from port import digest,SEATS,transaction_id
from history_fixture import put


class Panel:
    def __init__(self,entry,a,b,blocks):
        self.entry,self.a,self.b,self.blocks=entry,a,b,blocks
        self.pages={}
        self.certified=asyncio.Queue()
        self.doc=None
        self.height=0
        self.cut=False

    async def enroll(self,chrome,other):
        names=[*SEATS,'witness-1','witness-2','witness-3','sponsor']
        async def open_role(n):
            page=await (other if n=='seat-d' else chrome).new_page()
            self.pages[n]=page
            page.on('console',lambda msg:print(n,msg.text[:160],flush=True) if msg.type=='error' and 'Error:' in msg.text else None)
            await page.goto(self.entry+'/panel/role.html')
            if n in ['witness-1','witness-2']:
                async def publish(bundle):
                    return await self.pin(n,bundle)
                await page.expose_function('labWrite',publish)
                await page.evaluate('()=>{pinHistory=async (_,bundle)=>labWrite(bundle)}')
            return await page.evaluate('n=>enroll(n)',n)
        roster=dict(zip(names,await asyncio.gather(*(open_role(n) for n in names)),strict=True))
        c=await self.pages['sponsor'].evaluate("""async r=>{
          const w=role();try{return await w('commission',r)}finally{w.close()}
        }""",roster)
        self.profile=c['profile']
        self.manifest=dict(schema='join-native-history-1',profile=put(self.blocks,self.profile),
                           seals=[],checkpoints=[],receipts=[])
        for route in (self.a,self.b):
            assert await route.ask(dict(attach=self.profile['chain']))=={'ok':True}
        async def activate(n):
            routes=[self.a.url] if n=='seat-d' else [self.a.url,self.b.url]
            cfg=dict(roster=roster,profileDigest=c['digest'],providers=[],relays=routes,
                     approvers=['witness-1','witness-2'],direct=False)
            await self.pages[n].evaluate('([cfg,pin])=>activate(cfg,pin)',[cfg,digest(cfg)])
        await asyncio.gather(*(activate(n) for n in names))
        await self.pages['sponsor'].click('#seed')
        print('eight enrolled browser panels',flush=True)
        return self.profile

    async def pin(self,name,doc):
        # The existing role UI calls the local fixture writer after accept().
        # No HTTP writes. Both witnesses must agree before indexing.
        height=len(doc['seals'])
        if not hasattr(self,'pending'):
            self.pending={}
        group,done=self.pending.setdefault(height,({},asyncio.get_running_loop().create_future()))
        group[name]=hashlib.sha256(json.dumps(doc,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        if len(group)<2:
            return await asyncio.wait_for(asyncio.shield(done),90)
        assert len(set(group.values()))==1 and height==self.height+1
        assert doc['profile']==self.profile
        self.height=height
        self.doc={**self.profile,**{k:doc[k] for k in ['seals','checkpoints','receipts']}}
        for kind in ['seals','checkpoints','receipts']:
            self.manifest[kind].append(put(self.blocks,doc[kind][-1]))
        cp=doc['checkpoints'][-1]
        block=doc['seals'][-1]['native_block']
        item,=block['body']['transactions']
        votes=sorted(block['certificate'])
        seats=SEATS[:3] if self.cut else SEATS
        assert len(votes)>=3 and set(votes)<=set(seats)
        row=dict(chain=self.profile['chain'],height=height,cid=put(self.blocks,self.manifest),
                 ids=[transaction_id(item)],requests=[digest(item['body'])])
        # The supervisor indexes only already certified data, never steps validators.
        routes=[self.b] if self.cut else [self.a,self.b]
        pins=[await route.ask(row) for route in routes]
        assert all(r['pinned']==2+3*height for r in pins)
        self.certified.put_nowait(dict(row,head=digest(cp),tip=cp['statement']['block_id'],votes=votes,
            online=seats,retained=pins,settlement=digest(doc['receipts'][-1][0])))
        done.set_result(dict(cid=row['cid'],copies=len(pins)))
        return done.result()

    async def next(self):
        try:
            result=await asyncio.wait_for(self.certified.get(),110)
            for n,page in self.pages.items():
                if n=='seat-d' and self.cut:
                    continue
                await page.wait_for_function('h=>height===h',arg=result['height'],timeout=30000)
            print('over relay',result['height'],result['votes'],flush=True)
            return result
        except Exception:
            for n,page in self.pages.items():
                print(n,await page.evaluate("()=>[height,started,held,peer.open.size,peer.rx,peer.tx,by('status').textContent]"),flush=True)
            raise

    async def finish(self,results):
        assert await self.pages['seat-d'].evaluate('height===3 && peer.open.size===0')
        for key in ['intent','round','sealed','partial','cert']:
            assert results['survivor']['counts'][key]>results['beforeB']['counts'].get(key,0)
        results['panelSources']={n:hashlib.sha256((web/n).read_bytes()).hexdigest() for n in
                       ['role.html','role.js','network.js','worker.js','field.py','port.py']}
        results['isolatedSeatHeight']=3
        return self.doc
