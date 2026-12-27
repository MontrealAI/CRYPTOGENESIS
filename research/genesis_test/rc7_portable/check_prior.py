"""Exercise older portable exports against the installed indexed TEST wallet on loopback."""
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from check_portable import (ONCE, PASSWORD, PROGRAM, RENAMED, LocalWalletState, canonical,
                            connect, journey, loads, monitored, request, restore_fixture,
                            running, transaction_id, transfer)
from sovereign_rc7_recovery_test.portable import STATE


def trial(root, stack, previous, sponsored):
    net = journey.JourneyNetwork(root, stack, in_process=True, fee_sponsorship=True)
    net.deliver.clear()
    net.interrupt.set()
    chain = net.initial.chain_id
    events = stack.enter_context(monitored())
    legacy, target = root / "legacy", root / "replacement"
    with running(previous, legacy) as url:
        connect(url, net)
        restore_fixture(url, net, "sponsor")
        if sponsored:
            restore_fixture(url, net, "recipient")
            original = transfer(url, "recipient", 1, payer="sponsor")
        else:
            original = transfer(url, "sponsor", 7)
        identity = transaction_id(loads(original["envelope"]))
        lookup = dict(id=identity, chain_id=chain)
        assert request(url, "submit", original) == dict(id=identity, delivery="unknown")
        assert net.pool.receipt(identity)["state"] == "queued"
        backup = request(url, "backup", dict(name="sponsor", password=PASSWORD, chain_id=chain))

    with running(PROGRAM, target) as url:
        connect(url, net)
        result = request(url, "restore", dict(name=RENAMED, password=PASSWORD, backup=canonical(backup).decode()))
        assert result == dict(name=RENAMED, saved_payments=1)
        rival = transfer(url, "sponsor", 8, vault=RENAMED)
        assert transaction_id(loads(rival["envelope"])) != identity

    def path(directory):
        return LocalWalletState(directory / "portable-vault/local-state")._network(chain) / STATE

    # Simulate loss and stale files only on stopped, disposable copies.
    def held(directory):
        with running(PROGRAM, directory) as url:
            assert request(url, "overview", {"account": ""})["outbox_review"]["incomplete"]
            for route, data in (("submit", rival), ("submit", original), ("retry", {"id": identity}),
                                ("forget", lookup)):
                request(url, route, data, 400)
            assert events == ONCE

    saved = path(target).read_bytes()
    missing = root / "missing"
    shutil.copytree(target, missing)
    path(missing).unlink()
    held(missing)
    assert not path(missing).exists()

    with running(PROGRAM, target) as url:
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
        request(url, "submit", rival, 400)
        assert events == ONCE
        net.deliver.set()
        receipt = net.wait_receipt(identity)
        request(url, "sync", {})
        result = request(url, "verify", lookup)
        assert result["certificate"]["block_id"] == receipt["included_block"] == net.ledger.tip
        assert result["removable"] and request(url, "forget", lookup) == {"id": identity}
        assert not request(url, "overview", {"account": ""})["pending"]

    assert path(target).read_bytes() != saved
    stale = root / "stale"
    shutil.copytree(target, stale)
    path(stale).write_bytes(saved)
    held(stale)
    assert path(stale).read_bytes() == saved
    assert events == ONCE and not net.error and net.ledger.height == 2
    print("PASS", "fee sponsor" if sponsored else "sender",
          "prior encrypted export, missing and stale copies held, one POST, one certified payment")


if __name__ == "__main__":
    if not __debug__ or version("sovereign-rc7-recovery-test") != "8.8.8rc7.post2":
        raise RuntimeError("Use indexed RC7 TEST build with assertions enabled")
    prior = Path(sys.argv[1]).resolve(strict=True)
    if prior == PROGRAM.resolve() or prior.name != "sovereign-rc7-recovery":
        raise ValueError("Use the separate disposable prior build")
    for sponsored in (False, True):
        with TemporaryDirectory() as directory, ExitStack() as stack:
            trial(Path(directory), stack, prior, sponsored)
