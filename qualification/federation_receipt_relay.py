"""Independent TEST operator that follows authenticated domain histories and relays receipts."""

from argparse import ArgumentParser
import fcntl
from pathlib import Path
from time import monotonic, sleep

from cryptogenesis import native_federation as federation, wallet
from cryptogenesis.ledger import LedgerError, envelope, tx_message
from cryptogenesis.peer_tls import Credentials, Endpoint, PeerClient
from cryptogenesis.research_storage import directory
from sovereign_compute import batch_campaign as jobs

from . import proof_components as proofs
from .component_consensus import ComponentCrypto
from .component_transport import ComponentPull, IncompleteProof, PageCache
from .consensus_scale_ramp import checkpoint
from .live_admission import submit
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger

SPONSOR = "sponsor-0"
DECLINE = "sponsor-1"
POLL = 0.10


class ImpairedProofReader(ComponentPull):
    """Apply repeatable delay and lost responses to foreign TEST proof reads."""

    def __init__(self, client, cache, delay_ms, drop_every):
        super().__init__(client, cache)
        if (type(delay_ms) is not int or not 0 <= delay_ms <= 500
                or type(drop_every) is not int or drop_every == 1 or not 0 <= drop_every <= 100):
            raise LedgerError("invalid TEST proof-link impairment")
        self.delay_ms = delay_ms
        self.drop_every = drop_every
        self.attempts = 0
        self.dropped = 0

    def read(self, *args, **kwargs):
        self.attempts += 1
        if self.delay_ms:
            sleep(self.delay_ms / 1000)
        if self.drop_every and self.attempts % self.drop_every == 0:
            self.dropped += 1
            return None, None
        return super().read(*args, **kwargs)


class VerifiedFeed:
    """A public, append-only cursor. Missing pages never advance it."""

    def __init__(self, config, provider, root, archive, *, impairment=None):
        self.archive = directory(archive)
        genesis = wallet.read_json(Path(config["genesis"]))
        self.chain = StandardNativeLedger(genesis, ComponentCrypto(provider))
        if self.chain.chain_id != config["chain_id"]:
            raise LedgerError("receipt feed genesis differs from the pinned chain")
        self.endpoints = tuple(Endpoint(**endpoint) for endpoint in config["endpoints"])
        if not self.endpoints:
            raise LedgerError("receipt feed requires a pinned provider")
        credentials = Credentials(**{name: Path(path) for name, path in config["credentials"].items()})
        client = PeerClient(credentials)
        cache = PageCache(root)
        self.reader = (ComponentPull(client, cache) if impairment is None
                       else ImpairedProofReader(client, cache, **impairment))
        self.cursor = 0
        self.incomplete = 0
        self.invalid = 0
        self.next_probe = 0
        self.pause = POLL
        for height_path in sorted(self.archive.glob("*/manifest.json")):
            if height_path.parent != self.next_path:
                raise LedgerError("retained receipt feed has a nonconsecutive history")
            seal = proofs.load(height_path.parent, "seal", proofs.anchor(self.chain))["seal"]
            self.chain = verify_certified(self.chain, seal)

    @property
    def next_path(self):
        return self.archive / f"{self.chain.height + 1:08d}"

    def pull(self):
        if monotonic() < self.next_probe:
            return None
        scope = proofs.anchor(self.chain)
        # Rotate the first choice and try one alternate. A stalled provider does
        # not prevent another configured feed from making progress.
        for _ in range(min(2, len(self.endpoints))):
            endpoint = self.endpoints[self.cursor % len(self.endpoints)]
            self.cursor += 1
            try:
                packet = self.reader.packet(endpoint, scope, "seal")
                if packet is not None:
                    seal = packet["seal"]
                    advanced = verify_certified(self.chain, seal)
            except IncompleteProof:
                self.incomplete += 1
                continue
            except (ValueError, KeyError, TypeError):
                self.invalid += 1
                continue
            if packet is not None:
                self.pause = POLL
                self.next_probe = 0
                return seal, advanced
        self.next_probe = monotonic() + self.pause
        self.pause = min(0.8, 2 * self.pause)
        return None

    def retain(self, observation):
        seal, advanced = observation
        scope = proofs.anchor(self.chain)
        proofs.publish(self.next_path, proofs.prepare({"source": "peer-sync", "seal": seal}, "seal", scope))
        self.chain = advanced
        return seal["native_block"]


