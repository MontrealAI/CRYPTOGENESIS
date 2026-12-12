"""Profile signed, in-process TEST proposals including producer and fresh keyless verification."""
import argparse
import cProfile
import hashlib
import pstats
import time
from pathlib import Path
from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest, loads
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native


def actions(number, target):
    for recipient in ("worker", "reviewer"):
        yield "member", "transfer", {"to": recipient, "amount": 5}
    for job, refund in ((f"paid-{number}", False), (f"cancelled-{number}", True)):
        data = {"job": job, "worker": "worker", "reviewer": "reviewer", "arbiter": "arbiter",
                "amount": 20, "expires": target + 40, "spec": digest("profile-spec-v1", job)}
        yield "member", "job_commission", data
        if refund:
            yield "worker", "job_cancel", {"job": job}
        else:
            work = {"job": job, "spec": data["spec"], "evidence": digest("profile-evidence-v1", job)}
            yield "worker", "job_submit", work
            decision = {**work, "verdict": digest("profile-accept-v1", work)}
            yield "reviewer", "job_review", {**decision, "approve": True}
            yield "member", "job_accept", decision
            yield "worker", "job_settle", {"job": job}


def run(cycles, library, output):
    crypto = StandardCrypto(memory_library=library)
    validators = tuple(f"validator-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    accounts = ("member", "worker", "reviewer", "arbiter", "collector")
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*validators, *governors, *accounts)}
    policies = {name: ledger.make_policy(key.values()) for name, key in keys.items()}
    genesis = ledger.make_genesis(
        {name: {"policy": policies[name], "balance": 10_000} for name in accounts},
        {name: policies[name] for name in validators},
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        native_asset={"symbol": "TEST", "decimals": 0},
        governors={name: policies[name] for name in governors},
        native_fees={"collector": "collector", "transfer": 2, "registration": 5},
        native_compute={"profile": native.PROFILE, "base_fee": 2, "fuel_price": 1})
    peers = SealingFixture(StandardNativeLedger(genesis, crypto), validators, keys)
    reader = StandardNativeLedger(genesis, StandardCrypto(memory_library=library))
    print("OpenSSL:", crypto.version)
    profile = cProfile.Profile(timer=time.process_time)
    profile.enable()
    for i in range(cycles):
        for actor, action, data in actions(i, peers.ledger.height):
            kind, payload = ("transfer", data) if action == "transfer" else ("compute", {"action": action, "input": data})
            body = peers.ledger.transaction(kind, actor, payload)
            envelope = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
            peers.include(envelope)
            reader = verify_certified(reader, loads(canonical(peers.seals.pop())))
            if peers.ledger.tip != reader.tip or reader.state != peers.ledger.state:
                raise ValueError("reader disagreement")
    profile.disable()
    if (reader.height != 9 * cycles or reader.state["accounts"]["collector"]["balance"] != 10_000 + 18 * cycles
            or any(row["escrow"] for row in reader.state["compute"]["jobs"].values())):
        raise ValueError("unexpected terminal state")
    print("cycles", cycles, "height", reader.height, "terminal tip", reader.tip)
    print("source SHA256", hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if output:
        profile.dump_stats(output)
    stats = pstats.Stats(profile).strip_dirs()
    stats.sort_stats("tottime").print_stats(30)
    stats.sort_stats("cumtime").print_stats(45)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library", required=True)
    p.add_argument("--cycles", default=2, type=int)
    p.add_argument("--output")
    a = p.parse_args()
    run(a.cycles, a.library, a.output)
