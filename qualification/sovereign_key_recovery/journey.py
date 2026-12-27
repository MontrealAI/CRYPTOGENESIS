"""Recover and spend from separately installed POSIX TEST wallets."""

from argparse import ArgumentParser
from base64 import b64encode
from contextlib import ExitStack, contextmanager
from hashlib import file_digest
from http.client import HTTPConnection
from pathlib import Path
from select import select
from shutil import rmtree
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired, run
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlsplit
import json
import os
from platform import system
import secrets
import sys

from cryptogenesis.codec import canonical, loads
from cryptogenesis.sdk import native_supply
from cryptogenesis.wallet import write_json
from qualification.wallet_journey import JourneyNetwork, PASSPHRASE, profile_pin
from .__main__ import COPY
from .reference import decode_mnemonic


def _install(wheel, destination):
    run([sys.executable, "-I", "-m", "venv", destination], check=True, stdout=DEVNULL)
    interpreter = destination / "bin/python"
    run([interpreter, "-I", "-m", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
         wheel], check=True, stdout=DEVNULL)
    run([interpreter, "-I", "-c",
         "import sys; from pathlib import Path; from qualification.sovereign_key_recovery import reference; "
         "assert Path(reference.__file__).is_relative_to(sys.prefix) and len(reference.WORDS) == 2048"],
        check=True)
    return interpreter


@contextmanager
def _wallet(command, data, fixture, *, connect=False):
    with Popen([*command, "--data-dir", data, "--valueless-loopback-gateway"],
               stdout=PIPE, text=True) as process:
        try:
            if not select([process.stdout], [], [], 120)[0]:
                raise RuntimeError(f"installed wallet startup timed out for {data.name}")
            local = process.stdout.readline().strip()
            address = urlsplit(local)
            if address.hostname != "127.0.0.1" or not address.fragment:
                raise RuntimeError(f"installed wallet gave no local session for {data.name} (status {process.poll()})")

            def rpc(action, fields):
                connection = HTTPConnection(address.hostname, address.port, timeout=55)
                try:
                    connection.request("POST", "/api/" + action, canonical(fields),
                                       {"Content-Type": "application/json",
                                        "Authorization": "Bearer " + address.fragment})
                    response = connection.getresponse()
                    result = loads(response.read())
                    if response.status != 200:
                        raise RuntimeError(f'local wallet {action} refused the fixture: {result.get("error")}')
                    return result
                finally:
                    connection.close()

            if connect:
                rpc("connect", {"profile": fixture.profile, "pin": profile_pin(fixture.profile), "origin": fixture.origin})
            rpc("sync", {})
            yield rpc, local
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


class Terminal:
    def __init__(self, master):
        self.master, self.buffer = master, b""

    def read_until(self, marker):
        end = monotonic() + 30
        while marker not in self.buffer and monotonic() < end:
            ready, _, _ = select([self.master], [], [], max(0, end - monotonic()))
            if not ready:
                break
            try:
                data = os.read(self.master, 8192)
            except OSError:
                break
            if not data or len(self.buffer) + len(data) > 16384:
                break
            self.buffer += data
        if marker not in self.buffer:
            raise RuntimeError("installed terminal did not reach the expected recovery step")
        before, self.buffer = self.buffer.split(marker, 1)
        return before.decode("utf-8")

    def respond(self, prompt, value):
        self.read_until((prompt + " > ").encode())
        os.write(self.master, (value + "\n").encode())


