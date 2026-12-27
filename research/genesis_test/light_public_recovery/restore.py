"""Cross-runner recovery of disposable public LIGHT proofs. No operational inputs."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parent/"browser_visitor_service"/"renewal_review"
sys.path.insert(0, str(REVIEW))
from renewal_receiver import encode, exact, cid, rebuild, require, verify, guard, PARTS
from check_renewed_cold import ARCHIVE, replay

SCHEMA = "light-public-host-recovery-test/1"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def boot():
    # Compare kernel boot identities without printing the underlying values.
    return digest(Path("/proc/sys/kernel/random/boot_id").read_bytes())


def run_id():
    return [os.environ[k] for k in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")]


def control(record, expected, ext, stop):
    old = json.loads(record["source"]["checkpoints"][-1])
    prev = old["statement"]
    current = dict(expected["floor"], height=prev["height"], tip=prev["block_id"], head=digest(encode(old)))
    return dict(current=current, floor=expected["floor"], parent=ext["old"], stop=stop,
                checkpoint=digest(expected_checkpoint(record)), ack=digest(record["frames"][0].encode()))


def unpack(record):
    header, *parts = record["frames"]
    top = exact(header.encode())
    entry, = top["feed"]["entries"]
    by_cid = dict(zip(top["objects"], parts, strict=True))
    chunk = exact(by_cid[entry["cid"]].encode())
    return entry, by_cid, chunk


def expected_checkpoint(record):
    _, objects, item = unpack(record)
    return objects[item["checkpoints"]].encode()


def reconstruct(bundle):
    previous = None
    expected = bundle["expected"]
    require(len(bundle["records"]) == len(bundle["controls"]) == len(expected["extensions"]) == 2, "count")
    for height, (record, pins, ext) in enumerate(zip(bundle["records"], bundle["controls"],
                                                     expected["extensions"], strict=True), 6):
        original = record["source"]
        require(set(original) == {"profile", *PARTS} and len(original["seals"]) == height, "history shape")
        require(pins == control(record, expected, ext, bundle["stop"]), "control")
        if previous is not None:
            require(previous["profile"] == original["profile"] and
                    all(previous[k] == original[k][:-1] for k in PARTS), "changed ancestor")
        verify(pins, record)
        entry, parts, chunk = unpack(record)
        previous = dict(original)
        for k in ("receipts", "checkpoints"):
            previous[k] = original[k][:-1]+[parts[chunk[k]]]
        require(entry["cid"] == ext["new"] == rebuild(previous)[0], "new commitment")
    require(digest(encode(previous)) == bundle["result"], "published commitment")
    return previous


def produce(build, dest):
    # Use the existing producer. Its signing process must exit before export.
    cutoff = int(time.time()) + 600
    env = {k:os.environ[k] for k in ("PATH", "FIXTURE_RUNTIME", "CRYPTOGENESIS_BUNDLED_LIBCRYPTO")}
    output = subprocess.run([sys.executable, "-ISB", str(REVIEW/"check_renewed_cold.py"),
                             "--produce", str(build)], env=env, check=True, stdout=subprocess.PIPE,
                            timeout=240, stdin=subprocess.DEVNULL)
    expected = json.loads(output.stdout)
    records, controls = [], []
    for ext in expected["extensions"]:
        require(re.fullmatch("b[a-z2-7]{58}", ext["old"]), "CID")
        record = exact((Path("public-renewals")/(ext["old"]+".public")).read_bytes())
        records.append(record)
        controls.append(control(record, expected, ext, cutoff))
    # Only the two public publication records and explicit commitments leave.
    # Never copy the source directory, wallets, browser profile or signing state.
    published = json.loads(ARCHIVE.read_bytes())
    bundle = dict(schema=SCHEMA, source=boot(), run=run_id(), stop=cutoff, expected=expected,
                  records=records, controls=controls, result=digest(encode(published)))
    require(reconstruct(bundle) == published, "source reconstruction")
    import lab_ledger as f
    replay(f, expected)
    raw = encode(bundle)
    require(len(raw) < 16 << 20, "size")
    with dest.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print("commitment="+digest(raw), file=out)
    print("PASS publisher exited, H6 and H7 public records verified", digest(raw))


def public_api(payload, stop):
    objects = {}
    def add(raw):
        link = cid(raw)
        objects[link] = raw
        return link
    profile = add(payload["profile"].encode())
    previous = None
    for i in range(7):
        item = dict(schema="node-native-chunk-1", height=i+1, profile=profile, previous=previous)
        for k in PARTS:
            item[k] = add(payload[k][i].encode())
        previous = add(encode(item))
    import lab_ledger as f
    tx, = json.loads(payload["seals"][-1])["native_block"]["body"]["transactions"]
    cp = json.loads(payload["checkpoints"][-1])["statement"]
    entry = dict(chain=cp["chain_id"], tip=cp["block_id"], height=7,
                 cid=previous, ids=[f.port.transaction_id(tx)])
    feed = encode(dict(schema="node-native-feed-2", entries=[entry]))
    room = "c"*64
    seen = set()
    def handle(method, path, **unused):
        data = None
        if method == "GET" and time.time() < stop and not closed[0]:
            if path == "/feed/"+room:
                data = feed
            else:
                match = re.fullmatch(r"/ipfs/(b[a-z2-7]{58})\?format=raw",path)
                if match:
                    data = objects.get(match[1])
                    if data:
                        seen.add(match[1])
        mime = "application/json" if data == feed else "application/octet-stream"
        return (200, {"Cache-Control":"no-store","Content-Type":mime}, data) if data else (503, {}, b"")
    closed = [False]
    api = SimpleNamespace(room=room,handle=handle,host="fixture.invalid")
    return SimpleNamespace(api=api, publisher=SimpleNamespace(ready=False)), seen, objects, closed


def browsers(payload, bundle, build, site):
    from playwright.sync_api import sync_playwright
    from browser_restart_lab import files, pins, serve, tls, browser
    assets = files(build,site)
    channel, seen, objects, closed = public_api(payload,bundle["stop"])
    assets["profile.json"] = encode(dict(pins(dict(payload=payload)),room=channel.api.room))
    earlier, _, latest = bundle["expected"]["ids"]
    for lang in ("en","fr"):
        assets[lang+".html"] = (f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
            '<main></main><script type="module" src="lab.mjs"></script></html>').encode()
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        server = serve(assets,tls(home),channel,None)
        origin = "https://127.0.0.1:"+str(server.server_port)
        try:
            with sync_playwright() as driver:
                for lang, found, verified in [("en","Verified through block ","Verified on this device at block "),
                                             ("fr","Historique vérifié jusqu’au bloc ","Paiement vérifié sur cet appareil au bloc ")]:
                    profile = home/lang
                    profile.mkdir(mode=0o700)
                    # Both browsers use the server's ephemeral trust database,
                    # but have separate, new user profiles.
                    import shutil
                    for name in (".pki",".local"):
                        shutil.copytree(home/name,profile/name,dirs_exist_ok=True)
                    seen.clear()
                    ctx = browser(driver,profile)
                    try:
                        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
                        page, = ctx.pages
                        resp = page.goto(origin+"/"+lang+".html")
                        require(resp.ok and resp.security_details()["issuer"] == "Ephemeral TEST CA"
                                and page.evaluate("isSecureContext"), "TLS")
                        def action(index):
                            page.locator("button").nth(index).click()
                            page.wait_for_function("() => !document.querySelector('button').disabled",timeout=300000)
                            return page.get_by_role("status").text_content()
                        require(action(0) == found+"7", "discovery")
                        require(action(1) == found+"7", "watch")
                        for i, txid in ((3,earlier),(4,latest)):
                            page.locator("input").nth(i).fill(txid)
                        require(action(7) == verified+"7", "receipt status")
                        body = page.locator("body").inner_text()
                        require(all(verified+str(n) in body and tx in body for n,tx in ((5,earlier),(7,latest))),
                                "receipt display")
                        require(not server.audit and seen == set(objects), "complete public replay")
                        print("PASS",lang,"fresh profile, TLS, all",len(seen),"public objects, H5/H7 receipts")
                    finally:
                        ctx.close()
            closed[0] = True
            require(channel.api.handle("GET","/feed/"+channel.api.room)[0] == 503, "STOP")
        finally:
            server.shutdown()
            server.server_close()


def restore(build, src, site):
    require(not ARCHIVE.exists() and not Path("public-renewals").exists(), "not clean")
    require(src.is_file() and not src.is_symlink() and src.stat().st_size < 16 << 20, "input")
    raw = src.read_bytes()
    require(digest(raw) == os.environ["EXPECTED"], "handoff")
    bundle = exact(raw)
    require(bundle["run"] == run_id() and bundle["schema"] == SCHEMA and bundle["source"] != boot(), "host")
    print("PASS distinct boot, same workflow revision and attempt, matched public handoff", digest(raw))
    guard(bundle)
    payload = reconstruct(bundle)
    import lab_ledger as f
    with ARCHIVE.open("xb") as out:
        out.write(encode(payload))
    replay(f,bundle["expected"])
    print("PASS fresh native replay, 10000 TEST, exact state, renewed H5/H6/H7 receipts, 9 TEST visitor")
    browsers(payload,bundle,build,site)
    guard(bundle)
    print("PASS observer closed before original cutoff, no signer or submission")


if __name__ == "__main__":
    os.umask(0o077)
    require(__debug__ and len(sys.argv)==4 and sys.argv[1] in {"produce","restore"}, "usage")
    build, path = map(lambda s: Path(s).absolute(), sys.argv[2:])
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        if sys.argv[1] == "produce":
            produce(build,path)
        else:
            restore(build,path,Path(os.environ["FIXTURE_RUNTIME"]).parent)
