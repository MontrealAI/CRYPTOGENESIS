"""Local TEST only: native browser validators -> four newly enrolled native peers.

Only public transaction/consensus frames and certified history cross the test
driver. It neither signs nor provides an externally reachable endpoint.
"""
import argparse
import asyncio
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

SOURCE = Path.cwd()
BROWSER_SEATS = tuple(f"seat-{x}" for x in "abcd")
NATIVE_SEATS = tuple(f"node-{x}" for x in "abcd")


def cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("--receipt", type=Path, required=True)
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--browser", default=os.getenv("CHROMIUM"))
    return ap.parse_args()


def native_worker():
    from port import Seat, policy

    peer = None
    for line in sys.stdin:
        try:
            op, *args = json.loads(line)
            if op == "enroll" and peer is None and args[0] in NATIVE_SEATS:
                peer = Seat(*args)
                result = policy(peer.keys)
            elif peer is not None and op in ("prove", "bind", "start", "step", "finish"):
                result = getattr(peer, op)(*args)
            else:
                raise ValueError("unexpected operation")
            print(json.dumps({"result": result}, separators=(",", ":")), flush=True)
        except Exception as exc:
            print(json.dumps({"error": str(exc)}), flush=True)
            raise SystemExit(1) from exc


class Static(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def serve(web):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
        functools.partial(Static, directory=str(web)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/operators.html"


class Browser:
    def __init__(self, owner, page):
        self.owner = owner
        self.page = page

    @classmethod
    async def open(cls, browser, url):
        owner = await browser.new_context()
        page = await owner.new_page()
        await page.goto(url)
        await page.evaluate("() => {window.probe = role()}")
        return cls(owner, page)

    async def call(self, *args):
        return await self.page.evaluate("a => window.probe(...a)", args)

    async def close(self):
        if not self.page.is_closed():
            await self.owner.close()


class Node:
    def __init__(self, proc):
        self.proc = proc

    @classmethod
    async def open(cls, base, folder, name):
        path = folder / name
        path.mkdir(mode=0o700)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(
            [str(base), str(base / "research/genesis_test/join/native/web")]))
        proc = await asyncio.create_subprocess_exec(sys.executable, "-B",
            str(Path(__file__).resolve()), "--native-worker", cwd=path, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            limit=16 * 1024 * 1024)
        return cls(proc)

    async def call(self, *args):
        self.proc.stdin.write(json.dumps(args, separators=(",", ":")).encode() + b"\n")
        await self.proc.stdin.drain()
        reply = await asyncio.wait_for(self.proc.stdout.readline(), timeout=90)
        if not reply:
            raise RuntimeError("native seat stopped")
        value = json.loads(reply)
        if "error" in value:
            raise RuntimeError(value["error"])
        return value["result"]

    async def close(self):
        if self.proc.returncode is None:
            self.proc.stdin.close()
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=5)
            except TimeoutError:
                self.proc.terminate()
                await self.proc.wait()


async def vector(peers, op, *args):
    return await asyncio.gather(*(p.call(op, *args) for p in peers))


def require(condition, error):
    if not condition:
        raise RuntimeError(error)


