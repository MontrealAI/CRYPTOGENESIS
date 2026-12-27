"""Run only the disposable custody rehearsal in a new temporary directory."""
import argparse
import json
from multiprocessing import get_context
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from time import monotonic

from . import custody as c


def child(root, key, active):
    worker = get_context("spawn").Process(target=c.supervise, args=(root, key, active, 1))
    worker.start()
    worker.join(90)
    if worker.is_alive():
        worker.terminate()
        worker.join()
        raise TimeoutError("TEST")
    c.require(worker.exitcode == 0)


def drill():
    start = monotonic()
    key = c.AESGCM.generate_key(bit_length=256)
    with TemporaryDirectory(prefix="isolated-test-") as path:
        root = Path(path).resolve()
        c.provision(root, key)
        c.reserve_once(root, key, "source")
        child(root, key, "source")
        old = c.observe(root, key, "source")
        rmtree(root/"source")
        c.recover(root, key, "replacement-1")
        c.require(c.observe(root, key, "replacement-1") == old)
        child(root, key, "replacement-1")
        new = c.observe(root, key, "replacement-1")
        first, second = (entry["checkpoint"]["statement"] for entry in (old, new))
        c.require(new["policy"] == old["policy"] and new["journal"] == old["journal"] == {"2": c.REQUEST})
        c.require(new["generation"] == 3 and second["issued_at"] > first["issued_at"])
        c.require(all(first[k] == second[k] for k in ("chain_id", "height", "block_id", "state_root")))
        return dict(scope=c.DOMAIN, live=False, policy_sha256=c.fingerprint(new["policy"]),
                    checkpoint_sha256=[c.fingerprint(e["checkpoint"]) for e in (old, new)],
                    issued_at=[first["issued_at"], second["issued_at"]], elapsed_seconds=round(monotonic()-start, 3),
                    approvals=[len(e["checkpoint"]["approvals"]) for e in (old, new)],
                    journal=new["journal"], recovery_generation=new["generation"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Isolated TEST recovery / Reprise TEST isolée")
    parser.add_argument("--fr", action="store_true")
    fr = parser.parse_args().fr
    print("Essai isolé avec des témoins temporaires. Aucun réseau actif." if fr else
          "Isolated drill with temporary witnesses. No live network.", flush=True)
    result = drill()
    print(json.dumps(result, sort_keys=True))
    print("Reprise vérifiée. Deux témoins sur trois. Aucune nouvelle demande." if fr else
          "Recovery verified. Two of three witnesses. No request retried.")
