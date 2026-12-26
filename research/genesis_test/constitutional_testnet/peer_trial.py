"""Local elapsed-time TEST endurance. No operational inputs or public endpoints."""
from contextlib import closing
import json
from pathlib import Path
import sys
import time

import authority_drill as drill
from cryptogenesis import ledger, wallet, wallet_sdk
from cryptogenesis.sov_constitution import ALLOCATION_BPS
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from qualification.live_admission import LiveNode, submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_rules import StandardNativeLedger


class SplitPeer(LiveNode):
    def _fetch_peers(self, identities, path):
        if (self.root / "split").exists():
            side = int(self.identity[-1]) // 2
            identities = [n for n in identities if int(n[-1]) // 2 == side]
        return super()._fetch_peers(identities, path)


class Trial(LiveNetwork):
    peer_type = SplitPeer


class Cohort:
    """Use separate native peers to certify every decision."""
    def __init__(self, network, roles):
        self.network, self.roles = network, roles
        self.seals = network.seals
        self.started = time.monotonic()
        self.restarts = 0

    @property
    def ledger(self):
        return self.network.ledger

    def include(self, item):
        n = self.network
        split = self.ledger.height == 4
        height = self.ledger.height + 1
        marker = n.root / "split"
        if split:
            marker.touch(exist_ok=False)
            time.sleep(1)
        receipt = submit(n.root / self.roles[0], item, standard=True, governed=True)
        drill.require(receipt.get("accepted") and not receipt["duplicate"], str(receipt))
        if split:
            repeated = submit(n.root / self.roles[0], item, standard=True, governed=True)
            drill.require(repeated.get("duplicate") and repeated["id"] == receipt["id"], "lost response")
            start = time.monotonic()
            while time.monotonic()-start < 8:
                for name in self.roles:
                    observed = n.status(name, height-1)
                    drill.require(observed["height"] == height-1 and observed["tip"] == self.ledger.tip,
                                  "progress during split")
                time.sleep(0.15)
            self.halt_ms = round(1000*(time.monotonic()-start))
            marker.unlink()
        certified = n.collect(height, self.roles)
        drill.require(certified["native_block"]["body"]["transactions"] == [item], "wrong item")
        for role in self.roles:
            status = n.status(role, height)
            drill.require(status["store_height"] == height and status["tip"] == self.ledger.tip,
                          "durable peer convergence")
        if height == 5 or height % 10 == 0:
            seat = self.roles[self.restarts % len(self.roles)]
            old = n.stop(seat)
            n.start([seat])
            status = n.status(seat, height)
            drill.require(status["pid"] != old and status["tip"] == self.ledger.tip
                          and status["store_height"] == height, "restart failed")
            self.restarts += 1
        print(json.dumps({"height": height, "elapsed": int(time.monotonic()-self.started),
                          "restarts": self.restarts, "tip": self.ledger.tip}), file=sys.stderr, flush=True)


def handover(path, chain, keys, roles, governors, signed, revision, keyless):
    with Trial(path, chain, {n: keys[n] for n in roles}, tls=True, governed=True) as network:
        network.start(roles)
        cohort = Cohort(network, roles)
        cohort.include(signed["envelope"])
        record = drill.advance(cohort, keys, governors, revision, keyless)
        record.update(tls_loopback_processes=len(roles), partition_ms=cohort.halt_ms,
                      duplicate_intake_reconciled=True, validator_restarts=cohort.restarts)
        return cohort, record


def run(root, seconds, revision):
    crypto = StandardCrypto()
    validators = tuple(f"seat-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    payees = tuple(f"payee-{i}" for i in range(4))
    amounts = {name: bps * 10**14 for name, bps in ALLOCATION_BPS}
    accounts = (*amounts, *payees, "fees")
    names = (*accounts, *validators, *governors, drill.HOLDER, drill.NEXT)
    keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for n in names}
    policies = {n: ledger.make_policy(k.values()) for n, k in keys.items()}
    genesis = ledger.make_genesis(
        {n: {"balance": amounts.get(n, 0), "policy": policies[n]} for n in accounts},
        {n: policies[n] for n in validators}, **drill.enrollment(policies),
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={n: policies[n] for n in governors}, native_asset={"symbol": "TEST", "decimals": 9},
        native_fees={"collector": "fees", "transfer": 9, "registration": 14},
        validator_economics={"share_bps": 3333, "payees": dict(zip(validators, payees, strict=True))})
    chain = StandardNativeLedger(genesis, crypto)
    def payment(parent):
        body = parent.transaction("transfer", "founder", {"to": "ecosystem", "amount": 1})
        return ledger.envelope(body, wallet.sign_message(crypto, keys["founder"], ledger.tx_message(body)))

    with Trial(root, chain, {n: keys[n] for n in validators}, tls=True, governed=True) as network:
        network.start(validators)
        cohort = Cohort(network, validators)
        first = payment(chain)
        cohort.include(first)
        first_tip = cohort.ledger.tip
        drill.advance(cohort, keys, governors, revision, StandardCrypto)
        while time.monotonic()-cohort.started < seconds:
            cohort.include(payment(cohort.ledger))
            time.sleep(3)
        cohort.include(payment(cohort.ledger))
        end = cohort.ledger
        elapsed = time.monotonic()-cohort.started
        with closing(NativeHistory(genesis, chain.chain_id, lambda h: cohort.seals[h-1])) as reader:
            reader.advance(end.height, end.tip)
            txid = wallet_sdk.transaction_id(first)
            receipt = wallet_sdk.certify(reader.blocks, txid)
            drill.require(reader.ledger.state_commitment() == end.state_commitment()
                          and receipt["block_id"] == first_tip and receipt["height"] == 1
                          and sum(a["balance"] for a in end.state["accounts"].values()) == 10**18,
                          "endurance replay mismatch")
        return {"seconds": int(elapsed), "height": end.height, "restarts": cohort.restarts,
                "partition_pause_ms": cohort.halt_ms, "replayed": True, "first_receipt": txid,
                "final_tip": end.tip, "scope": "four loopback TEST processes under one operator",
                "independent_custody": False, "live_qualification": "HOLD"}


