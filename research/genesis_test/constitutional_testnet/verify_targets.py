"""Verify the two pinned RC9 TEST HTML files with disposable quorum approvals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time
from types import SimpleNamespace

FILES = {
    "web-browser": ("browser.html", "4edcc0f121d40acd8b9cbc2f8041bcc7922c8409e98788aa695c1dd7965ee69a"),
    "web-relay": ("browser-relay.html", "67bcf9ea5996e86163b0bc45146606e5ffe0522a60e48562c17bd17519ca00a8")
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ui(binary):
    from playwright.sync_api import sync_playwright, expect
    items = json.load(sys.stdin)
    main = Path(items[0]["path"])
    require(sha256(main.read_bytes()).hexdigest() == FILES["web-browser"][1], "browser bytes")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=binary)
        try:
            for item in items:
                page = browser.new_page(offline=True, locale=item["locale"])
                page.goto(main.as_uri())
                page.locator("#release summary").click()
                page.locator("#release-target").select_option(item["target"])
                page.locator("#release-pin").fill(item["pin"])
                for field in ("policy", "approval"):
                    page.locator("#release-" + field).set_input_files(dict(
                        name="fixture.json", mimeType="application/json", buffer=json.dumps(item[field]).encode()))
                target = Path(item["path"])
                require(sha256(target.read_bytes()).hexdigest() == FILES[item["target"]][1], "target bytes")
                for existing in (False, True):
                    data = target if existing else dict(name=FILES[item["target"]][0], mimeType="text/html",
                                                        buffer=target.read_bytes())
                    page.locator("#release-package").set_input_files(data)
                    page.locator("#release-form button[type=submit]").click()
                    if item["locale"] == "en-CA":
                        message = ("Quorum signatures and file bytes verified." if existing else
                                   "The file differs from the signed platform or filename.")
                    else:
                        message = ("Octets du fichier et signatures du quorum vérifiés." if existing else
                                   "Le fichier diffère de la plateforme ou du nom signé.")
                    expect(page.locator("#release-status")).to_have_text(message, timeout=30000)
                with page.expect_download() as download:
                    page.locator("#release-receipt").click()
                receipt = json.loads(download.value.path().read_bytes())
                require(receipt["policy"] == item["pin"] and receipt["manifest"] == item["manifest"],
                        "receipt disagreement")
                page.close()
        finally:
            browser.close()


def run(args):
    from cryptogenesis import wallet_update
    from qualification.browser_wallet_journey import _release_approval
    from qualification.unified_network import StandardCrypto
    require(sys.prefix != sys.base_prefix and sys.flags.isolated
            and Path(wallet_update.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()),
            "use an isolated installed TEST environment")
    require(re.fullmatch("[0-9a-f]{40}", args.source)
            and (args.kit / "SOURCE").read_text().strip() == args.source, "source differs")
    fixture = SimpleNamespace(crypto=StandardCrypto())
    rows = []
    jobs = []
    with TemporaryDirectory() as tmp:
        for target, (name, digest) in FILES.items():
            filename = "SOVEREIGN-WALLET-" + args.source[:12] + "-" + name
            data = (args.kit / filename).read_bytes()
            require(sha256(data).hexdigest() == digest, "unexpected payload")
            exact = Path(tmp) / filename
            exact.write_bytes(data)
            policy, approval = _release_approval(fixture, exact, args.source)
            pin = wallet_update.policy_pin(policy)
            renamed = Path(tmp) / name
            renamed.write_bytes(data)
            try:
                wallet_update.verify_first_install(policy, pin, approval, renamed, target, now=int(time()))
            except ValueError as exc:
                require("different platform" in str(exc), "unexpected reason")
            else:
                raise ValueError("renamed copy accepted")
            receipt = wallet_update.verify_first_install(policy, pin, approval, exact, target, now=int(time()))
            require(receipt["release"] == args.source and receipt["sha256"] == digest, "unexpected receipt")
            rows.append(dict(target=target, filename=filename, sha256=digest, renamed_refused=True,
                             verified=True, manifest=receipt["manifest"]))
            for locale in ("en-CA", "fr-CA"):
                jobs.append(dict(locale=locale, target=target, path=str(exact), pin=pin, policy=policy,
                                 approval=approval, manifest=receipt["manifest"]))
        if args.chromium:
            subprocess.run([args.ui_python, "-IB", str(Path(__file__).resolve()), "--ui", args.chromium],
                           input=json.dumps(jobs).encode(), check=True)
    print(json.dumps(dict(scope="disposable TEST quorum only", authority="NONE", source=args.source,
                          chromium_receipts_matched=len(jobs) if args.chromium else 0, targets=rows), indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--ui"]:
        ui(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("kit", type=Path)
        parser.add_argument("source")
        parser.add_argument("--ui-python", default=sys.executable)
        parser.add_argument("--chromium")
        run(parser.parse_args())
