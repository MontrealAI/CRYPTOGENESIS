"""Loopback TEST only. Public records go to a new output directory."""

import asyncio
import base64
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import ssl
import subprocess
import time
from contextlib import AsyncExitStack, closing

import port as p
import publisher
from access import access
from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from exercise import cid, raw
from playwright.async_api import async_playwright


def b64(b):
    return base64.b64encode(b).decode()


def publish(n, db, i):
    data = raw(
        dict(
            seal=n.doc["seals"][i],
            cp=n.doc["checkpoints"][i],
            receipt=n.doc["receipts"][i][0],
        )
    )
    assert len(data) <= 1048576
    item = n.doc["seals"][i]["native_block"]["body"]["transactions"][0]
    tid = p.transaction_id(item)
    with db:
        db.execute("insert into blocks values(?,?,?,?)", (i + 1, tid, cid(data), data))
    return cid(data)


def gateway(port, n, db, lock, log, directory, listeners, replica):
    app = web.Application(
        client_max_size=131072, middlewares=[access(port, "test", directory)]
    )
    turns = {}

    async def turn(r):
        now = time.monotonic()
        for k in list(turns):
            if turns[k] <= now:
                del turns[k]
        if len(turns) >= 8:
            raise web.HTTPServiceUnavailable()
        k = secrets.token_hex(24)
        turns[k] = now + 15
        return web.Response(text=k)

    async def feed(r):
        h, k = db.execute(
            "select height,cid from blocks order by height desc limit 1"
        ).fetchone()
        return web.json_response(dict(height=h, cid=k))

    async def obj(r):
        row = db.execute(
            "select body from blocks where cid=?", (r.match_info["key"],)
        ).fetchone()
        if not row:
            raise web.HTTPNotFound()
        return web.Response(body=row[0])

    async def submit(r):
        if turns.pop(r.headers["X-TEST-Turn"], 0) <= time.monotonic():
            raise web.HTTPForbidden()
        value = p.loads(await r.read())
        if lock.locked():
            raise web.HTTPServiceUnavailable()
        async with lock:
            lab = n.lab
            if shutil.disk_usage(".").free < 128 * 2**20:
                raise web.HTTPServiceUnavailable()
            if set(value) == {"tx", "proof"}:
                if (
                    "visitor" in lab.current.state["accounts"]
                    or lab.current.state["accounts"]["sponsor"]["balance"] < 114
                ):
                    raise web.HTTPConflict()
                item = lab.enroll(value["tx"], value["proof"])
            elif set(value) == {"item", "id"}:
                item = value["item"]
                if (
                    p.transaction_id(item) != value["id"]
                    or item["body"]["actor"] != "visitor"
                    or item["body"]["kind"] != "transfer"
                ):
                    raise web.HTTPForbidden()
            else:
                raise web.HTTPBadRequest()
            tid = p.transaction_id(item)
            if db.execute("select 1 from blocks where tid=?", (tid,)).fetchone():
                raise web.HTTPConflict()
            if db.execute("select count(*) from pending").fetchone()[0]:
                raise web.HTTPServiceUnavailable()
            p.certified_time.preview_at_head(lab.current, [item])
            with db:
                db.execute("insert into pending values(?)", (tid,))
            h = n.settle(item)
            key = publish(n, db, h - 1)
            with db:
                db.execute("delete from pending where tid=?", (tid,))
            if replica is not None:
                assert publish(n, replica, h - 1) == key
            log.append((port, h, tid))
            print("certified", port, h, tid, flush=True)
            if port == 8891 and h == 32:
                await listeners[port].stop()
                print("A listener closed before reply")
                r.transport.abort()
                await asyncio.sleep(0.1)
                raise asyncio.CancelledError()
            return web.json_response(dict(id=tid, cid=key))

    app.router.add_get("/ipfs/{key}", obj)
    app.router.add_get("/feed/test", feed)
    app.router.add_post("/turn/test", turn)
    app.router.add_post("/submit/test", submit)
    return app


async def trial(n, base, tmp, out):
    with (
        closing(sqlite3.connect(tmp / "survivor.db")) as db,
        closing(sqlite3.connect(tmp / "original.db")) as original,
    ):
        for store in (original, db):
            store.executescript(
                "create table blocks(height integer primary key,tid text unique,cid text unique,body blob);create table pending(tid text primary key);"
            )
        roots = [publish(n, db, i) for i in range(30)]
        assert roots == [publish(n, original, i) for i in range(30)]
        await exercise(n, base, tmp, db, roots, original, out)