def _mnemonic(python, directory, library, action, vault, password, *, lang="en", phrase=None,
              secret="", index=0, rejected=False):
    import pty

    assert (action == "restore") == (phrase is not None)
    copy = COPY[lang]
    master, slave = pty.openpty()
    command = [python, "-IB", "-m", "qualification.sovereign_key_recovery", action, "--data-dir", directory,
               "--libcrypto", library, "--vault", vault, "--lang", lang, "--index", str(index)]
    try:
        with Popen(command, stdin=slave, stdout=PIPE, stderr=slave) as child:
            os.close(slave)
            slave = None
            terminal = Terminal(master)
            try:
                if phrase is None:
                    text = terminal.read_until((copy["repeat"] + " > ").encode())
                    phrase = text.strip().splitlines()[-1]
                    decode_mnemonic(phrase)
                    os.write(master, (phrase + "\n").encode())
                else:
                    terminal.respond(copy["restore_words"], phrase)
                terminal.respond(copy["secret"], secret)
                if rejected:
                    terminal.read_until(copy["unmatched"].encode())
                    data, _ = child.communicate(timeout=15)
                    assert child.returncode == 2 and data == b""
                    assert not (directory / "vault" / (vault + ".json")).exists()
                    return None
                if secret and action != "restore":
                    terminal.respond(copy["repeat_secret"], secret)
                terminal.respond(copy["confirm"], copy["yes"])
                terminal.respond(copy["password"], password)
                terminal.respond(copy["repeat_password"], password)
                # After confirmation the installed child opens certified history
                # again, checks the original tip and persists the encrypted vault.
                # Allow the same bounded wait as the independent native replay.
                # Never retry a restore after an ambiguous completion.
                started = monotonic()
                data, _ = child.communicate(timeout=90)
                print(f"Installed {action} after confirmation took {monotonic() - started:.2f}s",
                      file=sys.stderr, flush=True)
                if child.returncode:
                    raise RuntimeError(f"installed mnemonic {action} ended with status {child.returncode}")
                assert phrase.encode() not in data and password.encode() not in data
                assert not secret or secret.encode() not in data
                return phrase, loads(data)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
    finally:
        if slave is not None:
            os.close(slave)
        os.close(master)


def _graphical_restore(directory, botan, library, vault, password, *, lang, phrase, secret, rejected):
    import tkinter as tk

    from cryptogenesis.wallet_app import desktop_instance
    from .desktop_trial.graphical import RecoveryTrial, RecoveryWindow

    provider, sha256 = botan
    trial = RecoveryTrial(directory, provider, library, botan_sha256=sha256)
    with desktop_instance(trial.vault.root):
        root = tk.Tk()
        try:
            window = RecoveryWindow(root, trial, vault, lang)
            root.update()
            assert window.words.winfo_viewable() and window.secret.winfo_viewable()
            assert window.words.cget("show") and window.secret.cget("show")
            window.primary.invoke()
            assert window.status.get() == window.copy["check"]
            window.words.insert(0, phrase)
            window.secret.insert(0, secret)
            window.primary.invoke()
            root.update()
            if rejected:
                assert window.status.get() == window.text["unmatched"]
                assert window.result is None and not trial.vault._path(vault).exists()
                return None
            assert window.selection and not window.words.winfo_exists() and not window.secret.winfo_exists()
            assert window.password.winfo_viewable()
            window.password.insert(0, password)
            window.primary.invoke()
            assert window.status.get() == window.text["mismatch"] and not trial.vault._path(vault).exists()
            window.repeat.insert(0, password)
            window.primary.invoke()
            root.update()
            assert window.result and window.selection is None
            assert not window.password.winfo_exists() and not window.repeat.winfo_exists()
            encrypted = trial.vault._path(vault).read_bytes()
            assert phrase.encode() not in encrypted and password.encode() not in encrypted
            assert not secret or secret.encode() not in encrypted
            return window.result
        finally:
            root.destroy()


def _password(secret):
    return b64encode(secret.encode()).decode()


