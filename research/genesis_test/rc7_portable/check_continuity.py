"""Recover an interrupted reservation restore after native and portable transfers."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptogenesis import wallet
from cryptogenesis.wallet_network import WalletNetwork, profile_pin
from cryptogenesis.wallet_app import CheckpointWalletHistory, desktop_instance
from cryptogenesis.wallet_sdk import Vault
from sovereign_rc7_recovery_test.portable import MARKER, PortableWallet, open_directory
from check_portable import (PROGRAM, PASSWORD, ONCE, canonical, connect, loads, journey,
                            running, request, monitored, restore_fixture, transfer,
                            terminal_export, transaction_id)


def test(root, stack):
    net = journey.JourneyNetwork(root, stack, in_process=True, fee_sponsorship=True)
    net.deliver.clear()
    net.interrupt.set()
    events = stack.enter_context(monitored())
    chain = net.initial.chain_id
    source, middle, target = root / "original", root / "middle", root / "target"
    with running(PROGRAM.with_name("sovereign-wallet"), source) as url:
        request(url, "connect", dict(profile=net.profile, pin=profile_pin(net.profile), origin=net.origin))
        request(url, "sync", {})
        for account in ("sponsor", "recipient"):
            restore_fixture(url, net, account)
        original = transfer(url, "recipient", 1, payer="sponsor")
        identity = transaction_id(loads(original["envelope"]))
        assert request(url, "submit", original) == dict(id=identity, delivery="unknown")
    snapshot = terminal_export(source, root / "export.json")
    print("PASS stopped native export", flush=True)
    with running(PROGRAM, middle) as url:
        connect(url, net)
        packet = dict(name="middle", backup=canonical(snapshot).decode(), password=PASSWORD)
        assert request(url, "restore", packet)["saved_payments"] == 1
        refreshed = request(url, "backup", dict(name="middle", password=PASSWORD, chain_id=chain))
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
    print("PASS renamed to middle and re-exported", flush=True)
    packet = dict(name="newest", backup=canonical(refreshed).decode(), password=PASSWORD)
    open_directory(target)
    network = WalletNetwork(target / "portable-network", allow_valueless_loopback=True)
    network.configure(net.profile, profile_pin(net.profile), net.origin)
    network.sync()
    vault = Vault(target / "portable-vault")
    app = PortableWallet(CheckpointWalletHistory(network=network), vault, network=network)
    write = wallet.write_json

    def interrupt(path, *args, **kwargs):
        write(path, *args, **kwargs)
        if path == target / MARKER:
            raise OSError("interrupted after marker")

    with desktop_instance(vault.root), patch.object(wallet, "write_json", side_effect=interrupt):
        try:
            app.restore(packet)
        except OSError as err:
            assert str(err) == "interrupted after marker"
        else:
            raise AssertionError("marker was not written")
        assert not vault.list()
    print("PASS simulated interruption after durable directory marker", flush=True)

    with running(PROGRAM, target) as url:
        result = request(url, "overview", {"account": ""})
        assert not result["pending"] and result["outbox_review"]["incomplete"]
        request(url, "restore", dict(packet, name="other-name"), 400)
        request(url, "restore", dict(packet, backup=canonical(snapshot).decode()), 400)
        assert request(url, "overview", {"account": ""})["outbox_review"]["incomplete"]
        assert request(url, "restore", packet)["saved_payments"] == 1
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
        assert events == ONCE
        rival = transfer(url, "sponsor", 8, vault="newest")
        request(url, "submit", rival, 400)
        assert events == ONCE
        net.deliver.set()
        receipt = net.wait_receipt(identity)
        request(url, "sync", {})
        lookup = dict(id=identity, chain_id=chain)
        assert request(url, "verify", lookup)["certificate"]["block_id"] == receipt["included_block"]
    # The original request has an independently certified local receipt.
    # A native copy returns before removal. Only the original selection may clear it.
    with desktop_instance(vault.root):
        assert app.local.stage(chain, loads(original["envelope"])) == identity
        native = app.local._network(chain) / "pending" / (identity + ".json")
        assert native.is_file()
    # Simulate a second interruption after committing its removal to the index.
    with desktop_instance(vault.root), patch.object(wallet, "write_json", side_effect=interrupt):
        try:
            app.forget(lookup)
        except OSError as err:
            assert str(err) == "interrupted after marker"
        else:
            raise AssertionError("removal marker not reached")
        assert not native.exists()
    with running(PROGRAM, target) as url:
        assert request(url, "overview", {"account": ""})["outbox_review"]["incomplete"]
        request(url, "submit", rival, 400)
        request(url, "sync", {})
        overview = request(url, "overview", {"account": ""})
        assert not overview["pending"] and not overview["outbox_review"]["incomplete"]
        assert request(url, "verify", lookup)["certificate"]["block_id"] == receipt["included_block"]
        request(url, "submit", rival, 400)
    assert events == ONCE
    print("PASS same export restored, interrupted removal completed, one submission and one certificate", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        test(Path(tmp), stack)
