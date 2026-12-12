"""Separate four-validator escrow restart control. Emits only public genesis, seals and outcome data."""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import distribution
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
from zipfile import ZipFile, ZIP_DEFLATED

import psutil

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest, loads
from qualification.distributed_peer import leader
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native


ROLES = tuple(f"validator-{i}" for i in range(4))
GOVERNORS = tuple(f"governor-{i}" for i in range(4))
ACCOUNTS = ("member", "worker", "reviewer", "arbiter", "collector")
JOB = "restart-escrow"
TERMS = {"job": JOB, "worker": "worker", "reviewer": "reviewer", "arbiter": "arbiter",
         "amount": 20, "expires": 40, "spec": digest("workload184-test-restart", JOB)}
STEPS = [("member", "job_commission", TERMS), ("worker", "job_cancel", {"job": JOB})]
RESTORED = leader(ROLES, 0, 2)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def material():
    crypto = StandardCrypto()
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in (*ROLES, *GOVERNORS, *ACCOUNTS)}
    policies = {name: ledger.make_policy(k.values()) for name, k in keys.items()}
    genesis = ledger.make_genesis(
        {name: {"policy": policies[name], "balance": 10_000} for name in ACCOUNTS},
        {name: policies[name] for name in ROLES},
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        native_asset={"symbol": "TEST", "decimals": 0},
        governors={name: policies[name] for name in GOVERNORS},
        native_fees={"collector": "collector", "transfer": 2, "registration": 5},
        native_compute={"profile": native.PROFILE, "base_fee": 2, "fuel_price": 1})
    return StandardNativeLedger(genesis, crypto), keys


