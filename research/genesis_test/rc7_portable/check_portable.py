"""Run the installed TEST companion against disposable native loopback networks."""
from base64 import b64decode, b64encode
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import backup as native_backup
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import reserved_nonces, transaction_id
from cryptogenesis.wallet_local import LocalWalletState
from cryptogenesis.wallet_sdk import Vault
from sovereign_rc7_recovery_test.portable import STATE, open_directory
from qualification import wallet_journey as journey
from check_console import connect, monitored, request, running


PROGRAM = Path(sys.executable).parent / "sovereign-rc7-recovery"
PASSWORD = b64encode(journey.PASSPHRASE.encode()).decode()
WRONG = b64encode((journey.PASSPHRASE + "-wrong").encode()).decode()
RENAMED = "replacement-vault"
ONCE = [("POST", "/v1/transactions")]


def transfer(url, actor, amount, *, vault=None, payer=None):
    values = dict(to="treasury", amount=str(amount))
    roles = [dict(vault=vault or actor, password=PASSWORD, purpose="authorize")]
    if payer:
        values["fee_sponsor"] = payer
        roles.append(dict(vault=payer, password=PASSWORD, purpose="sponsor"))
    plan = request(url, "prepare", dict(operation="transfer", actor=actor, input=values))
    review = dict(request=plan["request"], approval=plan["review"]["approval"])
    signed = request(url, "sign", dict(review, credentials=roles))
    result = request(url, "assemble", dict(review, fragments=[signed["fragments"]]))
    assert result["id"] == transaction_id(loads(result["envelope"]))
    return {"envelope": result["envelope"]}


def restore_fixture(url, net, account):
    # Ordinary native key backups remain usable for these new TEST identities.
    data = dict(backup=canonical(net.backup(account)).decode(), password=PASSWORD, name=account)
    assert request(url, "restore", data)["name"] == account
    request(url, "track", {"account": account})


def corrupt(snapshot):
    modified = loads(canonical(snapshot))
    sealed = modified["sealed"]
    body = bytearray(b64decode(sealed["ciphertext"], validate=True))
    body[len(body) // 2] ^= 1
    sealed["ciphertext"] = b64encode(body).decode()
    return canonical(modified).decode()


def check_unchanged(url, expected=()):
    report = request(url, "overview", {"account": ""})
    assert not report["vaults"] and report["pending"] == list(expected) and not report["outbox_review"]["incomplete"]


def terminal_export(source, destination):
    """Feed a disposable phrase only to a real no-echo terminal."""
    import os
    import pty
    import subprocess
    import termios
    from time import monotonic, sleep

    attach = ("import fcntl, os, sys, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0); "
              "os.execv(sys.argv[1], sys.argv[1:])")
    args = [sys.executable, "-ISc", attach, str(PROGRAM), "--export-from", str(source),
            "--vault", "sponsor", "--output", str(destination)]
    master, slave = pty.openpty()
    try:
        with subprocess.Popen(args, stdin=slave, stdout=slave, stderr=slave, start_new_session=True) as proc:
            try:
                deadline = monotonic() + 40
                while termios.tcgetattr(slave)[3] & termios.ECHO:
                    assert proc.poll() is None and monotonic() < deadline, "no private passphrase prompt"
                    sleep(.02)
                os.write(master, journey.PASSPHRASE.encode() + b"\n")
                assert proc.wait(timeout=60) == 0, "terminal TEST export failed"
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=10)
    finally:
        os.close(master)
        os.close(slave)
    info = destination.lstat()
    assert destination.is_file() and not destination.is_symlink() and info.st_nlink == 1
    assert info.st_mode & 0o077 == 0
    return loads(destination.read_bytes())


