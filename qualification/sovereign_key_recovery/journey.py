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


def _install(wheel, destination, compute_wheel):
    run([sys.executable, "-I", "-m", "venv", destination], check=True, stdout=DEVNULL)
    interpreter = destination / "bin/python"
    packages = [wheel] if compute_wheel is None else [wheel, compute_wheel]
    run([interpreter, "-I", "-m", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
         *packages], check=True, stdout=DEVNULL)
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
                data, _ = child.communicate(timeout=25)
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


@contextmanager
def _browser(chromium, local):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, accept_downloads=True,
                                    permissions=["clipboard-read", "clipboard-write"])
            page.goto(local)
            page.locator("#language").click()
            yield page
        finally:
            browser.close()


def _browser_spend(page, fixture, actor, password, *, recipient="recipient", amount="41",
                   vault="current", payment=None):
    from playwright.sync_api import expect
    from qualification.wallet_journey import click_request, commit, go, select_account

    select_account(page, actor)
    go(page, "send")
    if payment is None:
        page.locator("#recipient").fill(recipient)
    else:
        address, image = payment
        page.locator("#qr-file").set_input_files(image)
        expect(page.locator("#recipient")).to_have_value(address, timeout=30_000)
    page.locator("#amount").fill(amount)
    reviewed = click_request(page, "prepare", '#send-form button[type="submit"]')["review"]
    assert (reviewed["chain_id"], reviewed["actor"], reviewed["recipient"], reviewed["amount"], reviewed["fee"]) == (
        fixture.ledger.chain_id, actor, recipient, amount, "9")
    page.locator("#sign-role").select_option("authorize")
    page.locator('#sign-form select[name="vault"]').select_option(vault)
    page.locator("#sign-password").fill(password)
    signed_parts = click_request(page, "sign", '#sign-form button[type="submit"]')
    assert {item["algorithm"] for item in loads(signed_parts["fragments"])} == {"ml-dsa-65", "slh-dsa-sha2-128f"}
    expect(page.locator("#sign-password")).to_have_value("")
    signed = click_request(page, "assemble", "#assemble")
    commit(page, fixture, signed["id"])
    return click_request(page, "verify", '#verify-form button[type="submit"]')["certificate"]


def _copy_payment(page, fixture, account, image):
    from playwright.sync_api import expect
    from qualification.wallet_journey import click_request, go, save_download, select_account

    select_account(page, account)
    go(page, "receive")
    page.locator("#address-account").fill(account)
    result = click_request(page, "address", '#address-form button[type="submit"]')
    alias, address = result["evm_address"], result["payment_address"]
    assert address == f"sovereign:pay-native:v1:{fixture.ledger.chain_id}:{alias}:{account}"
    expect(page.locator("#evm-address-text")).to_have_text(alias)
    page.locator("#copy-address").click()
    page.wait_for_function("async expected => (await navigator.clipboard.readText()) === expected", arg=address)
    save_download(page, "#save-qr", image)
    return address, alias