class ReceiptRelay:
    """Act only with local TEST spending credentials and pinned receipt feeds."""

    def __init__(self, config, provider, root):
        self.root = root
        self.local = VerifiedFeed(config["local"], provider, root / "own-cache", Path(config["public"]) / "seals")
        self.slot = federation.slot(self.local.chain)
        self.remote = {}
        for item in config["remote"]:
            slot = item["slot"]
            feed = VerifiedFeed(item, provider, root / f"cache-{slot}", root / "foreign" / str(slot),
                                impairment=config.get("link_impairment"))
            if (slot in self.remote or slot == self.slot or federation.slot(feed.chain) != slot
                    or feed.chain.genesis[federation.FIELD]["registry"] != self.local.chain.genesis[federation.FIELD]["registry"]):
                raise LedgerError("receipt feed differs from the pinned federation routing")
            self.remote[slot] = feed
        self.accept_from = frozenset(config["accept_from"])
        if not self.accept_from <= self.remote.keys():
            raise LedgerError("receipt policy refers to an unenrolled feed")
        self.wallets = {actor: wallet.load_wallet(Path(path), self.local.chain.crypto)
                        for actor, path in config["wallets"].items()}
        self.decline_accounts = frozenset(config["decline_accounts"])
        if not self.decline_accounts <= self.wallets.keys():
            raise LedgerError("decline policy requires the local account authority")
        self.intake = Path(config["intake"])
        self.pending = root / "pending.json"
        self.resumed = self.pending.is_file()
        self.deadline = monotonic() + config["budget_s"]
        self.repeat_delivery = config.get("link_gate") is not None
        self.duplicate_receipt_checks = 0

    def execute(self, kind, actor, payload):
        if self.pending.exists():
            raise LedgerError("durable receipt relay already has an unfinished local intent")
        body = self.local.chain.transaction(kind, actor, payload)
        signed = envelope(body, wallet.sign_message(self.local.chain.crypto, self.wallets[actor], tx_message(body)))
        wallet.write_json(self.pending, {"height": self.local.chain.height + 1, "item": signed})
        self.complete()

    def complete(self):
        """Resolve an ambiguous submission before signing another local nonce."""
        entry = wallet.read_json(self.pending)
        height, item = entry["height"], entry["item"]
        offered = False
        while monotonic() < self.deadline:
            if self.local.chain.height >= height:
                if height != self.local.chain.height:
                    raise LedgerError("relay journal is stale relative to the retained certified head")
                path = self.local.archive / f"{height:08d}"
                manifest = wallet.read_json(path / "manifest.json")
                block = proofs.load(path, "seal", manifest["anchor"])["seal"]["native_block"]
                if block["body"]["transactions"] != [item]:
                    raise LedgerError("another proposal occupies the relay's pending certified slot")
                self.pending.unlink()
                return
            observation = self.local.pull()
            if observation is not None:
                self.local.retain(observation)
                continue
            if not offered:
                try:
                    receipt = submit(self.intake, item, standard=True)
                except TimeoutError:
                    sleep(POLL)
                    continue
                if not receipt["accepted"]:
                    # The selected ingress can lead the read endpoint briefly.
                    # Keep the original envelope until certified readback.
                    if "stale account nonce" not in str(receipt):
                        raise LedgerError(f"native relay intake refused the pending intent: {receipt}")
                offered = True
            sleep(POLL)
        raise TimeoutError("local native certificate did not reach the relay before deadline")

    def route(self, source):
        observation = source.pull()
        if observation is None:
            return False
        seal, _ = observation
        block = seal["native_block"]
        applied = self.apply_receipt(source, block)
        if self.repeat_delivery and applied:
            before = checkpoint(self.local.chain)
            if self.apply_receipt(source, block) or checkpoint(self.local.chain) != before:
                raise LedgerError("duplicate authenticated delivery moved certified state")
            self.duplicate_receipt_checks += 1
        # Retain the remote cursor only after related local effects are durable.
        source.retain(observation)
        return True

    def apply_receipt(self, source, block):
        applied = False
        rows = block["body"]["transactions"]
        if len(rows) == 1:
            body = rows[0]["body"]
            kind = body["kind"]
            state = self.local.chain._state[federation.FIELD]
            if kind == "domain_reserve" and federation.slot(source.chain) in self.accept_from:
                for index, output in enumerate(federation._outputs(body)):
                    identity = federation.entitlement(body, index)
                    actor = output["recipient"]
                    if output["to"] == self.slot and identity not in state["incoming"] and actor in self.wallets:
                        action = "domain_cancel" if actor in self.decline_accounts else "domain_claim"
                        self.execute(action, actor, {"entitlement": identity, "output": index,
                                                     "receipt": federation.receipt(source.chain, block)})
                        applied = True
            elif kind in ("domain_claim", "domain_cancel"):
                identity = body["payload"]["entitlement"]
                obligation = state["outgoing"].get(identity)
                if obligation and obligation["destination"] == federation.slot(source.chain) and obligation["status"] == "reserved":
                    action = "domain_refund" if kind == "domain_cancel" else "domain_settle"
                    self.execute(action, obligation["owner"], {"entitlement": identity,
                                                                "receipt": federation.receipt(source.chain, block)})
                    applied = True
        return applied

    def retain_isolation_cut(self):
        cut = self.local.archive.parent / "isolation-cut.json"
        if cut.exists():
            return
        # A crash after certification and before recording the cut reuses the
        # local certified payment instead of creating a second payment.
        transfers = [manifest.parent.name for manifest in self.local.archive.glob("*/manifest.json")
                     if any(item["body"]["kind"] == "transfer" for item in
                            wallet.read_json(manifest)["value"]["seal"]["native_block"]["body"]["transactions"])]
        if not transfers:
            self.execute("transfer", SPONSOR, {"to": "worker-0", "amount": 1})
            transfers = [f"{self.local.chain.height:08d}"]
        if len(transfers) != 1:
            raise LedgerError("isolated TEST payment must be certified exactly once")
        chain = self.local.chain
        state = chain._state[federation.FIELD]
        pending = {key: row for key, row in state["outgoing"].items() if row["status"] == "reserved"}
        if not pending or state["incoming"] or any(feed.reader.metrics["requests"] for feed in self.remote.values()):
            raise LedgerError("isolation cut requires backed outbound work and no remote delivery")
        owner = next(iter(pending.values()))["owner"]
        body = chain.transaction("domain_refund", owner, {"entitlement": next(iter(pending)), "receipt": {}})
        ticket = envelope(body, wallet.sign_message(chain.crypto, self.wallets[owner], tx_message(body)))
        try:
            chain.prepare_block([ticket])
        except (ValueError, TypeError, KeyError) as error:
            refusal = str(error)
        else:
            raise LedgerError("a disconnected domain allowed refund without authenticated destination proof")
        wallet.write_json(cut, {"checkpoint": checkpoint(chain), "partitioned": True,
                                "local_payment_height": int(transfers[0]),
                                "jobs_settled": sum(job["status"] == "settled" for job in chain._state["compute"]["jobs"].values()),
                                "pending_entitlements": sorted(pending), "remote_receipts": len(state["incoming"]),
                                "unproven_refund_refused": refusal})


