"""Disposable browser qualification only. Writes public TEST proofs to a fresh path."""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from exercise import browser, raw, sha, PILOT

async def run(kit, dest):
    dest.mkdir(mode=0o700)
    async with browser(kit) as page:
        for h,step in enumerate(['compute',*PILOT]+['0 recipient 1']*28,1):
            item=await page.evaluate('prepare',step)
            result=await page.evaluate('execute',item)
            if result['ids']!=[sha(raw(item))] or result['height']!=h:
                raise ValueError('Settlement mismatch')
            print(h,step,result['cid'],flush=True)
            if h in (1,8,12,13,32,33,40):
                data=await page.evaluate('JSON.stringify({doc,pins})')
                (dest/f'{h}.json').write_text(data)
if __name__=='__main__':
    asyncio.run(run(*map(Path,sys.argv[1:])))