def trial(root, stack, sponsored, native=False):
    net = journey.JourneyNetwork(root, stack, in_process=True, fee_sponsorship=True)
    net.deliver.clear()
    net.interrupt.set()
    chain = net.initial.chain_id
    events = stack.enter_context(monitored())
    source, target = root / "original", root / "replacement"
    source_program = PROGRAM.with_name("sovereign-wallet") if native else PROGRAM
    with running(source_program, source) as url:
        if native:
            from cryptogenesis.wallet_network import profile_pin
            request(url, "connect", dict(profile=net.profile, pin=profile_pin(net.profile), origin=net.origin))
            request(url, "sync", {})
        else:
            connect(url, net)
        restore_fixture(url, net, "sponsor")
        if sponsored:
            restore_fixture(url, net, "recipient")
            original = transfer(url, "recipient", 1, payer="sponsor")
        else:
            original = transfer(url, "sponsor", 7)
        item = loads(original["envelope"])
        identity = transaction_id(item)
        named = {"id": identity}
        lookup = dict(named, chain_id=chain)
        assert request(url, "submit", original) == dict(named, delivery="unknown")
        assert net.pool.receipt(identity)["state"] == "queued"
        if not native:
            export = dict(name="sponsor", chain_id=chain, password=PASSWORD)
            request(url, "backup", {"name": "sponsor"}, 400)
            request(url, "backup", dict(export, chain_id=chain[::-1]), 400)
            request(url, "backup", dict(export, password=WRONG), 400)
            snapshot = request(url, "backup", export)
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
        assert events == ONCE

    if native:
        snapshot = terminal_export(source, root / "terminal-export.json")
        print("PASS native RC7 offline export with a private terminal")
    assert set(snapshot) == {"schema", "sealed"}
    encoded = canonical(snapshot).decode()
    assert all(value not in encoded for value in
               (chain, identity, '"sponsor"', '"recipient"', '"envelope"', "PRIVATE KEY",
                journey.PASSPHRASE, PASSWORD, original["envelope"]))
    # Even the authenticated inner snapshot carries only reservation metadata
    # and the existing encrypted vault. No signed wire data is portable.
    packet = native_backup._open(snapshot["sealed"], journey.PASSPHRASE)
    slots = [list(pair) for pair in sorted(reserved_nonces(item["body"]))]
    assert set(packet) == {"schema", "state", "vault"}
    assert packet["state"]["payments"] == [{"id": identity, "slots": slots}]
    assert packet["vault"]["ciphertext"]
    assert all(key not in canonical(packet) for key in (b'"signatures"', b'"private_pem"', b'"envelope"'))

    source_file = LocalWalletState(source / ("vault" if native else "portable-vault") / "local-state")._network(chain) / "pending" / (identity + ".json")
    retained = canonical(item) + b"\n"
    assert source_file.read_bytes() == retained
    restore = dict(name=RENAMED, backup=encoded, password=PASSWORD)
    if not sponsored:
        # Same account labels, a different independently pinned native chain.
        other = journey.JourneyNetwork(root / "other", stack, in_process=True, fee_sponsorship=True)
        assert other.initial.chain_id != chain
        with running(PROGRAM, root / "wrong-chain") as url:
            connect(url, other)
            request(url, "restore", restore, 400)
            check_unchanged(url)

    prior = []
    if native:
        # Model a replacement that already retains exactly this signed payment.
        open_directory(target)
        local = LocalWalletState(Vault(target / "portable-vault").root / "local-state")
        prior = [local.stage(chain, item)]
        pending_file = local._network(chain) / "pending" / (identity + ".json")
        indexed = local._network(chain) / STATE
    with running(PROGRAM, target) as url:
        connect(url, net)
        check = dict(account="sponsor", chain_id=chain, password=PASSWORD, backup=encoded)
        checked = request(url, "check-backup", check)
        assert checked["status"] == "spending" and checked["saved_payments"] == 1
        check_unchanged(url, prior)
        for invalid in (dict(backup=corrupt(snapshot)), dict(password=WRONG)):
            for route, data in (("check-backup", check), ("restore", restore)):
                error = request(url, route, {**data, **invalid}, 400)
                assert all(v not in canonical(error).decode() for v in
                           (chain, identity, str(root), PASSWORD, WRONG, journey.PASSPHRASE))
            check_unchanged(url, prior)
        assert request(url, "restore", restore) == dict(name=RENAMED, saved_payments=1)
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
        assert events == ONCE

    if native:
        assert loads(indexed.read_bytes())["payments"] == packet["state"]["payments"]
        assert pending_file.read_bytes() == retained
        pending_file.unlink()  # Lose the native copy only while the wallet is stopped.

    # Close abruptly, then reload the managed follower and restored outbox from disk.
    with running(PROGRAM, target) as url:
        report = request(url, "overview", {"account": "sponsor"})
        assert report["vaults"] == [RENAMED] and report["pending"] == [identity]
        assert report["outbox_review"] == dict(imported=[identity], interrupted=[], incomplete=False)
        restored = LocalWalletState(target / "portable-vault/local-state")._network(chain) / "pending"
        assert not restored.exists() or not any(restored.iterdir())
        contender = transfer(url, "sponsor", 8, vault=RENAMED)
        rival = loads(contender["envelope"])
        assert transaction_id(rival) != identity
        assert set(reserved_nonces(rival["body"])) <= set(reserved_nonces(item["body"]))
        for route, data in (("submit", original), ("submit", contender), ("retry", named), ("forget", lookup)):
            request(url, route, data, 400)
        assert request(url, "verify", lookup) == dict(certificate=None, gateway_report=None, removable=False)
        assert net.pool.receipt(transaction_id(rival)) is None
        assert events == ONCE
        net.deliver.set()
        receipt = net.wait_receipt(identity)
        assert request(url, "verify", lookup)["certificate"] is None
        request(url, "sync", {})
        result = request(url, "verify", lookup)
        assert result["removable"] and result["certificate"]["block_id"] == receipt["included_block"]
        assert request(url, "retry", named) == dict(named, delivery="verified")
        if not native:
            assert request(url, "forget", lookup) == named
            assert not request(url, "overview", {"account": ""})["pending"]
            request(url, "submit", contender, 400)
    if native:
        # The missing file returns after settlement. One verified removal clears both.
        assert local.stage(chain, item) == identity
        with running(PROGRAM, target) as url:
            assert request(url, "verify", lookup)["removable"]
            assert request(url, "forget", lookup) == named
            assert not request(url, "overview", {"account": ""})["pending"]
            request(url, "submit", contender, 400)
        assert not pending_file.exists() and loads(indexed.read_bytes())["payments"] == []
        print("PASS overlapping native and imported holds, restart after native loss, verified dual removal")
    assert events == ONCE and net.ledger.height == 2 and not net.error
    assert source_file.read_bytes() == retained
    print("PASS", "fee sponsor" if sponsored else "sender",
          "encrypted recovery, renamed vault, restart, one POST, no receipt queries, certified removal", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for sponsored, native in ((False, False), (True, False), (True, True)):
        with TemporaryDirectory() as directory, ExitStack() as resources:
            trial(Path(directory), resources, sponsored, native)
