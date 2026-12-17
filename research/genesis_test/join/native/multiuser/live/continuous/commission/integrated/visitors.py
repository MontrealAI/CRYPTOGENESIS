"""Three participants. Request bodies and encrypted recovery never enter the report."""
import asyncio
import secrets
import time
from urllib.parse import urlsplit
from room import check, read
from wallets import balance, verify, quote
from exercise_access import UI, COPY


class Visitors:
    def __init__(self, network, browser):
        self.net = network
        self.browser = browser
        self.turns, self.submits, self.repeats, self.reads = [], [], [], []
        self.site = UI
        self.gateway = 'https://localhost:8871'

    @property
    def rows(self):
        return read(self.net.out/'feed')['entries']

    async def page(self, i):
        page = await self.browser.new_page(service_workers='block',
            viewport=dict(width=390 if i%2 else 1120,height=850))
        page.set_default_timeout(110000)
        def record(req):
            if req.method!='POST': return
            u = urlsplit(req.url)
            if u.path.startswith('/turn/') and 'x-test-turn' not in req.headers:
                self.turns.append((i,time.monotonic_ns()))
            if u.path.startswith('/submit/'):
                self.submits.append((i,time.monotonic_ns(),u.port,req.post_data_json))
        def proof(r):
            if r.ok and '/ipfs/' in r.url:
                self.reads.append(urlsplit(r.url).port)
        page.on('request',record)
        page.on('response',proof)
        return page

    def url(self, i):
        return self.site+('?fr' if i%2 else '?en')+'&net='+self.net.pin

    async def wallet(self,i):
        p = await self.page(i)
        await p.goto(self.url(i))
        await p.click('#join[href]')
        await p.click('#create')
        await p.wait_for_selector('#get:enabled')
        check(await p.evaluate("!directPeer&&!document.querySelector('#shareProofs').checked"),'Sharing')
        return p

    async def claim(self):
        self.wallets = wallets = [await self.wallet(i) for i in range(3)]
        self.addresses = [await p.text_content('#account') for p in wallets]
        check(len(set(self.addresses))==3,'Distinct wallets')
        await asyncio.gather(*(p.click('#get') for p in wallets))
        await asyncio.gather(*(balance(p,100) for p in wallets))
        first = [next(t for j,t in self.turns if i==j) for i in range(3)]
        self.spread = (max(first)-min(first))/1e6
        check(len(self.submits)==3 and max(first)<min(x[1] for x in self.submits) and
              {r[3]['id'] for r in self.submits}=={x['requests'][0] for x in self.rows[1:4]}
              and len(self.rows)==4,'Overlapping admission')
        await self.net.sync(4)
        for i,_,_,body in self.submits.copy():
            await self.repeat(wallets[i],body)
        print('Three grants, three repeats, turn spread ms',self.spread,flush=True)

    async def repeat(self,p,body):
        # Send the identical operation to the relay regardless of its initial route.
        response = await p.evaluate("""async ([room,body])=>{
          const base='https://localhost:8872'
          const t=await fetch(base+'/turn/'+room,{method:'POST'})
          if(!t.ok)return t.status
          const r=await fetch(base+'/submit/'+room,{method:'POST',headers:{
           'Content-Type':'application/json','X-TEST-Turn':(await t.json()).turn},
           body:JSON.stringify(body)})
          return r.ok?await r.json():r.status
        }""",[self.net.room,body])
        check(response=={'known':body['id']}, 'Different retry result')
        self.repeats.append(body['id'])

    async def exhausted(self):
        p = await self.wallet(3)
        async with p.expect_response(lambda r:'/submit/' in r.url and r.request.method=='POST') as result:
            await p.click('#get')
        check((await result.value).status==403 and len(self.rows)==4 and
              not (self.net.root/'spool/in/offer').exists(),'Grant budget exceeded')
        await p.context.close()
        print('Fourth grant refused, preserving payment admission',flush=True)

    async def backup(self,i):
        keeper = self.wallets[i]
        password = secrets.token_urlsafe(32)
        await keeper.locator('#recovery summary').click()
        await keeper.fill('#savePass',password)
        async with keeper.expect_download() as download:
            await keeper.click('#backup')
        file = await download.value
        encrypted = (await file.path()).read_bytes()
        await file.delete()
        self.saved = (self.addresses[i],password,encrypted)

    async def restore(self,amount):
        address,password,encrypted = self.saved
        p = await self.page(3)
        start = time.monotonic()
        await p.goto(self.url(3))
        await p.click('#join[href]')
        await p.click('#restore')
        await p.set_input_files('#file',dict(name='backup.json',mimeType='application/json',buffer=encrypted))
        await p.fill('#pass',password)
        await p.click('#importNow')
        await balance(p,amount)
        self.ready_ms = round((time.monotonic()-start)*1000)
        check(await p.text_content('#account')==address,'Restore mismatch')
        return p

    async def history(self,row,*,only_mirror=False):
        start = time.monotonic()
        p = await self.page(5)
        i = len(self.reads)
        tx = row['ids'][0]
        await p.goto(self.url(5)+'#receipt/'+self.net.room+'/'+row['cid']+'/'+tx)
        await p.wait_for_function("()=>document.querySelector('#status').textContent==='Historique vérifié'")
        check(await p.text_content('#height')=='#'+str(row['height']) and
              tx in await p.text_content('#proof') and not await p.get_attribute('#join','href'),
              'Missing historical receipt')
        if only_mirror:
            check(set(self.reads[i:])=={8874},'Expected only cold Helia reads')
        await p.context.close()
        return round((time.monotonic()-start)*1000)

    async def turn(self,p):
        return await p.evaluate("async url=>(await fetch(url,{method:'POST'})).status",
                                self.gateway+'/turn/'+self.net.room)

    async def pay(self,p,h,amount,expected,gap=None):
        before = len(self.submits)
        await quote(p,amount)
        await p.click('#send')
        if gap:
            await gap(p)
        await balance(p,expected)
        check(len(self.submits)==before+1 and len(self.rows)==h,'Submission count')
        _,_,port,body = self.submits[-1]
        check(self.rows[-1]['ids']==[body['id']] and body['id'] in await verify(p),'Payment receipt')
        if self.site==COPY:
            check(port==8872,'Expected surviving gateway')
        await self.repeat(p,body)
        await self.net.sync(h)
        print('Payment and repeat',h,expected,port,flush=True)
        return body['id']

    async def close_wallets(self):
        for p in self.wallets:
            if not p.is_closed():
                await p.context.close()
        self.site = COPY
        self.gateway = 'https://localhost:8872'
