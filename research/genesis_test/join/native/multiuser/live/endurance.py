"""Disconnected TEST workload. No relay, standing pointer, outside signer or WATCHING file."""
import asyncio
import json
import sys
from pathlib import Path

from exercise import browser, cid, raw, sha, PILOT, SHOW

# Distinct amounts and order. Guest traffic does not count as a scripted action.
LOAD = [
    "grant", "0 recipient 31", "1 bob 6", "grant", "2 alice 8",
    "0 bob 17", "3 alice 5", "2 recipient 9",
    "job_commission", "job_submit", "replace", "commerce",
    "job_review", "job_accept", "job_settle", "growth",
    "0 alice 28", "1 bob 13", "2 alice 2", "1 recipient 4",
    "0 recipient 15", "3 bob 1",
]


async def run(kit, out, *, minimum=False):
    if not __debug__ or LOAD in (PILOT, SHOW):
        raise RuntimeError("Use the distinct preflight with checks enabled")
    out.mkdir(mode=0o700)
    objects = out / "blocks"
    objects.mkdir()
    entries = []
    async with browser(kit) as page:
        ev = page.evaluate
        # Leave C outside the voting round for one post-replacement block.
        # All four must still validate and install the certificate.
        if minimum:
            await ev("""() => {
                const previous = block
                block = tx => previous(tx, tx.body.payload.amount === 31)
                execute = async tx => {
                    const record = await block(tx)
                    root = record.cid
                    return record
                }
            }""")
        else:
            await ev("""() => {
            // Remove the old context before allocating E. The remaining
            // three seats must certify replacement on the previous roster.
            const normalPrepare = prepare
            prepare = async step => {
                if (step === 'replace') {
                    await active.pop().close()
                }
                return normalPrepare(step)
            }
            // Send only the inputs consumed by Seat.bind (all native seals).
            // Preserve the replacement certificate before booting its successor.
            execute = async tx => {
                const record = await block(tx)
                root = record.cid
                return record
            }
            const normal = block
            block = async (tx) => {
                const review = tx.body.payload.action === 'job_review'
                if (!review) return normal(tx, tx.body.payload.amount === 31)
                const [absent] = active.splice(2, 1)
                await absent('start',tx)
                const result = await normal(tx)
                const tip = await absent('finish',doc.seals.at(-1))
                need(tip === states.at(-1).tip)
                active.splice(2, 0, absent)
                return result
            }
        }""")
        retry = None
        for h, step in enumerate(["compute", *LOAD], 1):
            if minimum and h == 5:
                await ev('async () => { await active.pop().close() }')
            item = await ev("prepare", step)
            identity = sha(raw(item))
            record = await asyncio.wait_for(ev("execute", item), 120)
            for key, value in record.pop("blocks").items():
                assert cid(value.encode()) == key
                (objects / key).write_bytes(value.encode())
            assert record["height"] == h and record["ids"] == [identity]
            record["track"] = "load" if h > 1 else "bootstrap"
            entries.append(record)
            (out / "entries.json").write_bytes(raw(entries))
            if step == "replace":
                await ev("""async () => {
                    const {genesis, seals} = doc
                    await validators[4]('bind', {genesis, seals})
                    active.push(validators[4])
                }""")
                if minimum:
                    await ev('async () => { await active.splice(2,1)[0].close() }')
            if minimum and h >= 5:
                await ev("""async () => {
                    const tips = await call(active,'ping_seat')
                    need(tips.length===3 && tips.every(t=>t===states.at(-1).tip))
                }""")
            else:
                assert await ev("ping()") == 4
            print(h, step, identity, flush=True)
            if step == "1 bob 6":
                before = await ev("gov('status')")
                refusal = await ev("x=>gov('reject',x)", item)
                assert before == await ev("gov('status')")
                retry = dict(id=identity, found=record, queueDuplicates=await ev("retryVotes"),
                             refused=refusal, sameTip=before["tip"])
                (out / "retry.json").write_bytes(raw(retry))
        assert retry and retry["queueDuplicates"] == 4 and retry["refused"][0] == "LedgerError"


if __name__ == "__main__":
    import argparse
    args = argparse.ArgumentParser()
    args.add_argument('kit', type=Path)
    args.add_argument('out', type=Path)
    args.add_argument('--minimum', action='store_true')
    asyncio.run(run(**vars(args.parse_args())))
