import asyncio, json, os, subprocess, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
base=Path(sys.argv[1]).resolve()
if not __debug__ or any((base/name).exists() for name in ['roles.json','Prepared.html']):
 raise SystemExit('Use a fresh disposable extraction with assertions')
home=tempfile.TemporaryDirectory()
env=dict(os.environ, HOME=home.name)
def run(*args):
 return subprocess.run(args,cwd=base,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
async def main():
 assert run('./Preserve - Conserver','--check').returncode==0
 ids=json.loads(run('./node','--input-type=module','-e',"""import {createLibp2p} from 'libp2p'; console.log(JSON.stringify(await Promise.all([1,2].map(async()=> (await createLibp2p({start:false})).peerId.toString()))))""").stdout)
 async with async_playwright() as pw:
  browser=await pw.chromium.launch(executable_path=sys.argv[2],args=['--disable-background-networking'])
  tab=await browser.new_page(offline=True,viewport={'width':390,'height':844})
  await tab.goto((base/'SETUP.html').as_uri())
  assert await tab.is_disabled('#save')
  for r,g in [(True,False),(False,True),(True,True)]:
   await tab.set_checked('#r',r)
   await tab.set_checked('#g',g)
   if r:
    await tab.fill('#ip','10.0.0.1')
    await tab.fill('#port','8443')
    await tab.fill('#peers',ids[0]+' 10.0.0.2\n'+ids[1]+' 10.0.0.3')
   if g:
    await tab.fill('#host','node.invalid')
    await tab.fill('#local','10.0.0.1')
    await tab.fill('#witness','10.0.0.2')
   await tab.click('#lang')
   assert await tab.evaluate('document.documentElement.scrollWidth<=innerWidth')
   async with tab.expect_download(timeout=4000) as dl:
    await tab.click('#save')
   path=base/'roles.json'
   await (await dl.value).save_as(path)
   out=run('./Prepare - Préparer','--check')
   print(out.stdout,out.stderr,flush=True)
   assert out.returncode==0
   obj=json.loads(out.stdout)
   assert not obj['active'] and (obj['relay']!='off')==r and (obj['gateway']!='off')==g
   bad=json.loads(path.read_text())
   bad['activate']=True
   path.write_text(json.dumps(bad))
   assert run('./Prepare - Préparer','--check').returncode!=0
   del bad['activate']
   if r: bad['relay']['address']='0.0.0.0'
   else: bad['gateway']['witnesses']=['127.0.0.1']
   path.write_text(json.dumps(bad))
   assert run('./Prepare - Préparer','--check').returncode!=0
   path.unlink()
   (base/'Prepared.html').unlink()
  await browser.close()
asyncio.run(main())
