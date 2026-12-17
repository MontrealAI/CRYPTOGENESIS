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
    import fcntl
    import stat
    from types import SimpleNamespace
    from port import Seat, c, policy, wallet, StandardNativeLedger, verify_certified

    # Disposable local test only. Never point these workers at a real NODE store.
    here = Path.cwd()
    if (here.stat().st_mode & 0o077) or not here.parent.name.startswith("sovereign-browser-genesis-"):
        raise ValueError("native worker needs a private disposable rehearsal directory")
    lock_fd = os.open("process.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    if not stat.S_ISREG(os.fstat(lock_fd).st_mode):
        raise ValueError("invalid process lock")
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({"error": "another worker owns the signing directory"}), flush=True)
        raise SystemExit(1) from None
    peer = None
    try:
        for line in sys.stdin:
            try:
                op, *args = json.loads(line)
                if op == "enroll" and peer is None and args[0] in NATIVE_SEATS:
                    peer = Seat(*args)
                    wallet.save_wallet(peer.path_base / "lab-wallet.json", peer.keys)
                    result = policy(peer.keys)
                elif op == "resume" and peer is None:
                    name, genesis, seals, expected = args
                    if name not in NATIVE_SEATS:
                        raise ValueError("unexpected restart role")
                    base = Path(name)
                    for required in (base, base / "local", base / "local/ledger.sqlite3", base / "pending.db"):
                        if required.is_symlink() or not required.exists():
                            raise ValueError("existing native state required")
                    keys = wallet.load_wallet(base / "lab-wallet.json", c)
                    # Replay the public certified floor before opening an active signer.
                    floor = StandardNativeLedger(genesis, c)
                    for seal in seals:
                        floor = verify_certified(floor, seal)
                    if floor.tip != expected or floor.state["validators"][name] != policy(keys):
                        raise ValueError("certified restart floor or role mismatch")
                    peer = Seat.__new__(Seat)
                    peer.identity, peer.path_base, peer.keys = name, base, keys
                    peer.server = SimpleNamespace(sealed={})
                    peer.genesis = genesis
                    peer.db = peer.store = peer.seal = None
                    peer._open()
                    if (peer.ledger.tip != expected or peer.ledger.chain_id != floor.chain_id
                            or peer.ledger.state_commitment() != floor.state_commitment()):
                        raise ValueError("native store disagrees with certified floor")
                    peer.store._check_signing_keys()
                    result = {"chain": floor.chain_id, "tip": expected, "height": floor.height}
                elif peer is not None and op == "pending":
                    result = peer.queue.pending()
                elif peer is not None and op in ("retry", "prove", "bind", "start", "step", "finish"):
                    result = getattr(peer, op)(*args)
                else:
                    raise ValueError("unexpected operation")
                print(json.dumps({"result": result}, separators=(",", ":")), flush=True)
            except Exception as exc:
                print(json.dumps({"error": str(exc)}), flush=True)
                raise SystemExit(1) from exc
    finally:
        if peer is not None:
            for resource in (getattr(peer, "db", None), getattr(peer, "queue", None), getattr(peer, "store", None)):
                if resource is not None:
                    resource.close()
        os.close(lock_fd)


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
    async def open(cls, base, folder, name, *, restart=False):
        path = folder / name
        if restart:
            require(path.is_dir() and not path.is_symlink(), "existing seat directory required")
        else:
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
                "--disable-gpu", "--js-flags=--optimize-for-size --no-wasm-tier-up", "--disable-background-timer-throttling",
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
            # A second process must not open or vote with a live seat's custody.
            duplicate = await Node.open(source, folder, NATIVE_SEATS[0], restart=True)
            nodes.append(duplicate)
            refusal = await asyncio.wait_for(duplicate.proc.stdout.readline(), timeout=15)
            require(json.loads(refusal) == {"error": "another worker owns the signing directory"},
                "duplicate signing store was not correctly refused")
            await duplicate.close()
            stopped = list(active.values())
            await asyncio.gather(*(p.close() for p in stopped))
            require(all(p.proc.returncode == 0 for p in stopped), "native process shutdown error")
            floor = history["checkpoints"][-1]["statement"]["block_id"]
            # Refuse a stale but well-formed certified prefix; do not roll back local state.
            stale_peer = await Node.open(source, folder, NATIVE_SEATS[0], restart=True)
            nodes.append(stale_peer)
            try:
                await stale_peer.call("resume", NATIVE_SEATS[0], history["genesis"],
                     history["seals"][:-1], history["checkpoints"][-2]["statement"]["block_id"])
            except RuntimeError as exc:
                require("native store disagrees" in str(exc), "unexpected stale-floor failure")
            else:
                raise RuntimeError("stale restart floor accepted")
            await stale_peer.close()
            active.clear()
            pending = await wallet.call("pay", "alice", "bob", 2)
            pair = []
            for name in NATIVE_SEATS[:2]:
                worker = await Node.open(source, folder, name, restart=True)
                nodes.append(worker)
                pair.append(worker)
                await worker.call("resume", name, history["genesis"], history["seals"], floor)
            admitted = await vector(pair, "start", pending)
            frames = ["", ""]
            for _ in range(4):
                await asyncio.sleep(.4)
                progress = await asyncio.gather(*(worker.call("step",
                    [frames[1-i]] if frames[1-i] else []) for i, worker in enumerate(pair)))
                require(all(not r["seal"] and not r["decided"] for r in progress),
                        "decision below quorum")
                frames = [r["frame"] for r in progress]
            await asyncio.gather(*(p.close() for p in pair))
            require(all(p.proc.returncode == 0 for p in pair), "unclean pending shutdown")
            for name in NATIVE_SEATS:
                new_proc = await Node.open(source, folder, name, restart=True)
                nodes.append(new_proc)
                active[name] = new_proc
            reopened = await asyncio.gather(*(p.call("resume", name, history["genesis"], history["seals"], floor)
                for name, p in active.items()))
            require(all(row == {"chain": original_chain, "tip": floor, "height": 6} for row in reopened),
                "restarted quorum did not restore the same native tip")
            print("RESTART PASS: four fresh native processes, existing authenticated stores", flush=True)
            peers = list(active.values())
            queues = await vector(peers, "pending")
            require(queues == [[pending], [pending], [], []], "pending recovery mismatch")
            recovered = queues[0][0]
            retries = await vector(peers[:2], "retry", recovered)
            require(all(r["duplicate"] and r["id"] == a["id"] and not a["duplicate"]
                for r, a in zip(retries, admitted, strict=True)), "pending retry mismatch")
            await finalize(recovered, "restarted-native")
            require(metrics[-1]["admission_id"] == retries[0]["id"] and
                    await vector(peers, "pending") == [[], [], [], []], "settlement mismatch")
            await first.close()
            original.shutdown()
            original.server_close()

            replacement, next_url = serve(web)
            verifier_browser = await pw.chromium.launch(executable_path=opts.browser)
            verifier = await Browser.open(verifier_browser, next_url)
            verified = await verifier.call("replay", history)
            await verifier_browser.close()

            require(verified["chain"] == original_chain and len(verified["rows"]) == 7,
                "replayed history mismatch")
            require(len(verified["refusals"]) >= 10, "missing native negative controls")
            end = verified["rows"][-1]
            require(end["accounts"]["alice"] == [78, 2] and end["accounts"]["bob"] == [95, 1]
                and end["accounts"]["fees"] == [27, 0]
                and sum(v[0] for v in end["accounts"].values()) == 10_000, "accounting mismatch")
            require(end["validators"] == sorted(NATIVE_SEATS), "unexpected final roster")
            for m, row in zip(metrics, verified["rows"], strict=True):
                require(len(row["ids"]) == 1, "unexpected native transaction count")
                m["transaction"] = row["ids"][0]
            payload = json.dumps({"history": history, "observations": metrics,
                "replayed": verified, "scope": "private-single-host-driver-transport",
                "restart": {"certified_floor": floor, "fresh_processes": len(reopened),
                    "pending_seats": 2, "recovered_admission": retries[0]["id"],
                    "duplicate_custody_refused": True, "stale_floor_refused": True},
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