def benchmark(relay, config):
    rounds, target = config["rounds"], config["target"]
    jobs_count = config["jobs"]
    if not 1 <= rounds <= 100 or not 1 <= jobs_count <= rounds or target not in relay.remote:
        raise LedgerError("invalid TEST workload")
    if relay.pending.exists():
        relay.complete()
    began = monotonic()
    phases = dict(zip((None, "open", "submitted", "approved", "accepted"), jobs.PHASES, strict=True))
    gate = Path(config["link_gate"]) if config.get("link_gate") is not None else None
    while monotonic() < relay.deadline:
        advanced = False
        linked = gate is None or gate.is_file()
        if linked:
            for feed in relay.remote.values():
                advanced |= relay.route(feed)
        state = relay.local.chain._state
        custody = state[federation.FIELD]
        out_count = len(custody["outgoing"])
        done_jobs = sum(job["status"] == "settled" for job in state["compute"]["jobs"].values())
        if not linked and out_count and done_jobs == jobs_count:
            relay.retain_isolation_cut()
            sleep(POLL)
            continue
        if (out_count == rounds + 1 and len(custody["incoming"]) == rounds + 1 and done_jobs == jobs_count
                and all(row["status"] != "reserved" for row in custody["outgoing"].values())):
            report = {"height": relay.local.chain.height, "jobs": done_jobs, "resumed_pending": relay.resumed,
                    "duplicate_receipt_checks": relay.duplicate_receipt_checks,
                    "elapsed_ms": round(1000 * (monotonic() - began)),
                    "local_tls": relay.local.reader.metrics,
                    "foreign_tls": {str(slot): feed.reader.metrics for slot, feed in relay.remote.items()},
                    "incomplete_proof_reads": relay.local.incomplete + sum(feed.incomplete for feed in relay.remote.values()),
                    "invalid_proof_reads": relay.local.invalid + sum(feed.invalid for feed in relay.remote.values())}
            if config.get("link_impairment") is not None:
                report["foreign_proof_reads"] = {
                    str(slot): {"attempts": feed.reader.attempts, "dropped": feed.reader.dropped}
                    for slot, feed in relay.remote.items()
                }
            return report
        if (out_count <= rounds and sum(row["status"] == "reserved" for row in custody["outgoing"].values()) < 2
                and (done_jobs >= min(out_count, jobs_count) or out_count == 0)):
            actor = DECLINE if out_count == rounds else SPONSOR
            rows = ({"to": target, "recipient": actor, "amount": 11 + (relay.slot + out_count) % 13},)
            relay.execute("domain_reserve", SPONSOR, federation.reservation_payload(rows))
        elif done_jobs < jobs_count:
            job_id = f"relay-job-{done_jobs:04d}"
            job = state["compute"]["jobs"].get(job_id)
            phase = phases[None if job is None else job["status"]]
            actor, payload = jobs.commands(phase, 0, relay.local.chain.genesis)
            payload["job"] = job_id
            if phase == "job_commission":
                payload.update(amount=15 + relay.slot % 9, expires=relay.local.chain.height + 250)
            relay.execute("compute", actor, {"action": phase, "input": payload})
        elif not advanced:
            sleep(POLL)
    raise TimeoutError("independent receipt relay did not finish its TEST workload")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("state", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    args = parser.parse_args()
    config = wallet.read_json(args.config)
    root = directory(args.state)
    with (root / "operator.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        relay = ReceiptRelay(config, args.libcrypto, root)
        result = benchmark(relay, config)
        wallet.write_json(root / "result.json", result)


if __name__ == "__main__":
    main()
