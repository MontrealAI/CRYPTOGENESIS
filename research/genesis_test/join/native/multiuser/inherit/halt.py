"""Signer continuity negative controls. Never bind a replacement to an old key."""
import asyncio, json, os, sys, tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from build import build

async def test(out,root):
    if build(root)!=json.loads((out/'build.json').read_bytes()):
        raise ValueError('build mismatch')
    app=web.Application()
    app.router.add_static('/',root)
    runner=web.AppRunner(app)
    await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    origin='http://127.0.0.1:'+str(runner.addresses[0][1])
    data=json.loads((out/'trial.json').read_bytes())['history']
    profile={k:v for k,v in data.items() if k not in ('seals','checkpoints','receipts')}
    profile.update(seals=[],checkpoints=[])
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        try:
            page=await browser.new_page()
            await page.goto(origin+'/lab.html')
            checks=await page.evaluate("""async profile=>{
              const f=role(),other=role()
              const refused=async (task,expected)=>{
                try{await task()}catch(e){
                  if(String(e).includes(expected))return true
                  throw e
                }
                throw Error('unexpected admission')
              }
              try{
                const pk=await f('seat','seat-a')
                need(canon(pk)!==canon(profile.genesis.validators['seat-a']))
                const duplicate=await refused(()=>other('seat','seat-a'),'Seat busy')
                const unauthorized=await refused(()=>f('bind',profile),'Key policy mismatch')
                const halted=await refused(()=>f('step',[]),'Worker stopped')
                return {duplicate,unauthorized,halted}
              }finally{f.close();other.close()}
            }""",profile)
            print(checks)
            (out/'halt.json').write_text(json.dumps(checks,indent=2)+'\n')
        finally:
            await browser.close()
            await runner.cleanup()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(test(Path(sys.argv[1]),Path(tmp)))
