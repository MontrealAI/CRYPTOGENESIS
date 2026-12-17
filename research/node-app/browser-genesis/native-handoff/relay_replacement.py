"""Loopback-only WSS route loss and substitution; no signer or ledger APIs."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from round_transport import mesh, browser_decision


async def interrupt(peers, tls):
    """Two browsers exchange live round bytes; cut the route below quorum."""
    origin = urlsplit(peers[0].page.url)
    script = Path(__file__).with_name("round.js").read_text()
    active = []
    failure = []
    async with asyncio.timeout(45):
        async with mesh(f"{origin.scheme}://{origin.netloc}", tls=tls, observed=True) as (urls, saw):
            # All four sockets establish, only two workers emit consented round messages.
            await asyncio.gather(*(p.page.evaluate(script, u) for p, u in zip(peers, urls, strict=True)))
            active = [asyncio.create_task(p.page.evaluate("() => window.runRound()")) for p in peers[:2]]
            await saw.wait()
            if any(task.done() for task in active):
                raise RuntimeError("unexpected result before relay cutoff")
        # The entire original TLS relay has now closed, before any certificate.
        failed = await asyncio.gather(*active, return_exceptions=True)
        failure = [f for f in failed if isinstance(f, Exception) and "TEST link lost" in str(f)]
        if len(failure) != 2:
            raise RuntimeError("the two active browser workers must report lost WSS")
        await asyncio.gather(*(p.page.evaluate("() => window.stopRound()") for p in peers))
    return len(failure)


async def replacement(peers, original, substitute):
    lost = await interrupt(peers, original)
    return lost
