"""Interrupt local removal after the durable marker. No payments are submitted."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from cryptogenesis import wallet
from cryptogenesis.wallet_sdk import Vault
from sovereign_rc7_recovery_test.portable import MARKER, PENDING, STATE, open_directory
from check_resume import chain, head, Fixture, history, network, record


def refuse(operation, *args):
    try:
        operation(*args)
    except ValueError:
        return
    raise AssertionError("unexpected removal")


def check(root, via_sync):
    def reopen():
        open_directory(root)
        return Fixture(history, Vault(root / "portable-vault"), network=network)

    network.sync = lambda: "synced"
    verified = lambda identity: dict(chain_id=chain, id=identity, state="verified")
    history.receipt = verified
    rows = {item.identity: item for item in map(record, range(128))}
    app = reopen()
    with app._outbox_lock():
        app._persist(head, rows)
    path = app.local._network(chain)
    before = (path / STATE).read_bytes()
    selection = dict(id=record(2).identity, chain_id=chain)
    write = wallet.write_json

    def cut(location, *args, **kw):
        write(location, *args, **kw)
        if location == root / MARKER:
            raise OSError("interrupted verified removal")

    with patch.object(wallet, "write_json", side_effect=cut):
        try:
            app.forget(selection)
        except OSError as exc:
            assert str(exc) == "interrupted verified removal"
        else:
            raise AssertionError("marker write missing")
    review = reopen().overview({"account": ""})["outbox_review"]
    assert review["incomplete"] and (path / PENDING).is_file()
    refuse(reopen().forget, dict(selection, id=record(3).identity))
    history.receipt = lambda identity: None
    refuse(reopen().forget, selection)
    refuse(reopen().sync, {})
    assert (path / STATE).read_bytes() == before
    history.receipt = verified
    if via_sync:
        assert reopen().sync({}) == "synced"
    else:
        assert reopen().forget(selection) == {"id": selection["id"]}
    del rows[selection["id"]]
    assert reopen().records(chain) == rows and not (path / PENDING).exists()
    assert reopen().sync({}) == "synced" and reopen().records(chain) == rows
    refuse(reopen().forget, selection)
    print("PASS interrupted verified removal via", "sync" if via_sync else "same selection",
          "127 other records retained, missing receipt and wrong selection held")


if __name__ == "__main__":
    for refresh in (False, True):
        with TemporaryDirectory() as directory:
            check(Path(directory), refresh)