def _signed(rpc, fixture, operation, actor, fields, credentials):
    intent = rpc("prepare", {"operation": operation, "actor": actor, "input": fields})
    review = intent["review"]
    assert (review["operation"], review["actor"], review["chain_id"]) == (
        operation, actor, fixture.ledger.chain_id)
    request = {"request": intent["request"], "approval": review["approval"]}
    part = rpc("sign", {**request, "credentials": [
        {"vault": vault, "password": _password(password), "purpose": role} for vault, password, role in credentials
    ]})
    authorization = loads(part["fragments"])
    assert {(fragment["purpose"], fragment["algorithm"]) for fragment in authorization} == {
        (role, algorithm) for _, _, role in credentials for algorithm in ("ml-dsa-65", "slh-dsa-sha2-128f")
    }
    signed = rpc("assemble", {**request, "fragments": [part["fragments"]]})
    assert rpc("submit", {"envelope": signed["envelope"]})["id"] == signed["id"]
    receipt = fixture.wait_receipt(signed["id"])
    rpc("sync", {})
    certificate = rpc("verify", {"id": signed["id"]})["certificate"]
    assert certificate["block_id"] == receipt["included_block"] and certificate["id"] == signed["id"]
    return certificate


def _balance(ledger, account):
    return ledger._state["accounts"][account]["balance"]


def _browser_spend(chromium, local, fixture, actor, password):
    from playwright.sync_api import expect, sync_playwright
    from qualification.wallet_journey import click_request, commit, go, select_account, verify_receipt

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(local)
            page.locator("#language").click()
            select_account(page, actor)
            go(page, "send")
            page.locator("#recipient").fill("recipient")
            page.locator("#amount").fill("41")
            reviewed = click_request(page, "prepare", '#send-form button[type="submit"]')["review"]
            assert (reviewed["actor"], reviewed["recipient"], reviewed["amount"], reviewed["fee"]) == (
                actor, "recipient", "41", "9")
            page.locator("#sign-role").select_option("authorize")
            page.locator('#sign-form select[name="vault"]').select_option("current")
            page.locator("#sign-password").fill(password)
            click_request(page, "sign", '#sign-form button[type="submit"]')
            expect(page.locator("#sign-password")).to_have_value("")
            signed = click_request(page, "assemble", "#assemble")
            receipt = commit(page, fixture, signed["id"])
            return verify_receipt(page, signed["id"], receipt, fixture.initial.chain_id)
        finally:
            browser.close()


