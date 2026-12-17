"""Run with Python 3.11+, websockets 16 and Node 24. Synthetic transport only."""
import asyncio
from pathlib import Path
from round_transport import mesh

CLIENT = """
const install = eval('(' + require('fs').readFileSync('round.js','utf8') + ')')
const seats = process.argv.slice(1).map((url, i) => ({
  seen: new Set(), sent:false,
  probe: async (op, batch) => {
    if (op !== 'step') throw Error(op)
    if (!seats[i].sent && (seats[i].sent = true)) return {frame: {i, body: 'Ω'.repeat(8192)}, own:true}
    for (const msg of batch) {
      if (seats[i].seen.has(msg.i) || msg.i === i || msg.body !== 'Ω'.repeat(8192)) throw Error('bad delivery')
      seats[i].seen.add(msg.i)
    }
    return seats[i].seen.size === 3 ? {seal:'synthetic'} : {own:true}
  }
}))
async function test(){
  for (const [i, seat] of seats.entries()){
    global.window = seat
    await install(process.argv[1+i])
  }
  // Each pump needs a separate browser global.
  const results = await Promise.all(seats.map(s=>s.runRound()))
  if (results.some(r=>r.received !== 3)) throw Error(JSON.stringify(results))
  await Promise.all(seats.map(s=>s.stopRound()))
  console.log('4 seats, 12 exact deliveries')
}
test().catch(e=>{console.error(e);process.exit(1)})
"""


async def test():
    import logging
    logging.getLogger("websockets.server").setLevel(logging.CRITICAL)
    from websockets.asyncio.client import connect
    from websockets.exceptions import InvalidStatus, ConnectionClosedError
    async with mesh(None) as urls:
        try:
            async with connect(urls[0], origin='https://wrong.invalid'):
                raise AssertionError('unexpected origin accepted')
        except InvalidStatus:
            pass
        proc = await asyncio.create_subprocess_exec(
            "node", "-e", CLIENT, *urls, cwd=Path(__file__).parent)
        try:
            assert await asyncio.wait_for(proc.wait(), 30) == 0
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        async with connect(urls[0]) as ws:
            try:
                await ws.recv()
                raise AssertionError('slot reused')
            except ConnectionClosedError:
                assert ws.close_code == 1008


if __name__ == "__main__":
    asyncio.run(test())
