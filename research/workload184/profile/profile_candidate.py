"""Inspect authenticated live reads made by four isolated SOVEREIGN TEST processes."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.live_admission import submit
from qualification.coalesced_live import CoalescedNode as LiveNode, CoalescedLiveNetwork as LiveNetwork
from functools import partial

from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native
from profile_native import actions


class TracedNode(LiveNode):
    def __init__(self, *args, **kwargs):
        self.totals = Counter()
        self.last_response = {}
        self.origin = monotonic_ns(), process_time_ns()
        super().__init__(*args, **kwargs)

    def poll(self):
        start = monotonic_ns()
        super().poll()
        self.totals["poll_ns"] += monotonic_ns() - start
        self.totals["poll_count"] += 1

    def _fetch_peers(self, identities, path):
        start = monotonic_ns()
        values = list(super()._fetch_peers(identities, path))
        route = path.split("/")[1] + '_logical'
        self.totals[f"{route}_fetch_ns"] += monotonic_ns() - start
        for role, value in zip(identities, values, strict=True):
            self.totals[f"{route}_requests"] += 1
            if value is None:
                self.totals[f"{route}_empty"] += 1
                continue
            payload = canonical(value)
            self.totals[f"{route}_payload_bytes"] += len(payload)
            identity = (path, role)
            fingerprint = sha256(payload).digest()
            if fingerprint == self.last_response.get(identity):
                self.totals[f"{route}_repeat_bytes"] += len(payload)
            self.last_response[identity] = fingerprint
            if route == "round-sync" and value.get("decision"):
                self.totals["decision_frames"] += 1
                self.totals["decision_payload_bytes"] += len(payload)
                self.totals["decision_inline_proof_bytes"] += sum(
                    len(canonical(value[name])) for name in ("announcement", "prevote", "prior")
                    if value[name] is not None)
        return values

    def close(self):
        super().close()
        self.totals.update({"wall_ns": monotonic_ns() - self.origin[0],
                            "cpu_ns": process_time_ns() - self.origin[1]})
        (self.node / "profile.json").write_text(json.dumps(dict(self.totals)), encoding="ascii")


def profile():
    crypto = StandardCrypto()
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
    first = StandardNativeLedger(genesis, crypto)
    times = []
    with TemporaryDirectory() as scratch:
        root = Path(scratch) / "peers"
        with LiveNetwork(root, first, {name: keys[name] for name in validators}, tls=True, governed=True) as network:
            network.peer_type = partial(TracedNode, counts=network.counts)
            network.start(validators)
            for actor, action, data in actions(0, 0):
                start = monotonic_ns()
                kind, payload = ("transfer", data) if action == "transfer" else ("compute", {"action": action, "input": data})
                body = network.ledger.transaction(kind, actor, payload)
                envelope = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
                if not submit(root / validators[0], envelope, standard=True)["accepted"]:
                    raise ValueError("unexpected rejected action")
                seal = network.collect(network.ledger.height + 1, validators)
                if seal["native_block"]["body"]["transactions"] != [envelope]:
                    raise ValueError("unexpected envelope")
                times.append([action, monotonic_ns() - start])
        totals = Counter()
        totals.update(network.measurements())
        for name in validators:
            totals.update(json.loads((root / name / "profile.json").read_text()))
    reader = StandardNativeLedger(genesis, StandardCrypto())
    for seal in network.seals:
        reader = verify_certified(reader, seal)
    if (reader.height != 9 or reader.tip != network.ledger.tip or reader.state != network.ledger.state
            or reader.state["accounts"]["collector"]["balance"] != 10_018
            or any(row["escrow"] for row in reader.state["compute"]["jobs"].values())):
        raise ValueError("unexpected terminal state")
    print(json.dumps({"format": "workload184-candidate-profile-v1", "version": crypto.version,
          "cpus": sorted(os.sched_getaffinity(0)), "tip": reader.tip, "height": reader.height,
          "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
          "aggregate_worker_counters": totals, "step_wall_ns": times,
          "scope": "Profiling only. Four TLS validator processes, one host, no independent site. Logical sizes reflect handed-off objects after unpacking. Actual GET counts use combined_gets + ordinary_gets, excluding the external collector."}, indent=2, sort_keys=True))


if __name__ == "__main__":
    profile()
