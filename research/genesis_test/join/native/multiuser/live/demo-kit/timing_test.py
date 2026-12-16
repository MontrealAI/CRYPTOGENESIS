"""Private loopback comparison only. Never reload a qualification guest."""
from playwright.async_api import async_playwright
import asyncio,sys
from observe_join import observe
async def main():
    async with async_playwright() as d:
        b=await d.chromium.launch(executable_path=sys.argv[1],args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            for i in range(2):
                page=await b.new_page()
                url='https://localhost:8765/?en'
                if i==0:
                    for j in range(5):
                        if await observe(page,(lambda:page.goto(url)) if j==0 else page.reload,1.5,'short-wait'):
                            break
                    await page.context.close()
                    continue
                if not await observe(page,lambda:page.goto(url)):
                    raise RuntimeError('Join not ready after one navigation')
                await page.context.close()
        finally:
            await b.close()
asyncio.run(main())
