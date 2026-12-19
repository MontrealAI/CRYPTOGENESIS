"""Private native process control. No browser or installed state."""
import asyncio
from pathlib import Path
import sys
from native_handoff import Node, NATIVE_SEATS, _directory, require, vector

root = Path.cwd()
sys.path[:0] = [str(root), str(root / "research/genesis_test/join/native/web")]
import port


async def control():
    # Substitute the four fixture labels before the disposable genesis only.
    port.SEATS = list(NATIVE_SEATS)
    async with _directory() as folder:
        workers = []
        try:
            for name in NATIVE_SEATS:
                workers.append(await Node.open(root, folder, name))
            keys = await asyncio.gather(*(w.call("enroll", name)
                for w, name in zip(workers, NATIVE_SEATS, strict=True)))
            wallet = port.LabWallet(dict(zip(NATIVE_SEATS, keys, strict=True)))
            history = wallet.profile()
            await vector(workers, "bind", history)
            item = wallet.pay("alice", "bob", 2)
            for p in workers[2:]:
                await p.close()
            pair = workers[:2]
            admitted = await vector(pair, "start", item)
            frames = ["", ""]
            for _ in range(4):
                await asyncio.sleep(.4)
                progress = await asyncio.gather(*(worker.call("step",
                    [frames[1-i]] if frames[1-i] else []) for i, worker in enumerate(pair)))
                require(all(not r["seal"] and not r["decided"] for r in progress),
                        "decision below quorum")
                frames = [r["frame"] for r in progress]
            await asyncio.gather(*(p.close() for p in pair))
            require(all(w.proc.returncode == 0 for w in workers), "unclean exit")
            print("PAUSED", flush=True)
            for name in NATIVE_SEATS:
                workers.append(await Node.open(root, folder, name, restart=True))
            peers = workers[4:]
            await asyncio.gather(*(p.call("resume", name, history["genesis"], [], wallet.current.tip)
                for p, name in zip(peers, NATIVE_SEATS, strict=True)))
            queues = await vector(peers, "pending")
            require(queues == [[item], [item], [], []], "queue mismatch")
            retries = await vector(peers, "start", queues[0][0])
            require([r["duplicate"] for r in retries] == [True, True, False, False] and
                    len({r["id"] for r in admitted + retries}) == 1, "duplicate mismatch")
            frames = [""] * 4
            for _ in range(60):
                await asyncio.sleep(.45)
                results = await asyncio.gather(*(p.call("step", [v for j, v in enumerate(frames)
                    if i != j and v]) for i, p in enumerate(peers)))
                frames = [r["frame"] for r in results]
                seal = next((r["seal"] for r in results if r["seal"]), None)
                if seal:
                    tips = await vector(peers, "finish", seal)
                    advanced = port.verify_certified(wallet.current, seal)
                    require(tips == [advanced.tip]*4 and advanced.height == 1 and
                            seal["native_block"]["body"]["transactions"] == [item] and
                            await vector(peers, "pending") == [[], [], [], []], "commit mismatch")
                    print("PASS", advanced.chain_id, advanced.tip, retries[0]["id"], flush=True)
                    return
            raise TimeoutError("no native settlement")
        finally:
            await asyncio.gather(*(p.close() for p in workers))


if __name__ == "__main__":
    asyncio.run(control())
