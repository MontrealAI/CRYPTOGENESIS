"""Exercise one browser history before, across and after governed replacement."""
import argparse
import copy
import json
from pathlib import Path
import runpy
import subprocess
import time
from zipfile import ZipFile, ZIP_DEFLATED

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
helpers = runpy.run_path(str(HERE / "journey.py"))
click, visible, require = (helpers[n] for n in ("click", "visible", "require"))


def run(args):
    root = args.root.resolve()
    origin = f"https://127.0.0.1:{args.port}"
    site = f"https://127.0.0.1:{args.port+1}/CRYPTOGENESIS/test/"
    proc = None

    def start(pin=None):
        nonlocal proc
        cmd = [args.python, "-IB", HERE / "replace_peer.py", root, args.js, "--port", str(args.port),
               "--preview-port", str(args.port+1)]
        proc = subprocess.Popen(cmd + (["--pin", pin] if pin else ["--init"]), stdout=subprocess.PIPE, text=True)
        line = proc.stdout.readline().split()
        require(line and line[0] == "READY" and len(line) == 7 and (not pin or line[1] == pin), "startup")
        return line[1]

    def stop():
        if proc and proc.poll() is None:
            proc.terminate()
            require(proc.wait(60) == 0, "shutdown")

    def wait(name):
        limit = time.monotonic()+120
        while not (root / name).is_file():
            require(proc.poll() is None and time.monotonic()<limit, name)
            time.sleep(.25)

    try:
        pin = start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium)
            print("Chromium", browser.version, flush=True)

            def fresh(fr=False, tx=None):
                page = browser.new_page(ignore_https_errors=True, is_mobile=fr, has_touch=fr,
                    viewport={"width":390 if fr else 1360, "height":844})
                page.set_default_timeout(90000)
                page.goto(site + ("fr.html" if fr else "index.html") + ("#"+tx if tx else ""))
                page.wait_for_selector("#create:enabled")
                require(page.evaluate("document.body.scrollWidth<=innerWidth"), "horizontal overflow")
                return page

            alice, bob = fresh(), fresh(True)
            for user in (alice, bob):
                click(user, "create")
                click(user, "fund")
                visible(user, 100)
            a, b = (user.input_value("#address") for user in (alice, bob))
            code = bob.inner_text("#words")
            alice.fill("#to", b)
            alice.fill("#amount", "7")
            click(alice, "send")
            old = visible(alice, 84)
            get = lambda tx: alice.request.get(origin + "/proof/" + tx).json()
            before = get(old)
            require("validator-3" in before["certificate"] and "epoch 0" in alice.inner_text("#block"), "old duty")
            print("h4", old, "A=84 B=107", flush=True)
            (root / "replace").touch(exist_ok=False)
            wait("switched")
            print("h5 handover certified, incoming peer synced", flush=True)
            attempts = []

            def dropped(route):
                response = route.fetch()
                require(response.ok and response.json()["state"] == "queued", "not admitted")
                attempts.append((response.json()["id"], route.request.post_data_buffer))
                route.abort("failed")

            bob.route("**/send", dropped)
            bob.fill("#to", a)
            bob.fill("#amount", "3")
            click(bob, "send")
            require(bob.is_visible("#retry") and not bob.is_visible("#receipt"), "false finality")
            new, raw = attempts[0]
            wait("rejoined")
            after = get(new)
            require("validator-4" in after["certificate"] and "validator-3" not in after["certificate"], "new duty")
            print("h6", new, "ack lost, peers converged", flush=True)
            stop()
            start(pin)
            bob.unroute("**/send")

            def retry(route):
                require(raw == route.request.post_data_buffer, "changed request bytes")
                reply = route.fetch()
                require(reply.ok and reply.json()["id"] == new, "wrong retry")
                attempts.append((new, route.request.post_data_buffer))
                route.fulfill(response=reply)

            def recover(page, balance):
                page.click("#restore")
                page.fill("#secret", code)
                click(page, "recover")
                require(page.input_value("#address") == b, "wrong restored wallet")
                if balance:
                    require(page.inner_text("#balance") == f"{balance} TEST", "restored balance")

            bob.route("**/send", retry)
            bob.reload()
            recover(bob, None)
            click(bob, "retry")
            require(visible(bob, 95) == new and attempts == [(new,raw)]*2, "retry identity")
            require("Époque des validateurs 1" in bob.inner_text("#block"), "wrong epoch")
            click(alice, "refresh")
            require(alice.inner_text("#balance") == "87 TEST", "sender balance")
            print("Restart, recovery and byte-identical retry passed", flush=True)
            alice.fill("#to", b)
            alice.fill("#amount", "2")
            click(alice, "send")
            last = visible(alice, 76)
            reader = fresh(True)
            recover(reader, 97)
            require(get(old)==before and get(new)==after, "receipt changed")
            for fr, tx in ((True,old),(False,new),(True,last)):
                page = fresh(fr,tx)
                text = page.inner_text("#block")
                require(page.is_visible("#receipt") and tx in text and
                        "#5 validator-3 → validator-4" in text, "receipt verification")
                page.close()
            print("h7", last, "A=76 B=97, fresh EN/FR receipt checks passed", flush=True)
            refusals(reader, site, old, new, before, after)
            browser.close()
        stop()
        with ZipFile(args.output, "x", ZIP_DEFLATED) as z:
            for name in ("profile.json", "deployment.json", "history.jsonl", *(f"{h}.json" for h in range(1,8))):
                z.write(root/name, name)
            for label, data in (("before",before),("after",after)):
                z.writestr(label+".json",json.dumps(data,separators=(",",":")))
        print("PIN",pin,"BEFORE",old,"AFTER",new)
    finally:
        stop()


def refusals(page, site, old, new, before, after):
    for case in ("missing", "wrong-parent", "missing-governor", "missing-possession", "wrong-incoming",
                 "new-votes-early", "retired-vote", "genesis-only", "missing-head"):
        def corrupt(route):
            if case in ("missing", "missing-head"):
                route.fulfill(status=503, body="")
                return
            response = route.fetch()
            data = response.json()
            if case == "genesis-only":
                data["certificate"] = copy.deepcopy(before["certificate"])
            else:
                change = next(b for b in data if b["body"]["height"]==5)
                item = change["body"]["transactions"][0]
                if case == "wrong-parent":
                    change["body"]["parent_hash"] = change["body"]["chain_id"]
                elif case == "missing-governor":
                    item["approvals"].popitem()
                elif case == "missing-possession":
                    item["proof"] = {}
                elif case == "wrong-incoming":
                    item["body"]["payload"]["incoming"] = "validator-9"
                elif case == "new-votes-early":
                    change["certificate"] = after["certificate"]
                else:
                    next(b for b in data if b["body"]["height"]==6)["certificate"] = before["certificate"]
            route.fulfill(response=response,json=data)
        pattern = {"genesis-only":"**/proof/*", "missing-head":"**/head"}.get(case,"**/bodies/7/**")
        page.route(pattern,corrupt)
        page.goto("about:blank")
        page.goto(site+"index.html#"+(old if case=="missing" else new))
        page.wait_for_selector("#create:enabled")
        require(not page.is_visible("#receipt") and "Could not verify" in page.inner_text("#state"), case)
        page.unroute(pattern)
        print("REFUSED",case,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("python")
    parser.add_argument("js")
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--port",type=int,default=8643)
    parser.add_argument("--chromium")
    run(parser.parse_args())
