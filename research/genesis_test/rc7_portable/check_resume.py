"""Test restart at marker boundary, isolating wallet persistence from secret handling."""
from contextlib import nullcontext
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from cryptogenesis import wallet
from cryptogenesis.wallet_sdk import Vault
from cryptogenesis.codec import canonical, loads
from sovereign_rc7_recovery_test import portable
from sovereign_rc7_recovery_test.portable import MARKER, STATE, PortableWallet, Record, open_directory
from check_limits import record, PASSWORD
chain = 'a' * 96 + ':' + 'b' * 96
head = SimpleNamespace(chain_id=chain, height=1, tip=chain, genesis={}, state={}, compute_config=lambda: None)
history = SimpleNamespace(ledger=lambda: head, _load=lambda **kw: nullcontext(SimpleNamespace(ledger=head)))
network = SimpleNamespace(describe=lambda: dict(scope='research', chain_id=chain, pin='test'), gateway=None)

class Fixture(PortableWallet):

    def _unpack(self, data):
        return loads(data['backup'])

def trial(root, prior):

    def reopen():
        open_directory(root)
        vault = Vault(root / 'portable-vault')
        vault.check_backup = lambda *_: None
        vault.restore = lambda *_: None
        return Fixture(history, vault, network=network)
    app = reopen()
    old = {record(0).identity: record(0)} if prior else {}
    rows = {record(i).identity: record(i) for i in range(1, 128)}
    if prior:
        with app._outbox_lock():
            app._persist(head, old)

    def packet(entries):
        return dict(name='last', password=PASSWORD, backup=canonical(dict(vault={}, state=app._state(head, entries))).decode())
    data = packet(rows)
    write = wallet.write_json

    def interrupt(path, *a, **kw):
        write(path, *a, **kw)
        if path == root / MARKER:
            raise OSError('interrupted')
    with patch.object(wallet, 'write_json', side_effect=interrupt):
        try:
            app.restore(data)
        except OSError as e:
            assert str(e) == 'interrupted'
        else:
            raise AssertionError('no interruption')
    assert reopen().overview({'account': ''})['outbox_review']['incomplete']
    for wrong in (dict(data, name='other'), packet({record(1).identity: record(1)}), packet({})):
        try:
            reopen().restore(wrong)
        except ValueError:
            pass
        else:
            raise AssertionError('accepted unmatched restore')
    assert reopen().overview({'account': ''})['outbox_review']['incomplete']
    assert reopen().restore(data) == dict(name='last', saved_payments=127)
    assert reopen().records(chain) == {**old, **rows}
    state = app.local._network(chain) / STATE
    state.unlink()
    try:
        reopen().restore(data)
    except ValueError:
        pass
    else:
        raise AssertionError('unexpected success after deletion')
    assert not state.exists()
    print('PASS', len(old) + len(rows), 'holds after restart, older and partial inputs refused, subsequent loss refused')


def overlap(root, prior, location):
    """Exercise metadata persistence with a synthetic native inventory."""
    open_directory(root)
    app = Fixture(history, Vault(root / "portable-vault"), network=network)
    app.vault.check_backup = lambda *_: None
    app.vault.restore = lambda *_: None
    rows = {r.identity: r for r in map(record, range(128))}
    local = {i: Record(i, r.slots, location) for i, r in rows.items()}
    if prior:
        with app._outbox_lock():
            app._persist(head, rows)
    incoming = {} if prior else rows
    data = dict(name="copy", password=PASSWORD,
                backup=canonical(dict(vault={}, state=app._state(head, incoming))).decode())
    with patch.object(portable, "inventory", return_value=local):
        assert app.restore(data)["saved_payments"] == len(incoming)
        assert app.records(chain) == local
        if location != "pending":
            try:
                app.forget(dict(chain_id=chain, id=record(0).identity))
            except ValueError:
                pass
            else:
                raise AssertionError("interrupted native row was removed")
    # With the simulated local inventory gone, all imported IDs must still exist.
    open_directory(root)
    reopened = Fixture(history, Vault(root / "portable-vault"), network=network)
    assert reopened.records(chain) == rows
    assert len({actor for row in rows.values() for actor, _ in row.slots}) == 256
    print("PASS", location, "earlier" if prior else "new", "128 overlapping holds after native loss")


if __name__ == '__main__':
    for prior in (False, True):
        with TemporaryDirectory() as directory:
            trial(Path(directory), prior)
        for location in ("pending", "linked", "staged"):
            with TemporaryDirectory() as directory:
                overlap(Path(directory), prior, location)
