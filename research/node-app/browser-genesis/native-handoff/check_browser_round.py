"""Exercise round.js in four independent Chromium processes on one host.

No native keys, ledger or settlement. Synthetic traffic only.
"""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.async_api import async_playwright
from native_handoff import serve
from round_transport import mesh


PROBE = """i => {
  let sent = false
  const seen = new Set()
  window.probe = async (op, frames) => {
    if (op !== 'step') throw Error('unexpected operation')
    for (const f of frames) {
      if (![0,1,2,3].includes(f.id) || f.id === i || seen.has(f.id) ||
          f.body !== 'Ω'.repeat(8192)) throw Error('incorrect delivery')
      seen.add(f.id)
    }
    if (!sent) {
      sent = true
      return {own:true, frame:{id:i, body:'Ω'.repeat(8192)}}
    }
    return seen.size === 3 ? {seal:'synthetic'} : {own:true}
  }
}"""


async def run(url):
    script = Path(__file__).with_name("round.js").read_text()
    async with async_playwright() as pw, mesh(url.rsplit("/", 1)[0]) as endpoints:
        async def launch(i):
            browser = await pw.chromium.launch(executable_path=os.environ["CHROMIUM"])
            page = await browser.new_page()
            await page.goto(url)
            await page.evaluate(PROBE, i)
            await page.evaluate(script, endpoints[i])
            return browser, page

        async with asyncio.timeout(120):
            pairs = await asyncio.gather(*(launch(i) for i in range(4)))
            results = await asyncio.gather(*(p.evaluate("() => window.runRound()")
                                             for _, p in pairs))
            if any(r["seal"] != "synthetic" or r["received"] != 3 or r["replaced"] != 0
                   for r in results):
                raise ValueError("incorrect delivery count")
            await asyncio.gather(*(b.close() for b, _ in pairs))
            print("PASS", pairs[0][0].version, "4 Chromium processes, 12 synthetic deliveries")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        (Path(folder) / "operators.html").write_text("<!doctype html><title>TEST</title>")
        server, url = serve(folder)
        try:
            asyncio.run(run(url))
        finally:
            server.shutdown()
            server.server_close()
