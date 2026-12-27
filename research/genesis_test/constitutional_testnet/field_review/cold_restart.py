"""Synthetic TEST only. Separate process recovery with no parent-held key.

One trusted Linux filesystem, OS identity and lock domain. Neither cloud custody
nor a defense against restoring the entire machine to an old image.
"""
import json
from multiprocessing import get_context
import os
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory

import lab_custody as c

CTX = get_context("spawn")
REPLACEMENT = "replacement-1"


def _open_store(root, store):
    c.private(root)
    c.private(store)
    c.require(root.parent == store.parent and root != store)
    path = store / "disposable.json"
    info = path.lstat()
    c.require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
              and info.st_uid == os.geteuid() and info.st_nlink == 1)
    record = c.read(path)
    c.require(isinstance(record, dict) and set(record) == {"domain", "key"}
              and record["domain"] == c.DOMAIN and isinstance(record["key"], str))
    key = bytes.fromhex(record["key"])
    c.require(len(key) == 32)
    return key


def _bootstrap(root, store):
    # Generates this run's random material inside the worker only.
    root.mkdir(mode=0o700)
    store.mkdir(mode=0o700)
    c.wallet.sync_directory(root.parent)
    key = c.AESGCM.generate_key(bit_length=256)
    c.wallet.write_json(store / "disposable.json", dict(domain=c.DOMAIN, key=key.hex()))
    c.wallet.sync_directory(store)
    c.require(_open_store(root, store) == key)
    c.provision(root, key)
    c.reserve_once(root, key, "source")
    c.supervise(root, key, "source", 1)
    before = c.observe(root, key, "source")
    c.require(before["generation"] == 2 and before["journal"] == {"2": c.REQUEST})
    # Public fingerprint only. This is a consistency check, not an independent pin.
    c.wallet.write_json(store / "receipt.json", {"before": c.fingerprint(before)})


def _restore(root, store):
    c.require(not os.path.lexists(root / "source"))
    key = _open_store(root, store)
    before = c.observe(root, key, "backup")
    c.require(before["generation"] == 2 and before["journal"] == {"2": c.REQUEST}
              and c.read(store / "receipt.json") == {"before": c.fingerprint(before)})
    c.require(c.recover(root, key, REPLACEMENT) == 2)
    c.require(c.observe(root, key, REPLACEMENT) == before)
    c.supervise(root, key, REPLACEMENT, 1)
    after = c.observe(root, key, REPLACEMENT)
    c.require(after["generation"] == 3 and after == c.observe(root, key, "backup"))
    c.require(all(before[k] == after[k] for k in ("chain", "policy", "journal")))
    checkpoints = [obs["checkpoint"] for obs in (before, after)]
    first, second = (cp["statement"] for cp in checkpoints)
    c.require(first["issued_at"] < second["issued_at"] < first["valid_until"])
    c.require(all(first[k] == second[k] for k in ("chain_id", "height", "block_id", "state_root")))
    c.require(all(len(cp["approvals"]) == 2 and
                  all(len(v) == 2 for v in cp["approvals"].values()) for cp in checkpoints))
    c.wallet.write_json(store / "result.json", {
        "scope": c.DOMAIN, "live": False, "authorization": "NONE",
        "generation": after["generation"], "journal": after["journal"],
        "checkpoints": [c.fingerprint(cp) for cp in checkpoints],
        "issued_at": [first["issued_at"], second["issued_at"]],
        "approvals": [len(cp["approvals"]) for cp in checkpoints],
    })


def _invoke(task, root, store):
    try:
        os.umask(0o077)
        task(root, store)
    except Exception:
        # Never emit underlying state, keys or exception text.
        raise SystemExit(78) from None


def _run(task, root, store):
    worker = CTX.Process(target=_invoke, args=(task, root, store))
    worker.start()
    worker.join(90)
    if worker.is_alive():
        worker.kill()
        worker.join()
        raise TimeoutError("disposable recovery held")
    return worker.exitcode


def _stopped_restart(root, store):
    c.tick(root, _open_store(root, store), REPLACEMENT)


def drill():
    with TemporaryDirectory(prefix="cold-disposable-") as folder:
        base = Path(folder).resolve()
        root, store = base / "work", base / "private-store"
        c.require(_run(_bootstrap, root, store) == 0)
        # Bootstrap process is gone. Remove only this run's synthetic source.
        shutil.rmtree(root / "source")
        c.wallet.sync_directory(root)
        c.require(_run(_restore, root, store) == 0)
        result = c.read(store / "result.json")
        anchor = root / "guard" / "anchor.json"
        prior = anchor.read_bytes()
        (root / "guard" / "STOP").touch(mode=0o600, exist_ok=False)
        c.wallet.sync_directory(root / "guard")
        c.require(_run(_stopped_restart, root, store) == 78 and anchor.read_bytes() == prior)
        return dict(result, stop_restart_refused=True)


if __name__ == "__main__":
    print(json.dumps(drill(), sort_keys=True))
