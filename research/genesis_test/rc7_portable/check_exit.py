"""Stop a disposable Linux TEST wallet at each reservation file boundary.

Run with the installed post4 companion and its probes using python -Bu check_exit.py.
The network, vault and receipt are fixtures. File I/O, parent-directory sync,
outbox locking and process termination are real. No signatures or requests.
"""
from contextlib import nullcontext
from itertools import product
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis.codec import canonical
from cryptogenesis.wallet_sdk import Vault
from sovereign_rc7_recovery_test.portable import open_directory, MARKER, PENDING, STATE
from check_resume import PASSWORD, Fixture, record


def interrupt_at(point, edge):
    """Stop the child process only. Never signal another process or group."""
    old_replace, old_unlink = os.replace, os.unlink

    def cut(target, phase):
        if target == point and phase == edge:
            os.kill(os.getpid(), signal.SIGKILL)

    def replace(source, destination, *args, **kwargs):
        target = Path(destination).name
        cut(target, "before")
        old_replace(source, destination, *args, **kwargs)
        cut(target, "after")

    def unlink(path, *args, **kwargs):
        clearing = Path(path).name == PENDING
        if clearing:
            cut("clear", "before")
        old_unlink(path, *args, **kwargs)
        if clearing:
            cut("clear", "after")

    os.replace, os.unlink = replace, unlink


def scenario(root, number, operation, point, edge, stage):
    chain = f"{number:096x}" + ":" + "b" * 96
    head = SimpleNamespace(chain_id=chain, height=1, tip=chain, genesis={}, state={}, compute_config=lambda: None)
    history = SimpleNamespace(ledger=lambda: head, _load=lambda **kw: nullcontext(SimpleNamespace(ledger=head)),
                              receipt=lambda identity: dict(chain_id=chain, id=identity, state="verified"))
    network = SimpleNamespace(describe=lambda: dict(scope="research", chain_id=chain, pin="test"),
                              gateway=None, sync=lambda: "synced")
    open_directory(root)
    app = Fixture(history, Vault(root / "portable-vault"), network=network)
    app.vault.check_backup = lambda *_: None
    app.vault.restore = lambda *_: None
    rows = {r.identity: r for r in map(record, range(number * 128, number * 128 + 128))}
    item = next(iter(rows))
    other = {k: r for k, r in rows.items() if k != item}
    existing = {"initial": {}, "add": other, "forget": rows}[operation]
    final = other if operation == "forget" else rows
    packet = dict(name="demo", password=PASSWORD, backup=canonical(dict(vault={}, state=app._state(head, rows))).decode())

    def run():
        if operation == "forget":
            app.forget(dict(id=item, chain_id=chain))
        else:
            app.restore(packet)

    if stage == "die":
        if existing:
            with app._outbox_lock():
                app._persist(head, existing)
        interrupt_at(point, edge)
        run()
        raise AssertionError("expected file boundary not reached")

    if stage == "recover":
        midway = (point == MARKER and edge == "after") or (point == STATE and edge == "before")
        pre = point == PENDING or (point == MARKER and edge == "before")
        assert app.overview({"account": ""})["outbox_review"]["incomplete"] == midway
        if not midway:
            assert app.records(chain) == (existing if pre else final)
        if operation == "forget" and midway:
            app.sync({})
        elif operation != "forget" or pre:
            run()
    assert app.records(chain) == final
    assert not app.overview({"account": ""})["outbox_review"]["incomplete"]
    assert all(len(row.slots) == 2 for row in final.values())


def main():
    if sys.platform != "linux" or not __debug__:
        raise RuntimeError("Use Linux TEST with assertions enabled")
    os.umask(0o077)
    if len(sys.argv) > 1:
        # All workers operate inside an otherwise empty temporary directory.
        return scenario(Path.cwd(), int(sys.argv[1]), *sys.argv[2:])
    n = 0
    for op in ("initial", "add", "forget"):
        for point, edge in product((PENDING, MARKER, STATE, "clear"), ("before", "after")):
            with TemporaryDirectory() as work:
                cmd = [sys.executable, "-Bu", str(Path(__file__).resolve()), str(n), op, point, edge]
                stopped = subprocess.run(cmd + ["die"], cwd=work, timeout=30)
                assert stopped.returncode == -signal.SIGKILL, (op, point, edge)
                for stage in ("recover", "verify"):
                    subprocess.run(cmd + [stage], cwd=work, timeout=30, check=True)
                n += 1
        print("PASS", op, "8 abrupt exits and two fresh reopenings each")
    print("PASS", n, "cuts", n * 128, "payment IDs", n * 256, "synthetic actor labels", n * 3, "processes")


if __name__ == "__main__":
    main()
