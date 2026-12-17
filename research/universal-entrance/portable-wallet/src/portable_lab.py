"""Run with the existing disposable #215 integration harness. Never run on an installed validator."""
import sys,os,asyncio,hashlib,base64
from pathlib import Path
os.umask(0o077)
harness,root,fronts,web,app,chromium,portable=map(Path,sys.argv[1:])
sys.path.insert(0,str(harness))
import combined as c
from aiohttp import web as http
from visitors import Visitors
from room import Routes
original=c.transport.static
def static(root,port):
 site=original(root,port)
 @http.middleware
 async def one(req,handler):
  if req.path==c.transport.PREFIX and req.method=='GET':
   return http.FileResponse(root/('Portable.html' if port==8873 else 'replicas/recovered.html'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
  if req.path.endswith('/trust.json'):raise http.HTTPNotFound()
  raise http.HTTPNotFound()
 site.middlewares.append(one)
 return site
c.transport.static=static
original_open=c.Room.open
async def opening(self,stack,primary):
 await original_open(self,stack,primary)
 if primary:
  body=portable.read_bytes()
  assert body.count(b'__ROOM_PIN__')==1
  body=body.replace(b'__ROOM_PIN__',self.pin.encode())
  descriptor=(root/'trust.json').read_bytes()
  assert hashlib.sha256(descriptor).hexdigest()==self.pin and len(descriptor)<=16384
  assert body.count(b'__PUBLIC_DESCRIPTOR__')==1
  body=body.replace(b'__PUBLIC_DESCRIPTOR__',base64.b64encode(descriptor))
  (root/'Portable.html').write_bytes(body)
  proc=await asyncio.create_subprocess_exec('node',str(Path(__file__).with_name('mirror.mjs')),str(app),str(root/'Portable.html'),str(root/'replicas'),hashlib.sha256(body).hexdigest())
  assert await proc.wait()==0
  assert (root/'replicas/recovered.html').read_bytes()==body
  print('Portable',len(body),hashlib.sha256(body).hexdigest(),flush=True)
c.Room.open=opening
class PortableVisitors(Visitors):
 async def page(self,i):
  p=await super().page(i)
  p.on('pageerror',lambda e:print('pageerror',str(e)[:155]))
  p.on('console',lambda m:print('console',m.text[:110]) if m.type=='error' and not m.text.startswith('Failed to load resource') else None)
  p.on('response',lambda r:print('unexpected',r.status,r.url.split('?')[0][:70]) if r.status==404 else None)
  return p
 async def wallet(self,i):
  p=await self.page(i)
  if i==1:
   link=await self.first.locator('a[target=_blank][href^="https://localhost:8875/CRYPTOGENESIS/?net="]').first.get_attribute('href')
   assert link=='https://localhost:8875/CRYPTOGENESIS/?net='+self.net.pin
   await p.goto(link)
   await p.click('#lang')
   await p.wait_for_function("location.search.startsWith('?fr&')")
   print('Second origin introduction consumed',flush=True)
  else:await p.goto(self.url(i))
  await p.click('#join[href]',timeout=115000)
  await p.click('#create',timeout=75000)
  await p.wait_for_selector('#get:enabled')
  if i==0:self.first=p
  assert await p.evaluate("!directPeer&&!document.querySelector('#shareProofs').checked")
  print('Wallet ready',i,flush=True)
  return p
c.Visitors=PortableVisitors
if __name__=='__main__':asyncio.run(c.run(root,fronts,web,app,chromium))