def _exercise(root, fixture, wheel, library, chromium, launchers, botan=None):
    first = _install(wheel, root / "installation-a")
    second = _install(wheel, root / "installation-b")
    launch_a, launch_b = ((path,) for path in launchers) if launchers else (
        (python, "-IB", "-m", "cryptogenesis.wallet_app") for python in (first, second))
    a, b, c = (root / name for name in ("wallet-a", "wallet-b", "wallet-c"))
    password_a, password_b, password_c, secret = (secrets.token_urlsafe(24) for _ in range(4))

    def restore(directory, vault, password, *, phrase, secret="", lang="en", rejected=False):
        if botan is not None:
            return _graphical_restore(directory, botan, library, vault, password, lang=lang,
                                      phrase=phrase, secret=secret, rejected=rejected)
        result = _mnemonic(second, directory, library, "restore", vault, password,
                           phrase=phrase, secret=secret, lang=lang, rejected=rejected)
        return result[1] if result is not None else None

    retained_supply = native_supply(fixture.ledger)
    with _wallet(launch_a, a, fixture, connect=True) as (rpc, _):
        rpc("restore", {"name": "legacy", "backup": canonical(fixture.backup("sponsor")).decode(),
                        "password": _password(PASSPHRASE)})
    primary_words, primary = _mnemonic(first, a, library, "create", "new-wallet", password_a, secret=secret)
    migration_words, pending = _mnemonic(first, a, library, "prepare-rotation", "legacy-replacement", password_a,
                                         index=3)
    recovery_words, _ = _mnemonic(first, a, library, "prepare-rotation", "separate-recovery", password_a, index=1)
    owner = primary["account"]
    assert pending["role"] == "replacement" and "receive_card" not in pending
    with _wallet(launch_a, a, fixture) as (rpc, _):
        funded = _signed(rpc, fixture, "sponsor_account", "sponsor",
                         {"card": canonical(primary["receive_card"]).decode(), "amount": "1000"},
                         (("legacy", PASSPHRASE, "authorize"), ("new-wallet", password_a, "proof")))
        initial = _signed(rpc, fixture, "transfer", owner, {"to": "recipient", "amount": "23"},
                          (("new-wallet", password_a, "authorize"),))
        before = _balance(fixture.ledger, "sponsor")
        migrated = _signed(rpc, fixture, "rotate", "sponsor", {"vault": "legacy-replacement"},
                           (("legacy", PASSPHRASE, "authorize"), ("legacy-replacement", password_a, "proof")))
        assert _balance(fixture.ledger, "sponsor") == before
        prepared = _signed(rpc, fixture, "set_recovery", owner, {"vault": "separate-recovery"},
                           (("new-wallet", password_a, "authorize"), ("separate-recovery", password_a, "proof")))
    rmtree(a)
    assert not a.exists()

    with _wallet(launch_b, b, fixture, connect=True) as (rpc, _):
        assert rpc("overview", {"account": owner})["vaults"] == []
    restore(b, "wrong-secret", password_b, phrase=primary_words, secret=secrets.token_urlsafe(24), rejected=True)
    restored = restore(b, "restored", password_b, lang="fr", phrase=primary_words, secret=secret)
    legacy = restore(b, "legacy-restored", password_b, phrase=migration_words)
    recovery = restore(b, "recovery-restored", password_b, phrase=recovery_words)
    assert (restored["account"], restored["role"], restored["policy_version"], restored["index"]) == (
        owner, "spending", 1, 0)
    assert (legacy["account"], legacy["role"], legacy["policy_version"], legacy["index"]) == (
        "sponsor", "spending", 2, 3)
    assert (recovery["account"], recovery["role"], recovery["policy_version"], recovery["index"]) == (
        owner, "recovery", 1, 1)
    replacement_words, replacement = _mnemonic(second, b, library, "prepare-rotation", "rotation", password_b,
                                               index=2)
    assert replacement["key_identity"] != owner
    with _wallet(launch_b, b, fixture) as (rpc, _):
        a_spend = _signed(rpc, fixture, "transfer", owner, {"to": "recipient", "amount": "31"},
                          (("restored", password_b, "authorize"),))
        legacy_spend = _signed(rpc, fixture, "transfer", "sponsor", {"to": "recipient", "amount": "37"},
                               (("legacy-restored", password_b, "authorize"),))
        height = fixture.ledger.height
        try:
            _signed(rpc, fixture, "transfer", owner, {"to": "recipient", "amount": "1"},
                    (("recovery-restored", password_b, "authorize"),))
        except RuntimeError as error:
            if "vault key does not match the reviewed signing policy" not in str(error):
                raise
        else:
            raise AssertionError("recovery credentials were allowed to spend")
        assert fixture.ledger.height == height
        rotated = _signed(rpc, fixture, "recover", owner, {"vault": "rotation"},
                          (("recovery-restored", password_b, "authorize"), ("rotation", password_b, "proof")))
    rmtree(b)
    assert not b.exists()
    with _wallet(launch_b, c, fixture, connect=True) as (rpc, _):
        assert rpc("overview", {"account": owner})["vaults"] == []
    restore(c, "old-words", password_c, phrase=primary_words, secret=secret, rejected=True)
    restore(c, "used-recovery", password_c, phrase=recovery_words, rejected=True)
    current = restore(c, "current", password_c, phrase=replacement_words)
    assert (current["account"], current["role"], current["policy_version"], current["index"]) == (
        owner, "spending", 2, 2)
    with _wallet(launch_b, c, fixture) as (rpc, local):
        if chromium is None:
            latest = _signed(rpc, fixture, "transfer", owner, {"to": "recipient", "amount": "41"},
                             (("current", password_c, "authorize"),))
        else:
            latest = _browser_spend(chromium, local, fixture, owner, password_c)
    assert _balance(fixture.ledger, owner) == 878
    assert _balance(fixture.ledger, "recipient") == 133 and _balance(fixture.ledger, "treasury") == 59
    assert native_supply(fixture.ledger) == retained_supply
    rmtree(c)
    genesis = root / "public-genesis.json"
    write_json(genesis, fixture.profile["genesis"])
    observer = run([second, "-IB", "-m", "qualification.native_history", "--genesis", genesis,
                    "--seals", fixture.seals, "--expected-chain-id", fixture.ledger.chain_id,
                    "--expected-height", str(fixture.ledger.height), "--expected-tip", fixture.ledger.tip],
                   stdout=PIPE, check=True, timeout=90)
    replay = loads(observer.stdout)
    assert replay["tip"] == fixture.ledger.tip and replay["height"] == fixture.ledger.height
    return {
        "account": owner,
        "independent_installs": 2,
        "private_wallet_profiles": 3,
        "original_wallet_directories_removed": True,
        "secret_backup_file_imports_after_original_removed": 0,
        "incorrect_optional_secret_refused": True,
        "pre_rotation_words_refused": True,
        "recovery_credentials_refused_for_direct_spending": True,
        "consumed_recovery_words_refused": True,
        "french_restoration": True,
        "english_restoration_without_optional_secret": True,
        "french_browser_spend_after_terminal_restore": chromium is not None and botan is None,
        **({"bilingual_native_graphical_restoration": True,
            "french_browser_spend_after_graphical_restore": chromium is not None} if botan is not None else {}),
        "legacy_identity_after_migration": legacy["account"],
        "recovered_policy_version": current["policy_version"],
        "chain_id": fixture.ledger.chain_id,
        "height": fixture.ledger.height,
        "tip": fixture.ledger.tip,
        "supply": retained_supply,
        "keyless_replay": replay,
        "balances": {name: str(_balance(fixture.ledger, name)) for name in (owner, "sponsor", "recipient", "treasury")},
        "certificates": {"funded": funded, "original_spend": initial, "legacy_migration": migrated,
                         "recovery_enrollment": prepared, "restored_spend": a_spend, "legacy_spend": legacy_spend,
                         "governed_recovery": rotated,
                         "rotated_recovery_spend": latest},
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--source", required=True, help="exact Git source used for the wheel")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium", type=Path, help="exercise the last recovered spend in the installed wallet UI")
    parser.add_argument("--wallet-launchers", type=Path, nargs=2,
                        help="separately installed desktop launchers built from the same qualified wheel")
    parser.add_argument("--botan", type=Path,
                        help="from a source checkout, exercise native graphical recovery on a private display")
    parser.add_argument("--botan-sha256", help="independently retained SHA-256 of the Botan library")
    args = parser.parse_args(argv)
    if os.name != "posix":
        parser.error("this ceremony requires the POSIX mTLS peer and interactive PTY fixture")
    if (args.botan is None) != (args.botan_sha256 is None):
        parser.error("the Botan library and its authenticated SHA-256 are required together")
    botan = (args.botan, args.botan_sha256) if args.botan is not None else None
    with TemporaryDirectory(prefix="sovereign-key-one-journey-") as folder, ExitStack() as resources:
        root = Path(folder)
        fixture = JourneyNetwork(root, resources)
        receipt = _exercise(root, fixture, args.wheel.resolve(), args.libcrypto.resolve(), args.chromium,
                            args.wallet_launchers, botan)
    if botan is not None:
        from .desktop_trial.botan_interop import BOTAN_SOURCE
        receipt.update(botan_source=BOTAN_SOURCE, botan_library_sha256=args.botan_sha256)
    with args.wheel.open("rb") as stream:
        fingerprint = file_digest(stream, "sha256").hexdigest()
    args.output.write_text(json.dumps({"source": args.source, "wheel_sha256": fingerprint,
                                       "scope": f"valueless native TEST on four isolated {system()} mTLS validators",
                                       "separate_desktop_launchers": bool(args.wallet_launchers),
                                       **receipt}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