async def exercise(n, base, tmp, db, roots, original, out):
    crt, key = tmp / "test.crt", tmp / "test.key"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:prime256v1",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=DNS:localhost",
            "-keyout",
            key,
            "-out",
            crt,
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt, key)
    cert = x509.load_pem_x509_certificate(crt.read_bytes())
    pin = b64(
        hashlib.sha256(
            cert.public_key().public_bytes(
                Encoding.DER, PublicFormat.SubjectPublicKeyInfo
            )
        ).digest()
    )
    peers = ["https://localhost:8891", "https://localhost:8892"]
    signer = Ed25519PrivateKey.generate()
    profile = {k: n.doc[k] for k in ["chain", "pin", "policy", "genesis"]}
    cfg = dict(
        start=dict(chain=n.doc["chain"]),
        profile=profile,
        seeds=peers,
        pub=b64(signer.public_key().public_bytes_raw()),
        roots=roots,
    )
    body = json.dumps(
        dict(
            chain=n.doc["chain"],
            version=1,
            exp=int(time.time() * 1000) + 540000,
            peers=peers,
        )
    )
    directory = raw(dict(body=body, sig=b64(signer.sign(body.encode()))))
    log = []
    lock = asyncio.Lock()
    async with AsyncExitStack() as stack:
        first = await stack.enter_async_context(AsyncExitStack())
        site = await stack.enter_async_context(AsyncExitStack())
        listeners = {}
        for port, s in [(8891, first), (8892, stack)]:
            runner = web.AppRunner(
                gateway(
                    port,
                    n,
                    original if port == 8891 else db,
                    lock,
                    log,
                    directory,
                    listeners,
                    db if port == 8891 else None,
                ),
                access_log=None,
                shutdown_timeout=1,
            )
            await runner.setup()
            s.push_async_callback(runner.cleanup)
            listeners[port] = web.TCPSite(runner, "127.0.0.1", port, ssl_context=ctx)
            await listeners[port].start()
        html = (
            "<meta charset=utf-8><title>TEST</title>Private TEST · Essai privé<script>const config="
            + json.dumps(cfg)
            + '</script><script src="/pq.js"></script><script src="/py/pyodide.js"></script><script src="/client.js"></script>'
        )
        app_id = publisher.stage(base, tmp / "source", html)
        shutil.copytree(tmp / "source", tmp / "copy")
        source = await publisher.start(site, 8873, tmp / "source", app_id, crt, key)
        survivor = await stack.enter_async_context(AsyncExitStack())
        await publisher.start(survivor, 8875, tmp / "copy", app_id, crt, key)
        pw = await stack.enter_async_context(async_playwright())
        browser = await pw.chromium.launch(
            executable_path=os.environ["CHROMIUM"],
            args=[
                "--ignore-certificate-errors-spki-list=" + pin,
                "--disable-background-networking",
                "--no-proxy-server",
            ],
        )
        stack.push_async_callback(browser.close)
        print("Chromium", browser.version)
        page = await browser.new_page(service_workers="block")
        page.on("pageerror", lambda e: print("JS", str(e)[:400]))
        await page.goto("https://localhost:8873/CRYPTOGENESIS/")
        await page.close()
        await site.aclose()
        assert source.returncode is not None
        shutil.rmtree(tmp / "source")
        print("publisher A removed; replica", app_id)
        page = await browser.new_page(service_workers="block")
        await page.goto("https://localhost:8875/CRYPTOGENESIS/")
        run = page.evaluate
        assert await run("init()") == peers
        await survivor.aclose()
        for i in range(30):
            row = await run(
                "async i=>call('checkblock(v)',await block(config.roots[i]))", i
            )
            assert (
                row["height"] == i + 1
                and row["tip"] == n.doc["checkpoints"][i]["statement"]["block_id"]
            )
            if i in (0, 11, 12, 29):
                print("browser verified", row)
        await run("commit(call('grant()'))")
        grant = await run("recover()")
        assert grant["balance"] == 100 and grant["height"] == 31
        print("browser grant", grant)
        errors = []
        page.on(
            "response",
            lambda r: (
                print("submit HTTP", r.url, r.status) if "/submit/" in r.url else None
            ),
        )
        page.on("requestfailed", lambda r: errors.append((r.url, r.failure)))
        lost = await run(
            """async()=>{try{await commit(call('pay(7)'));return null}catch(e){return [e.name,e.message,localStorage.pending]}}"""
        )
        print("lost ack observation", lost, errors)
        assert lost and lost[2] == log[1][2] and n.lab.current.height == 32
        failed = list(errors)
        await first.aclose()
        assert original.execute("select count(*) from pending").fetchone() == (0,)
        original.close()
        n.retire_process()
        assert db.execute("select count(*) from blocks").fetchone() == (32,)
        print("A stopped, no acknowledgement. B owns its own index.")
        a = await run("recover()")
        print("recovered on B", a)
        assert (
            a["base"] == peers[1]
            and a["height"] == 32
            and a["balance"] == 84
            and a["id"] == log[1][2]
        )
        assert await run("discover()") == peers
        assert (await run("tip()"))["height"] == 32
        print("next route", await run("selected[0]"))
        await run("commit(call('pay(5)'))")
        b = await run("recover()")
        print("B verified", b)
        assert b["height"] == 33 and b["balance"] == 70 and b["base"] == peers[1]
        assert await run(
            """async a=>call('verify_old(*v)',[await block(a.cid),a.id])""", a
        )
        assert await run(
            """async a=>{let o=await block(a.cid);o.receipt={};try{call('verify_old(*v)',[o,a.id]);return false}catch{return true}}""",
            a,
        )
        await run("commit(call('pay(1)'))")
        c = await run("recover()")
        print("B verified", c)
        assert c["height"] == 34 and c["balance"] == 60 and c["base"] == peers[1]
        assert [x[:2] for x in log] == [(8891, 31), (8891, 32), (8892, 33), (8892, 34)]
        assert db.execute("select count(*) from pending").fetchone() == (0,)
        assert db.execute("select count(distinct tid) from blocks").fetchone() == (34,)
        evidence = dict(profile=profile, rows=[grant, a, b, c], submits=log)
        (out / "result.json").write_bytes(raw(evidence))
        (out / "history.json").write_bytes(raw(n.doc))
        replay = p.replay(n.doc, False)
        assert replay["tip"] == c["tip"] and replay["rows"][-1]["accounts"][
            "visitor"
        ] == [60, 3]
        assert sum(a["id"] in r["ids"] for r in replay["rows"]) == 1
        print("submit failures", failed)
        assert any(url == peers[0] + "/submit/test" for url, err in failed)
        for seal in n.doc["seals"][32:]:
            voters = sorted(seal["native_block"]["certificate"])
            assert voters == ["seat-a", "seat-b", "seat-c"]
            print("surviving voters", voters)
        print("PASS cold native replay", replay["rows"][-1]["accounts"])