def check(chain, seal, height):
    actor, action, data = STEPS[height - 1]
    block = seal["native_block"]
    item, = block["body"]["transactions"]
    require(item["body"]["actor"] == actor and item["body"]["kind"] == "compute"
            and item["body"]["payload"] == {"action": action, "input": data, "fee": 2}, "unexpected action")
    require(chain.quorum == 3 and set(item["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS)
            and all(set(v) == set(ledger.PQ_ONLY_ALGORITHMS) for v in block["certificate"].values()),
            "signature route differs")
    if height == 2:
        require(seal["proposal"]["validator"] == RESTORED and seal["proposal"]["round"] == 0,
                "replacement process did not propose the refund")
    chain = verify_certified(chain, seal)
    require(chain.height == height, "wrong height")
    balances = {k: v["balance"] for k, v in chain.state["accounts"].items()}
    expected = dict.fromkeys(ACCOUNTS, 10_000)
    expected.update(member=9978 if height == 1 else 9998, worker=10_000 if height == 1 else 9998,
                    collector=10_000 + height * 2)
    records = chain.state["compute"]["jobs"]
    require(balances == expected and set(records) == {JOB}, "ownership mismatch")
    job = records[JOB]
    require(job["sponsor"] == "member" and job["worker"] == "worker" and job["amount"] == 20
            and job["spec"] == TERMS["spec"] and sum(balances.values()) + job["escrow"] == 50_000
            and (job["status"], job["escrow"], job["reason"]) == (
                ("open", 20, None) if height == 1 else ("refunded", 0, "worker-cancelled")), "escrow mismatch")
    return chain, {"tip": chain.tip, "state_root": chain.state_commitment(), "balances": balances,
                   "escrow": job["escrow"], "status": job["status"], "reason": job["reason"]}


def replay(genesis, seals):
    require(genesis["native_asset"] == {"symbol": "TEST", "decimals": 0}
            and genesis["launch_profile"] == ledger.PQ_ONLY_LAUNCH_PROFILE
            and set(genesis["validators"]) == set(ROLES)
            and {k: r["balance"] for k, r in genesis["accounts"].items()} == dict.fromkeys(ACCOUNTS, 10_000)
            and len(seals) == 2, "wrong input profile")
    reader = StandardNativeLedger(genesis, StandardCrypto())
    states = []
    for height, seal in enumerate(seals, 1):
        reader, view = check(reader, seal, height)
        states.append(view)
    try:
        verify_certified(reader, seals[-1])
    except ledger.LedgerError:
        return states
    raise ValueError("repeated refund seal accepted")


def send(network, keys, who, height):
    actor, action, data = STEPS[height - 1]
    body = network.ledger.transaction("compute", actor, {"action": action, "input": data})
    envelope = ledger.envelope(body, wallet.sign_message(network.ledger.crypto, keys[actor], ledger.tx_message(body)))
    receipt = submit(network.root / who, envelope, standard=True)
    require(receipt["accepted"] and not receipt["duplicate"], "failed intake")
    network.collect(height, ROLES)
    seal = network.fetch(RESTORED, f"/certified/{height}")
    require(seal["native_block"]["body"]["transactions"] == [envelope], "changed request")
    return seal


def mark(network=None):
    # Include the controller, all running validator processes and reaped
    # children. The killed process moves into children_user/children_system.
    t = os.times()
    seconds = t.user + t.system + t.children_user + t.children_system
    if network:
        for process in network.members.values():
            child = psutil.Process(process.pid).cpu_times()
            seconds += child.user + child.system
    return monotonic_ns(), seconds


def elapsed(start, end):
    return {"wall_ns": end[0] - start[0], "cpu_ms": round((end[1] - start[1]) * 1000)}


def run(arm, wheel, out):
    package = distribution("cryptogenesis-omega")
    require(Path(ledger.__file__).resolve().is_relative_to(Path(package.locate_file("")).resolve()), "wrong install")
    with ZipFile(wheel) as archive:
        for path in archive.namelist():
            if ".dist-info/" not in path:
                require(archive.read(path) == Path(package.locate_file(path)).read_bytes(), "wheel mismatch")
        require(("qualification/coalesced_live.py" in archive.namelist()) == (arm == "candidate"), "wrong arm")
    selected = LiveNetwork
    if arm == "candidate":
        from qualification.coalesced_live import CoalescedLiveNetwork
        selected = CoalescedLiveNetwork
    chain, keys = material()
    with TemporaryDirectory() as scratch:
        with selected(Path(scratch) / "peers", chain, {v: keys[v] for v in ROLES},
                      tls=True, governed=True) as net:
            net.start(ROLES)
            start = mark(net)
            before = send(net, keys, ROLES[0], 1)
            _, opening = check(StandardNativeLedger(chain.genesis, StandardCrypto()), before, 1)
            require(net.ledger.tip == opening["tip"], "incorrect opening tip")
            interrupt = mark(net)
            retired_pid = net.stop(RESTORED, graceful=False)
            net.start([RESTORED])
            status = net.status(RESTORED, 1)
            require(status["pid"] != retired_pid and status["active"] and status["height"] == 1
                    and status["initial_height"] == 1 and status["store_height"] == 1
                    and status["tip"] == opening["tip"], "restart did not recover the persisted funded tip")
            recovered = net.fetch(RESTORED, "/certified/1")
            reader, view = check(StandardNativeLedger(chain.genesis, StandardCrypto()), recovered, 1)
            require(before == recovered and view == opening, "funding changed across restart")
            restored = mark(net)
            cancelled = send(net, keys, RESTORED, 2)
            reader, terminal = check(reader, cancelled, 2)
            require(reader.tip == net.ledger.tip, "refund tip disagreement")
            finished = mark(net)
    seals = [recovered, cancelled]
    cold = mark()
    require(replay(chain.genesis, seals) == [opening, terminal], "cold replay disagreement")
    cold_time = elapsed(cold, mark())
    data = {"genesis.json": canonical(chain.genesis), "h1.json": canonical(recovered), "h2.json": canonical(cancelled)}
    summary = {"format": "workload184-restart-v1", "arm": arm, "role": RESTORED,
               "new_process": True, "opening_unchanged": True, "duplicate_refund_seal_rejected": True,
               "restored_height": status["initial_height"], "outcomes": [opening, terminal],
               "cpu_affinity": sorted(os.sched_getaffinity(0)), "openssl": chain.crypto.version,
               "sha256": {k: sha256(v).hexdigest() for k, v in data.items()},
               "source": sha256(Path(__file__).read_bytes()).hexdigest(),
               "wheel": sha256(wheel.read_bytes()).hexdigest(), "restart_through_readback": elapsed(interrupt, restored),
               "fund_through_verified_refund": elapsed(start, finished), "cold_replay": cold_time}
    with ZipFile(out, "x", compression=ZIP_DEFLATED) as archive:
        for name, content in data.items():
            archive.writestr(name, content)
        archive.writestr("receipt.json", canonical(summary))
    return summary


def verify(path):
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == ["genesis.json", "h1.json", "h2.json", "receipt.json"]
                and all(i.file_size <= 2_097_152 for i in archive.infolist()), "unexpected evidence files")
        summary = loads(archive.read("receipt.json"))
        parts = [archive.read(name) for name in ("genesis.json", "h1.json", "h2.json")]
        for name, raw in zip(("genesis.json", "h1.json", "h2.json"), parts, strict=True):
            require(summary["sha256"][name] == sha256(raw).hexdigest(), "changed public bytes")
        states = replay(loads(parts[0]), [loads(raw) for raw in parts[1:]])
        require(states == summary["outcomes"], "cold outcomes differ")
        return {"readback": "PASS", "states": states, "sha256": sha256(path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    os.umask(0o077)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("baseline", "candidate", "verify"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args()
    record = verify(args.archive) if args.action == "verify" else run(args.action, args.wheel, args.archive)
    print(json.dumps(record, sort_keys=True, indent=2))
