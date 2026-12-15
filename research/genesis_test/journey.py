"""Run with Playwright in a separate development environment, Linux only."""
import argparse
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import signal
import subprocess
import time
from zipfile import ZipFile, ZIP_DEFLATED

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def click(page, button):
    page.locator("#" + button).click()
    page.locator("#refresh:enabled").wait_for(state="attached")


def visible(page, balance):
    require(page.is_visible("#receipt"), page.inner_text("#state"))
    require(page.inner_text("#balance") == f"{balance} TEST", "wrong balance")
    return page.locator("#share").get_attribute("href")[1:]


def run(args):
    root = args.root.resolve()
    command = [args.python, "-IB", HERE / "service.py", root, args.js, "--port", str(args.port)]
    origin = f"https://127.0.0.1:{args.port}"
    site = origin
    if args.preview_port:
        command.extend(["--preview-port", str(args.preview_port)])
        site = f"https://127.0.0.1:{args.preview_port}/CRYPTOGENESIS/test"
    proc = None

    def start(pin=None, fault=None):
        nonlocal proc
        launch = command if not fault else [args.python, "-IB", HERE / "catchup.py", fault, *command[3:]]
        proc = subprocess.Popen(launch + (["--pin", pin] if pin else ["--init"]),
                                stdout=subprocess.PIPE, text=True)
        line = proc.stdout.readline().split()
        require(line and line[0] == "READY", "service not ready")
        require(not pin or line[1] == pin, "pin changed")
        return line[1], list(map(int, line[3:]))

    def stop():
        if proc and proc.poll() is None:
            proc.terminate()
            require(proc.wait(45) == 0, "shutdown failed")

    try:
        pin, peers = start(fault="gap" if args.catchup else None)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.chromium)
            print("Chromium", browser.version, flush=True)

            def fresh(mobile=False, fragment="", shifted=False):
                page = browser.new_page(ignore_https_errors=True, is_mobile=mobile, has_touch=mobile,
                                        viewport={"width": 390 if mobile else 1360, "height": 844})
                if shifted:
                    page.clock.set_fixed_time(datetime.fromtimestamp(time.time() + 3710, timezone.utc))
                page.set_default_timeout(60000)
                page.goto(site + ("/fr.html" if mobile else "/index.html") + fragment)
                page.wait_for_selector("#create:enabled")
                require(page.evaluate("document.body.scrollWidth<=innerWidth"), "horizontal overflow")
                return page

            alice, bob = fresh(), fresh(True)
            if args.preview_port:
                require(alice.request.get(site + "/profile").status == 404, "API on static origin")
                require(alice.request.get(origin + "/index.html").status == 404, "site on gateway")
                response = alice.request.post(origin + "/accounts", data={"accounts": ["sponsor"]},
                                              headers={"Origin": "https://invalid.example"})
                require(response.status == 403, "unapproved POST origin")
            click(alice, "create")
            click(bob, "create")
            alice_code = alice.locator("#words").text_content()
            alice_address, bob_address = (p.input_value("#address") for p in (alice, bob))
            require(alice_address != bob_address, "addresses coincide")
            captured = []

            def duplicate(route):
                response = route.fetch()
                second = route.fetch()
                require(response.ok and second.ok and response.json()["id"] == second.json()["id"],
                        "duplicate changed receipt")
                captured.append(response.json()["id"])
                route.fulfill(response=response)

            alice.route("**/fund", duplicate)
            click(alice, "fund")
            require(visible(alice, 100) == captured[0], "funding receipt")
            click(bob, "fund")
            visible(bob, 100)
            grants = [p.locator("#share").get_attribute("href")[1:] for p in (alice, bob)]
            print("Two funded wallets, duplicate grant preserved", flush=True)
            alice.fill("#to", bob_address)
            attempts = []

            def lost(route):
                response = route.fetch()
                require(response.ok and response.json()["state"] == "queued", "admission failed")
                attempts.append((response.json()["id"], route.request.post_data_buffer))
                route.abort("failed")

            if args.catchup:
                for page, destination, amount in ((alice, bob_address, "7"), (bob, alice_address, "3")):
                    page.fill("#to", destination)
                    page.fill("#amount", amount)
                    page.route("**/send", lost)
                    click(page, "send")
                    require(page.is_visible("#retry") and not page.is_visible("#receipt"), "lost response")
                tx, back = [entry[0] for entry in attempts]
                for _ in range(100):
                    if (root / "5.json").exists():
                        break
                    time.sleep(.5)
                require((root / "4.json").exists() and (root / "5.json").exists(), "missing checkpoint")
                before = {}
                for i, identity in enumerate([*grants, tx, back], 2):
                    proof = alice.request.get(origin + "/proof/" + identity).json()
                    require(proof["packet"]["blocks"][0]["height"] == i, "wrong inclusion")
                    before[identity] = proof
                require(before[tx]["packet"]["checkpoint"]["statement"]["issued_at"] ==
                        before[back]["packet"]["checkpoint"]["statement"]["issued_at"], "separate observations")
                print("Both queued payments have receipts after one catch-up", flush=True)
            else:
                # Only pause children of this fresh test appliance. Keep ingress up.
                require(len(peers) == 4, "unexpected process layout")
                paused = peers[-2:]
                try:
                    for pid in paused:
                        os.kill(pid, signal.SIGSTOP)
                    alice.route("**/send", lost)
                    click(alice, "send")
                    require(alice.is_visible("#retry") and not alice.is_visible("#receipt"), "false finality")
                    tx = attempts[0][0]
                    time.sleep(3)
                    status = alice.request.get(origin + "/proof/" + tx).json()
                    require(status == {"state": "queued"}, "no quorum should stay pending")
                    require(not alice.is_visible("#receipt"), "receipt while quorum unavailable")
                    print("ACK lost, two validators paused, pending", flush=True)
                finally:
                    for pid in paused:
                        os.kill(pid, signal.SIGCONT)
                for _ in range(40):
                    if (root / "4.json").exists():
                        break
                    time.sleep(.5)
                require((root / "4.json").is_file(), "no recovery after pause")
            stop()
            start(pin)
            print("Service, peers and relay restarted", flush=True)

            def same(route):
                require(route.request.post_data_buffer == attempts[0][1], "retry changed bytes")
                duplicate(route)

            alice.unroute("**/send")
            alice.route("**/send", same)
            alice.reload()
            alice.click("#restore")
            alice.fill("#secret", alice_code)
            click(alice, "recover")
            require(alice.input_value("#address") == alice_address, "recovery mismatch")
            click(alice, "retry")
            if args.catchup:
                require(visible(alice, 87) == captured[-1] == tx, "retry changed payment")
                bob.unroute("**/send")
                def same_return(route):
                    require(route.request.post_data_buffer == attempts[1][1], "return retry changed bytes")
                    route.continue_()
                bob.route("**/send", same_return)
                click(bob, "retry")
                require(visible(bob, 95) == back, "return payment changed")
                for identifier, prior in before.items():
                    require(alice.request.get(origin + "/proof/" + identifier).json() == prior, "receipt changed")
                alice.unroute("**/send")
                alice.fill("#to", bob_address)
                alice.fill("#amount", "2")
                click(alice, "send")
                continuation = visible(alice, 76)
                print("Restart preserved receipts and accepted a new transfer", continuation, flush=True)
            else:
                require(visible(alice, 84) == captured[-1] == tx, "payment identity changed")
                click(bob, "refresh")
                require(bob.inner_text("#balance") == "107 TEST", "credit mismatch")
                bob.fill("#to", alice_address)
                bob.fill("#amount", "3")
                click(bob, "send")
                back = visible(bob, 95)
            restored = fresh(True)
            restored.click("#restore")
            restored.fill("#secret", alice_code)
            click(restored, "recover")
            require(restored.input_value("#address") == alice_address and
                    restored.inner_text("#balance") == ("76 TEST" if args.catchup else "87 TEST"), "fresh recovery failed")
            for mobile, identifier in [(True, tx), (False, back)]:
                reader = fresh(mobile, "#" + identifier)
                require(reader.is_visible("#receipt"), "share link failed")
                require(identifier in reader.inner_text("#block"), "wrong transaction")
                reader.close()
            proof = alice.request.get(origin + "/proof/" + tx).json()
            for what in ("missing", "certificate", "checkpoint"):
                def corrupt(route):
                    data = json.loads(json.dumps(proof))
                    if what == "missing":
                        route.fulfill(status=503, body="")
                        return
                    if what == "certificate":
                        data["certificate"] = {}
                    else:
                        data["packet"]["checkpoint"]["statement"]["height"] = 5
                    route.fulfill(json=data)
                restored.route("**/proof/*", corrupt)
                restored.goto("about:blank")
                restored.goto(site + "/index.html#" + tx)
                restored.wait_for_selector("#create:enabled")
                require("Could not verify" in restored.inner_text("#state") and
                        not restored.is_visible("#receipt"), "accepted " + what)
                restored.unroute("**/proof/*")
            if args.catchup:
                # Authentic but expired evidence must fail against the browser clock.
                old_head = alice.request.get(origin + "/head").json()
                expired = fresh(shifted=True)
                expired.goto(site + "/index.html#" + tx)
                expired.get_by_text("Could not verify", exact=False).wait_for()
                require("Could not verify" in expired.inner_text("#state") and
                        not expired.is_visible("#receipt"), "expired head accepted")
                expired.close()
                for pattern in ("**/head", "**/bodies/**"):
                    restored.route(pattern, lambda route: route.fulfill(status=503, body=""))
                    restored.goto("about:blank")
                    restored.goto(site + "/index.html#" + tx)
                    restored.wait_for_selector("#create:enabled")
                    require(not restored.is_visible("#receipt") and "Could not verify" in
                            restored.inner_text("#state"), "missing link accepted")
                    restored.unroute(pattern)
                def mismatch(route):
                    response = route.fetch()
                    blocks = response.json()
                    blocks[0]["body"]["parent_hash"] = blocks[0]["body"]["chain_id"]
                    route.fulfill(response=response, json=blocks)
                restored.route("**/bodies/**", mismatch)
                restored.goto("about:blank")
                restored.goto(site + "/index.html#" + tx)
                restored.wait_for_selector("#create:enabled")
                require(not restored.is_visible("#receipt") and "Could not verify" in
                        restored.inner_text("#state"), "changed ancestry accepted")
                restored.unroute("**/bodies/**")
                stop()
                start(pin, "expired")
                for identifier in [*grants, tx, back, continuation]:
                    page = fresh(True, "#" + identifier, shifted=True)
                    require(page.is_visible("#receipt") and identifier in page.inner_text("#block"),
                            "renewal lost receipt")
                    page.close()
                renewed = alice.request.get(origin + "/head").json()
                require(renewed["statement"]["block_id"] == old_head["statement"]["block_id"] and
                        renewed["statement"]["issued_at"] > old_head["statement"]["valid_until"],
                        "expected fresh witness on same head after expiry")
                require(alice.request.get(origin + "/proof/" + tx).json() == proof, "historical receipt changed")
                print("Expired/missing head and missing link refused. Renewed head, five receipts verified.", flush=True)
            browser.close()
            print("Recovery, both links and three refusal checks passed", flush=True)
        stop()
        with ZipFile(args.output, "x", ZIP_DEFLATED) as z:
            for name in ("profile.json", "1.json", "4.json", "5.json", "history.jsonl"):
                z.write(root / name, name)
            if args.catchup:
                z.write(root / "deployment.json", "deployment.json")
                z.writestr("simulated-renewal.json", json.dumps(renewed, separators=(",", ":")))
                for h in (2, 3, 6):
                    z.write(root / f"{h}.json", f"{h}.json")
            z.writestr("receipt.json", json.dumps(proof, separators=(",", ":")))
        print("PIN", pin, "TX", tx, "RETURN", back)
    finally:
        stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("python")
    parser.add_argument("js")
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--chromium")
    parser.add_argument("--catchup", action="store_true")
    parser.add_argument("--preview-port", type=int)
    run(parser.parse_args())