def _exercise(root, fixture, wheel, library, chromium, launchers, compute_wheel=None):
    first = _install(wheel, root / "installation-a", compute_wheel)
    second = _install(wheel, root / "installation-b", compute_wheel)
    launch_a, launch_b = ((path,) for path in launchers) if launchers else (
        (python, "-IB", "-m", "cryptogenesis.wallet_app") for python in (first, second))
    a, b, c = (root / name for name in ("wallet-a", "wallet-b", "wallet-c"))
    password_a, password_b, password_c, secret = (secrets.token_urlsafe(24) for _ in range(4))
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
    with _wallet(launch_a, a, fixture) as (rpc, local):
        funded = _signed(rpc, fixture, "sponsor_account", "sponsor",
                         {"card": canonical(primary["receive_card"]).decode(), "amount": "1000"},
                         (("legacy", PASSPHRASE, "authorize"), ("new-wallet", password_a, "proof")))
        if compute_wheel:
            original_qr = root / "original-payment.png"
            with _browser(chromium, local) as page:
                payment_address, compatibility_alias = _copy_payment(page, fixture, owner, original_qr)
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
    _mnemonic(second, b, library, "restore", "wrong-secret", password_b, phrase=primary_words,
              secret=secrets.token_urlsafe(24), rejected=True)
    _, restore = _mnemonic(second, b, library, "restore", "restored", password_b, lang="fr",
                           phrase=primary_words, secret=secret)
    _, legacy = _mnemonic(second, b, library, "restore", "legacy-restored", password_b, phrase=migration_words)
    _, recovery = _mnemonic(second, b, library, "restore", "recovery-restored", password_b,
                            phrase=recovery_words)
    assert (restore["account"], restore["role"], restore["policy_version"], restore["index"]) == (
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
    _mnemonic(second, c, library, "restore", "old-words", password_c, phrase=primary_words,
              secret=secret, rejected=True)
    _mnemonic(second, c, library, "restore", "used-recovery", password_c, phrase=recovery_words,
              rejected=True)
    _, current = _mnemonic(second, c, library, "restore", "current", password_c, phrase=replacement_words)
    assert (current["account"], current["role"], current["policy_version"], current["index"]) == (
        owner, "spending", 2, 2)
    if compute_wheel:
        _mnemonic(second, c, library, "restore", "legacy-current", password_c, phrase=migration_words)
    payment = None
    with _wallet(launch_b, c, fixture) as (rpc, local):
        if compute_wheel:
            chain = fixture.ledger.chain_id
            wrong_network = payment_address.replace(chain, "0" * 96 + ":" + "1" * 96)
            wrong_account = payment_address.rsplit(":", 1)[0] + ":recipient"
            for rejected, reason in ((compatibility_alias, "bare 0x"),
                                     (wrong_network, "different SOVEREIGN network"),
                                     (wrong_account, "differs from the certified native account")):
                for route, arguments in (
                    ("payment-recipient", {"address": rejected, "chain_id": chain}),
                    ("prepare", {"operation": "transfer", "actor": "sponsor",
                                 "input": {"to": rejected, "amount": "1"}}),
                ):
                    try:
                        rpc(route, arguments)
                    except RuntimeError as error:
                        if reason not in str(error):
                            raise
                    else:
                        raise AssertionError(f"{route} accepted an ambiguous or foreign payment address")
            with _browser(chromium, local) as page:
                after = _copy_payment(page, fixture, owner, root / "restored-payment.png")
                assert after == (payment_address, compatibility_alias)
                credit = _browser_spend(page, fixture, "sponsor", password_c, recipient=owner, amount="33",
                                        vault="legacy-current", payment=(payment_address, original_qr))
                outgoing_qr = root / "outgoing-payment.png"
                outgoing, _ = _copy_payment(page, fixture, "recipient", outgoing_qr)
                latest = _browser_spend(page, fixture, owner, password_c, payment=(outgoing, outgoing_qr))
            payment = {"address": payment_address, "compatibility_identifier": compatibility_alias,
                       "copied_before_and_after_recovery": True, "original_qr_credited_after_recovery": credit,
                       "outgoing_used_verified_qr": True,
                       "bare_alias_other_chain_and_mismatched_account_refused": True}
        elif chromium is None:
            latest = _signed(rpc, fixture, "transfer", owner, {"to": "recipient", "amount": "41"},
                             (("current", password_c, "authorize"),))
        else:
            with _browser(chromium, local) as page:
                latest = _browser_spend(page, fixture, owner, password_c)
    assert _balance(fixture.ledger, owner) == (911 if payment else 878)
    assert _balance(fixture.ledger, "recipient") == 133
    assert _balance(fixture.ledger, "treasury") == (68 if payment else 59)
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
        "french_browser_spend_after_terminal_restore": chromium is not None or payment is not None,
        **({"chain_bound_payment": payment} if payment else {}),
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
    parser.add_argument("--compute-wheel", type=Path,
                        help="install the pinned Compute runtime to also qualify QR payments")
    parser.add_argument("--wallet-launchers", type=Path, nargs=2,
                        help="separately installed desktop launchers built from the same qualified wheel")
    args = parser.parse_args(argv)
    if os.name != "posix":
        parser.error("this ceremony requires the POSIX mTLS peer and interactive PTY fixture")
    with TemporaryDirectory(prefix="sovereign-key-one-journey-") as folder, ExitStack() as resources:
        root = Path(folder)
        fixture = JourneyNetwork(root, resources, compute=bool(args.compute_wheel))
        receipt = _exercise(root, fixture, args.wheel.resolve(), args.libcrypto.resolve(), args.chromium,
                            args.wallet_launchers, args.compute_wheel)
    with args.wheel.open("rb") as stream:
        fingerprint = file_digest(stream, "sha256").hexdigest()
    args.output.write_text(json.dumps({"source": args.source, "wheel_sha256": fingerprint,
                                       "scope": f"valueless native TEST on four isolated {system()} mTLS validators",
                                       "separate_desktop_launchers": bool(args.wallet_launchers),
                                       **receipt}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