async def trial(opts):
    from playwright.async_api import async_playwright

    source = opts.source.resolve(strict=True)
    web = source / "research/genesis_test/join/native/web"
    require((web / "py/pyodide.asm.wasm").is_file(), "build the pinned browser runtime first")
    if opts.receipt.exists():
        raise FileExistsError(opts.receipt)
    original, original_url = serve(web)
    browser_roles, nodes = [], []
    replacement = None
    try:
        async with async_playwright() as pw, _directory() as folder:
            first = await pw.chromium.launch(executable_path=opts.browser, args=[
                "--disable-gpu", "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding"])
            for _ in range(5):
                browser_roles.append(await Browser.open(first, original_url))
            wallet = browser_roles[-1]
            active = dict(zip(BROWSER_SEATS, browser_roles[:4], strict=True))
            policies = await asyncio.gather(*(p.call("seat", name) for name, p in active.items()))
            history = await wallet.call("genesis", dict(zip(active, policies, strict=True)))
            original_chain = history["chain"]
            bound = await vector(list(active.values()), "bind", history)
            require(set(bound) == {original_chain}, "genesis mismatch")
            metrics = []

            async def finalize(item, phase):
                peers = list(active.values())
                admissions = await vector(peers, "start", item)
                require(len({a["id"] for a in admissions}) == 1, "intent mismatch")
                frames = [""] * len(peers)
                await asyncio.sleep(.75)
                for _ in range(160):
                    results = await asyncio.gather(*(peer.call("step", [
                        wire for j, wire in enumerate(frames) if wire and j != i
                    ]) for i, peer in enumerate(peers)))
                    seals = [r["seal"] for r in results if r["seal"]]
                    if seals:
                        seal = seals[0]
                        tips = await vector(peers, "finish", seal)
                        checkpoint = await wallet.call("advance", seal)
                        tip = checkpoint["statement"]["block_id"]
                        require(set(tips) == {tip}, "certified tip mismatch")
                        require(len(seal["native_block"]["certificate"]) >= 3, "under quorum")
                        history["seals"].append(seal)
                        history["checkpoints"].append(checkpoint)
                        metrics.append(dict(phase=phase, height=len(history["seals"]),
                            certificate=sorted(seal["native_block"]["certificate"]),
                            active=list(active), admission_id=admissions[0]["id"]))
                        require(seal["native_block"]["body"]["transactions"] == [item],
                            "certified envelope differs from the submitted intent")
                        print(json.dumps(metrics[-1]), flush=True)
                        return
                    frames = [r["frame"] for r in results]
                    await asyncio.sleep(.12 if any(r["own"] for r in results) else .6)
                raise TimeoutError("no native decision")

            await finalize(await wallet.call("pay", "alice", "bob", 7), "all-browser")
            require(not nodes and set(metrics[0]["certificate"]) <= set(BROWSER_SEATS),
                "native signer present in browser phase")

            for outgoing, incoming in zip(BROWSER_SEATS, NATIVE_SEATS, strict=True):
                successor = await Node.open(source, folder, incoming)
                nodes.append(successor)
                policy = await successor.call("enroll", incoming)
                tx = await wallet.call("motion", incoming, outgoing, policy)
                proof = await successor.call("prove", tx)
                await finalize(await wallet.call("approve", tx, proof), "governed-replacement")
                retired = active.pop(outgoing)
                await retired.close()
                require(retired.page.is_closed(), "retired browser not closed")
                require(await successor.call("bind", history) == original_chain, "successor chain mismatch")
                active[incoming] = successor
            require(set(active) == set(NATIVE_SEATS) and
                all(role.page.is_closed() for role in browser_roles[:-1]), "validator cutover incomplete")
            await finalize(await wallet.call("pay", "bob", "alice", 5), "all-native")
            require(set(metrics[-1]["certificate"]) <= set(NATIVE_SEATS), "retired seat certified")
            await first.close()
            original.shutdown()
            original.server_close()

            replacement, next_url = serve(web)
            verifier_browser = await pw.chromium.launch(executable_path=opts.browser)
            verifier = await Browser.open(verifier_browser, next_url)
            verified = await verifier.call("replay", history)
            await verifier_browser.close()

            require(verified["chain"] == original_chain and len(verified["rows"]) == 6,
                "replayed history mismatch")
            require(len(verified["refusals"]) >= 10, "missing native negative controls")
            end = verified["rows"][-1]
            require(end["accounts"]["alice"] == [89, 1] and end["accounts"]["bob"] == [93, 1]
                and end["accounts"]["fees"] == [18, 0]
                and sum(v[0] for v in end["accounts"].values()) == 10_000, "accounting mismatch")
            require(end["validators"] == sorted(NATIVE_SEATS), "unexpected final roster")
            for m, row in zip(metrics, verified["rows"], strict=True):
                require(len(row["ids"]) == 1, "unexpected native transaction count")
                m["transaction"] = row["ids"][0]
            payload = json.dumps({"history": history, "observations": metrics,
                "replayed": verified, "scope": "private-single-host-driver-transport",
                "browser": first.version}, sort_keys=True, separators=(",", ":")).encode()
            with opts.receipt.open("xb") as f:
                f.write(payload)
            print("PASS", original_chain, verified["tip"], hashlib.sha256(payload).hexdigest(), flush=True)
    finally:
        await asyncio.gather(*(peer.close() for peer in nodes), return_exceptions=True)
        original.shutdown()
        original.server_close()
        if replacement:
            replacement.shutdown()
            replacement.server_close()


class _directory:
    async def __aenter__(self):
        self.directory = tempfile.TemporaryDirectory(prefix="sovereign-browser-genesis-")
        return Path(self.directory.name)

    async def __aexit__(self, *_):
        self.directory.cleanup()


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-worker"]:
        native_worker()
    else:
        asyncio.run(trial(cli()))
