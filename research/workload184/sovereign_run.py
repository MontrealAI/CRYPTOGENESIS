"""Installed, fresh four-process native TEST network per run. No production peers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns, sleep
from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native

from plan import NS, SEEDS, ROLES, schedule, native_actions, deliver
from repro import verify, check_start, check_step
from resources import Meter


def genesis_material():
    crypto = StandardCrypto()
    seats = tuple(f"validator-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    people = (*ROLES, "collector")
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in (*people,*seats,*governors)}
    p = {name: ledger.make_policy(k.values()) for name, k in keys.items()}
    genesis = ledger.make_genesis(
        {name: {"policy": p[name], "balance": 100000} for name in people}, {name: p[name] for name in seats},
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        native_asset={"symbol": "TEST", "decimals": 0}, governors={name:p[name] for name in governors},
        native_fees={"collector": "collector", "transfer": 2, "registration": 5},
        native_compute={"profile":native.PROFILE, "base_fee":2, "fuel_price":1})
    return StandardNativeLedger(genesis, crypto), seats, keys


def write(path, row):
    path.write_text(json.dumps(row, separators=(",",":"),sort_keys=True)+"\n")


def run(seed, arm, out, wheel):
    from importlib.metadata import distribution
    package = distribution("cryptogenesis-omega")
    if not Path(ledger.__file__).resolve().is_relative_to(Path(package.locate_file("")).resolve()):
        raise ValueError("run from an isolated wheel installation")
    from zipfile import ZipFile
    with ZipFile(wheel) as z:
        for path in z.namelist():
            if ".dist-info/" not in path and z.read(path) != Path(package.locate_file(path)).read_bytes():
                raise ValueError("installed file mismatch: " + path)
    selected = LiveNetwork
    if arm == "candidate":
        from qualification.coalesced_live import CoalescedLiveNetwork
        selected = CoalescedLiveNetwork
    out.mkdir(mode=0o700)
    first, seats, keys = genesis_material()
    rows = schedule(seed)
    (out/"genesis.json").write_bytes(canonical(first.genesis))
    balances, jobs = check_start(first.genesis), {}
    reader = StandardNativeLedger(first.genesis, StandardCrypto())
    with TemporaryDirectory() as tmp:
        root = Path(tmp)/"peers"
        with selected(root, first, {k:keys[k] for k in seats}, tls=True, governed=True) as net:
            net.start(seats)
            meter = Meter(root, [net.members[k].pid for k in seats])
            meter.start()
            zero = monotonic_ns()
            with (out/"seals.jsonl").open("xb") as stream:
                for row in rows:
                    delay = zero + row["due_ns"] - monotonic_ns()
                    if delay > 0:
                        sleep(delay/NS)
                    row.update(sent_ns=monotonic_ns()-zero, heights=[], offchain_ns=0, steps_ns=[])
                    for step in native_actions(row):
                        actor, action, data = step
                        kind, payload = ("transfer", data) if action=="transfer" else ("compute", {"action":action,"input":data})
                        body = net.ledger.transaction(kind, actor, payload)
                        item = ledger.envelope(body, wallet.sign_message(first.crypto, keys[actor], ledger.tx_message(body)))
                        admission = submit(root/seats[0], item, standard=True)
                        if not admission["accepted"] or admission["duplicate"]:
                            raise ValueError(("unexpected admission", admission))
                        seal = net.collect(net.ledger.height+1, seats)
                        reader = check_step(reader, seal, step, balances, jobs)
                        if reader.tip != net.ledger.tip:
                            raise ValueError("reader fork")
                        row["heights"].append(reader.height)
                        stream.write(canonical(seal)+b"\n")
                        stream.flush()
                        row["steps_ns"].append(monotonic_ns()-zero)
                        if row["kind"] == "paid" and action=="job_commission":
                            row["offchain_ns"] = deliver(row)
                    row["final_ns"] = monotonic_ns()-zero
                    write(out/"partial.json", rows)
                    print(arm,seed,row["id"],reader.height,round(row["final_ns"]/NS,3),flush=True)
            resources = meter.end()
            if arm == "candidate":
                resources["transport"] = net.measurements()
    write(out/"receipt.json", dict(seed=seed, rows=rows, tip=reader.tip, arm=arm,
             wheel=hashlib.sha256(wheel.read_bytes()).hexdigest(), provider=first.crypto.version))
    (out/"partial.json").unlink()
    recovery = Meter(out)
    recovery.start()
    check = verify(out)
    resources["cold_replay"] = recovery.end()
    resources["public_history_bytes"] = sum((out/k).stat().st_size for k in ("genesis.json","seals.jsonl"))
    write(out/"readback.json",check)
    write(out/"resources.json",resources)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("seed", choices=SEEDS)
    p.add_argument("arm", choices=("baseline","candidate"))
    p.add_argument("out", type=Path)
    p.add_argument("wheel", type=Path)
    run(**vars(p.parse_args()))
