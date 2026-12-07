"""Exercise first open, creation, and recovery through an installed desktop wallet."""

from argparse import ArgumentParser
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from playwright.sync_api import expect, sync_playwright


@contextmanager
def opened(command, directory):
    # Supply no developer tools or ambient crypto locations to the product.
    environment = {name: value for name, value in os.environ.items()
                   if not name.startswith(("PYTHON", "OPENSSL_", "CRYPTOGENESIS_", "DYLD_", "LD_"))}
    if os.name != "nt":
        environment["PATH"] = "/usr/bin:/bin"
    process = subprocess.Popen([*command, "--data-dir", str(directory)], env=environment,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    marker = directory / "vault/local-state/launch-session.json"
    try:
        deadline = monotonic() + 15
        while not marker.is_file() and process.poll() is None and monotonic() < deadline:
            sleep(0.1)
        if not marker.is_file():
            raise RuntimeError("the installed wallet did not start with its bundled runtime")
        yield json.loads(marker.read_bytes())["url"]
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def exported(page, destination):
    page.locator("#backup-vault").select_option("wallet")
    with page.expect_download() as download:
        page.locator("#backup-form button[type=submit]").click()
    download.value.save_as(destination)


def journey(command, chromium, output):
    with TemporaryDirectory(prefix="sovereign-installed-journey-") as path, sync_playwright() as playwright:
        root = Path(path)
        password = secrets.token_urlsafe(24)
        browser = playwright.chromium.launch(executable_path=chromium)
        try:
            english = browser.new_page(locale="en-CA", viewport={"width": 1280, "height": 820}, accept_downloads=True)
            with opened(command, root / "installed-first") as url:
                english.goto(url)
                expect(english.get_by_role("heading", name="Open your wallet")).to_be_visible()
                english.locator("#welcome").get_by_role("link", name="Create wallet").click()
                expect(english.locator("#restore-form")).to_be_hidden()
                english.locator("#vault-pass").fill(password)
                english.locator("#vault-confirm").fill(password)
                english.locator("#create-form button").click()
                expect(english.locator("#notice")).to_have_text("Vault created on this device.")
                expect(english.locator("#vault-pass")).to_have_value("")
                english.get_by_role("link", name="All vault tools").click()
                exported(english, root / "backup.json")
            english.close()

            french = browser.new_page(locale="fr-CA", viewport={"width": 1080, "height": 780}, accept_downloads=True)
            with opened(command, root / "installed-clean-recovery") as url:
                french.goto(url)
                expect(french.get_by_role("heading", name="Ouvrir votre portefeuille")).to_be_visible()
                french.locator("#welcome").get_by_role("link", name="Récupérer un portefeuille").click()
                expect(french.locator("#create-form")).to_be_hidden()
                french.locator("#backup-file").set_input_files(root / "backup.json")
                french.locator("#restore-pass").fill(secrets.token_urlsafe(24))
                french.locator("#restore-form button[type=submit]").click()
                expect(french.locator("#notice")).to_be_visible()
                expect(french.locator("#restore-pass")).to_have_value("")
                if (root / "installed-clean-recovery/vault/wallet.json").exists():
                    raise AssertionError("the wallet restored a backup with the wrong passphrase")
                french.locator("#restore-pass").fill(password)
                french.locator("#restore-form button[type=submit]").click()
                expect(french.locator("#notice")).to_have_text("Sauvegarde vérifiée et coffre restauré.")
                french.get_by_role("link", name="Tous les outils du coffre").click()
                exported(french, root / "recovered.json")
            if json.loads((root / "backup.json").read_bytes()) != json.loads((root / "recovered.json").read_bytes()):
                raise AssertionError("the clean restoration changed the authenticated encrypted vault")
        finally:
            browser.close()
    result = {"platform": sys.platform, "languages": ["en-CA", "fr-CA"], "separate_wallet_directories": True,
              "created": True, "wrong_passphrase_refused": True, "restored": True, "encrypted_vault_identical": True}
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, sort_keys=True))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wallet-launcher", type=Path, required=True)
    parser.add_argument("--wallet-entry", type=Path)
    parser.add_argument("--chromium", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    command = [str(args.wallet_launcher)]
    if args.wallet_entry:
        command.extend(["-IB", str(args.wallet_entry)])
    journey(command, args.chromium, args.output)


if __name__ == "__main__":
    main()
