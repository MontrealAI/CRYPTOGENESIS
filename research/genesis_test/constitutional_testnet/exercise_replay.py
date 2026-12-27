"""Run the v8.8.8 full proof regression from an authenticated clean TEST checkout."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from build_replay import HERE, REPO, construct
from replay_fixture import RUNTIME, REVIEWED_INSTRUMENT, read_reviews


def require(ok):
    if not ok:
        raise ValueError("native recovery did not reproduce the reviewed evidence")


def exercise(root, count):
    kit = root/"kit"
    manifest = construct(kit)
    require(manifest == RUNTIME)
    proof = root/"proof"
    env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(kit), str(HERE), str(REPO/"qualification/v888_evidence"))))
    def call(*args, reject=False):
        result = subprocess.run([sys.executable, "-PB", *map(str, args)], cwd=root, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900)
        if reject:
            if result.returncode != 1 or not result.stderr.decode().rstrip().endswith(reject):
                raise RuntimeError(f"expected {reject} but got {result.stderr[-500:]!r}")
            return
        if result.returncode:
            raise RuntimeError(result.stderr.decode()[-2000:])
        return json.loads(result.stdout.splitlines()[-1])

    made = call(HERE/"evolution_drill.py", proof, count)
    pins = made["pins"]
    require(pins == json.loads((proof/"pins.json").read_bytes()) and pins["height"] == count)
    require(made["succession"]["generation"] == 2 and len(made["refused"]) == 11)
    require(made["refused"][-2:] == ["original-payment-replay", "current-payment-replay"])
    require(made["reviewed_instrument"] == REVIEWED_INSTRUMENT)
    with (proof/"seals.jsonl").open("rb") as f:
        require(read_reviews(f) == (3, 4, 5, 6))
    args = ["-m", "qualification.native_archive"]
    settings = ["--origin", pins["origin"], "--trust", pins["trust"], "--receipt", pins["receipt"],
                "--cpu-seconds", 600, "--memory-mib", 512]
    path = proof/"seals.jsonl"
    state = proof/"retained"
    good = ["--sha256", pins["sha256"], "--max-blocks", count, "--max-bytes", pins["bytes"]]
    store = root/"restore"
    a = call(*args, path, "--state", state, *settings, *good, "--restore", store)
    # The second process no longer has the original path.
    offline = proof.rename(root/"offline")
    rebuilt = store/"verified"
    b = call(*args, rebuilt, "--state", rebuilt/"retained", *settings, *good, "--cold")
    for key in ("chain", "tip", "state", "sha256", "bytes", "height"):
        require(a[key] == b[key] == pins[key])
    for row in (a,b):
        require(row["full_rounds"] and row["receipt"]["height"] == 1 and row["receipt"]["id"] == pins["receipt"])
        require(row["handovers"] == 2 and row["checkpoints"] == 8 and row["supply_atoms"] == 10**18)
        require(len(row["formats"]) == 2 and 0 < row["sqlite"] < count and row["transfers"] == count-11)
    path = offline/path.name
    state = offline/state.name
    refused = 0
    if count == 20:
        def cold_deny(reason):
            nonlocal refused
            call(*args, rebuilt, "--state", rebuilt/"retained", *settings, *good, "--cold", reject=reason)
            refused += 1
        for name, reason in (("00000021.json", "ValueError: unaccounted JSON height"),
                             ("1.json", "ValueError: unaccounted JSON height"),
                             ("certified-v2.sqlite3-wal", "ValueError: unexpected store entry")):
            extra = rebuilt/name
            extra.write_bytes(b"{}")
            cold_deny(reason)
            extra.unlink()
        db = sqlite3.connect(rebuilt/"certified-v2.sqlite3")
        try:
            with db:
                db.execute("INSERT INTO seals SELECT 21,chain,parent,tip,digest,bytes,frame FROM seals LIMIT 1")
            cold_deny("ValueError: unaccounted SQLite height")
        finally:
            db.close()
    refusals = iter([
        "ValueError: archive digest mismatch",
        "ValueError: archive exceeds block budget",
        "ValueError: non-regular file or byte budget exceeded",
        "LedgerError: chained round certificate has missing or unexpected fields",
        "LedgerError: 3 distinct validator approvals are required",
        "LedgerError: invalid cryptographic signature",
        "LedgerError: direct quorum certificate requires its governed parent era",
        "ValueError: footer mismatch",
        "HistoryError: protected history checkpoint evidence is missing",
    ])
    def deny(candidate, settings2):
        nonlocal refused
        fail = root/("rejected-"+str(refused))
        call(*args, candidate, "--state", state, *settings, *settings2, "--restore", fail, reject=next(refusals))
        require(not (fail/"verified").exists())
        refused += 1
    for i, value in ((1,"f"*64), (3,count-1), (5,pins["bytes"]-1)):
        altered = good.copy()
        altered[i] = value
        deny(path, altered)
    # Small native case only. Recompute the digest after changing each record,
    # so failure must come from native validation rather than the old byte pin.
    if count == 20:
        rows = path.read_bytes().splitlines(keepends=True)
        def change(index, update):
            seal = json.loads(rows[index])
            update(seal)
            out = root/"changed.jsonl"
            raw = rows.copy()
            raw[index] = json.dumps(seal, sort_keys=True, separators=(",", ":")).encode()+b"\n"
            out.write_bytes(b"".join(raw))
            deny(out, ["--sha256", sha256(out.read_bytes()).hexdigest(), "--max-blocks", count,
                       "--max-bytes", out.stat().st_size])
        change(2, lambda s: s.pop("prevotes"))
        change(5, lambda s: s["native_block"]["certificate"].popitem())
        change(10, lambda s: s["native_block"]["certificate"].update(
            json.loads(rows[9])["native_block"]["certificate"]))
        change(15, lambda s: s.update(format=json.loads(rows[14])["format"]))
        change(-1, lambda s: s.update(height=True))
        missing = next((state/"evidence").glob("*.json"))
        missing.rename(root/"omitted.json")
        deny(path, good)
    print(json.dumps(dict(scope="isolated disposable native TEST", manifest=manifest, restored=a,
                          cold=b, refusals=refused, authority=made["succession"],
                          invalid_intents=made["refused"], live_hours=0, authorization="NONE"), sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blocks", type=int, default=20)
    a = p.parse_args()
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), a.blocks)
