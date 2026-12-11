"""Exercise one native TEST supply with live, mutually authenticated committees."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from itertools import batched
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis import ledger, native_federation as federation, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.node import Store
from sovereign_compute import batch_campaign as jobs, native

from . import federation_partition_window, proof_components as proofs
from .component_campaign import loopback_bytes, resource_cost
from .component_consensus import ComponentCrypto
from .consensus_scale_ramp import checkpoint, source_identity
from .live_admission import submit
from .remote_component_consensus import RemoteComponentNetwork
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


SUPPLY = 1_000_000
FUNDING = 250
DECLINED = 31
SPONSOR, WORKER, REVIEWER = ("sponsor-0", "worker-0", "reviewer-0")


@dataclass
class Domain:
    network: RemoteComponentNetwork
    seats: tuple
    keys: dict
    public: Path
    max_body_bytes: int = 0

    @property
    def chain(self):
        return self.network.ledger

    def start(self):
        self.network.start(self.seats)

    def intent(self, kind, actor, payload):
        body = self.chain.transaction(kind, actor, payload)
        return ledger.envelope(body, wallet.sign_message(self.chain.crypto, self.keys[actor], ledger.tx_message(body)))

    def offer(self, intent):
        return submit(self.network.root / self.seats[0], intent, standard=True)

    def seal(self, intent):
        before = self.chain
        seal = self.network.collect(before.height + 1, self.seats)
        block = seal["native_block"]
        require(block["body"]["transactions"] == [intent], "different native intent certified")
        self.max_body_bytes = max(self.max_body_bytes, len(canonical(block["body"])))
        prepared = proofs.prepare({"source": "peer-sync", "seal": seal}, "seal", proofs.anchor(before))
        proofs.publish(self.public / "seals" / f"{self.chain.height:08}", prepared)
        return block

    def execute(self, kind, actor, payload):
        intent = self.intent(kind, actor, payload)
        accepted = self.offer(intent)
        require(accepted["accepted"], f"native {kind} was refused: {accepted}")
        return self.seal(intent)

    def refuse(self, kind, actor, payload, reason):
        before = checkpoint(self.chain)
        result = self.offer(self.intent(kind, actor, payload))
        require(not result["accepted"] and reason in str(result), f"unexpected response for {kind}: {result}")
        require(checkpoint(self.chain) == before, "refused intent moved the account head")
        return result

    def reserve(self, outputs):
        block = self.execute("domain_reserve", SPONSOR, federation.reservation_payload(outputs))
        body = block["body"]["transactions"][0]["body"]
        receipt = federation.receipt(self.chain, block)
        return [{"entitlement": federation.entitlement(body, index), "receipt": receipt, "output": index}
                for index in range(len(outputs))]

    def job(self, phase):
        actor, terms = jobs.commands(phase, 0, self.chain.genesis)
        start = monotonic()
        self.execute("compute", actor, {"action": phase, "input": terms})
        return {"slot": federation.slot(self.chain), "elapsed_ms": round(1000 * (monotonic() - start))}


def material(count, provider):
    fixtures = []
    for slot in range(count):
        crypto, seats, keys, genesis = jobs.material(ComponentCrypto(provider))
        genesis.update(name=f"Shared native TEST domain {slot}", validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                       native_asset={"symbol": "TEST", "decimals": 0},
                       native_compute={"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1})
        for name, account in genesis["accounts"].items():
            account["balance"] = SUPPLY if slot == 0 and name == SPONSOR else 0
        fixtures.append((crypto, seats, keys, genesis))
    return fixtures


def run(output, provider, count, *, separate_reservations=False, fixed_poll=False, idle_poll_ms=160):
    source, tree = source_identity()
    require(count >= 2 and FUNDING * (count - 1) + DECLINED < SUPPLY, "insufficient campaign funding")
    require(40 <= idle_poll_ms <= 1000, "TEST discovery interval must be 40 to 1000 ms")
    output.mkdir(mode=0o700)
    before, start_cpu, start_control = loopback_bytes(), getrusage(RUSAGE_CHILDREN), getrusage(RUSAGE_SELF)
    started = monotonic()
    fixtures = material(count, provider)
    registry, geneses = federation.partition([fixture[-1] for fixture in fixtures])
    measurements, cuts, controls = {}, {}, {}

    def cut(name):
        chains = [domain.chain for domain in domains]
        account = federation.reconcile(chains, registry)
        cuts[name] = {"checkpoints": [checkpoint(chain) for chain in chains], "conservation": account}
        return account

    with TemporaryDirectory(prefix="shared-native-test-", dir=output.parent) as tmp, ExitStack() as stack:
        domains = []
        for slot, (genesis, (crypto, seats, keys, _)) in enumerate(zip(geneses, fixtures, strict=True)):
            folder = output / f"domain-{slot:04}"
            wallet.write_json(folder / "genesis.json", genesis)
            initial = StandardNativeLedger(genesis, crypto)
            net = stack.enter_context(RemoteComponentNetwork(Path(tmp) / str(slot), initial,
                                      {seat: keys[seat] for seat in seats}, memory_library=provider,
                                      governed=True, coalesced_poll=True, adaptive_poll=not fixed_poll,
                                      idle_poll=idle_poll_ms / 1000))
            domains.append(Domain(net, seats, keys, folder))
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=count))
        list(pool.map(Domain.start, domains))
        live_since = monotonic()
        process_ids = {process.pid for domain in domains for process in domain.network.members.values()}
        require(len(process_ids) == 4 * count, "domains lack distinct native role processes")
        origin, first = domains[:2]
        require(cut("genesis")["spendable"] == SUPPLY, "incomplete canonical TEST allocation")
        controls["unfunded_destination_spend"] = first.refuse(
            "transfer", SPONSOR, {"to": WORKER, "amount": 1}, "insufficient balance")

        stopped = [first.network.stop(seat, graceful=True) for seat in first.seats[2:]]
        outputs = [{"to": index, "recipient": SPONSOR, "amount": FUNDING} for index in range(1, count)]
        width = 1 if separate_reservations else ledger.MAX_TRANSACTIONS
        began = monotonic()
        transfers = [item for group in batched(outputs, width) for item in origin.reserve(group)]
        measurements["initial_reservation_ms"] = round(1000 * (monotonic() - began))
        measurements["initial_reservation_blocks"] = (len(outputs) + width - 1) // width
        require(cut("reserved")["in_transit"] == FUNDING * (count - 1), "source reservation is still spendable")
        controls["no_refund_without_destination_certificate"] = origin.refuse(
            "domain_refund", SPONSOR, {key: transfers[0][key] for key in ("entitlement", "receipt")}, "wrong peer domain")
        controls["oversized_batch_reserves_nothing"] = origin.refuse(
            "domain_reserve", SPONSOR, federation.reservation_payload((
                {"to": 1, "recipient": SPONSOR, "amount": SUPPLY}, {"to": 1, "recipient": SPONSOR, "amount": 1})),
            "insufficient balance")
        available = origin.chain.state["accounts"][SPONSOR]["balance"]
        controls["source_cannot_spend_reserved_value"] = origin.refuse(
            "transfer", SPONSOR, {"to": WORKER, "amount": available}, "insufficient balance")
        controls["only_beneficiary_claims"] = first.refuse(
            "domain_claim", WORKER, transfers[0], "only the named recipient")
        fewer = deepcopy(transfers[0])
        votes = fewer["receipt"]["block"]["certificate"]
        del votes[next(iter(votes))]
        controls["foreign_quorum_required"] = first.refuse("domain_claim", SPONSOR, fewer, "exact fixed-roster quorum")
        missing_family = deepcopy(transfers[0])
        parts = next(iter(missing_family["receipt"]["block"]["certificate"].values()))
        del parts[ledger.PQ_ONLY_ALGORITHMS[0]]
        controls["foreign_dual_family_required"] = first.refuse(
            "domain_claim", SPONSOR, missing_family, "requires every new key")
        changed_amount = deepcopy(transfers[0])
        changed_body = changed_amount["receipt"]["block"]["body"]["transactions"][0]["body"]
        altered = [deepcopy(values) for values in outputs[:min(width, len(outputs))]]
        altered[0]["amount"] += 1
        changed_body["payload"] = federation.reservation_payload(altered)
        controls["foreign_amount_signature_bound"] = first.refuse(
            "domain_claim", SPONSOR, changed_amount, "invalid cryptographic signature")
        wrong = deepcopy(transfers[0])
        wrong["receipt"]["member"]["siblings"][0]["units"] += 1
        controls["allocation_witness_bound"] = first.refuse("domain_claim", SPONSOR, wrong, "differs from the allocation root")
        wrong_index = {**transfers[0], "output": 1}
        mismatch = "different entitlement or destination" if len(outputs) > 1 and not separate_reservations else "output index"
        controls["certified_output_index_bound"] = first.refuse("domain_claim", SPONSOR, wrong_index, mismatch)
        if count > 2:
            controls["wrong_destination_refused"] = domains[2].refuse(
                "domain_claim", SPONSOR, transfers[0], "different entitlement or destination")

        pending = first.intent("domain_claim", SPONSOR, transfers[0])
        require(first.offer(pending)["accepted"], "valid claim refused during destination quorum loss")
        began = monotonic()
        sleep(1.5)
        require(all(first.network.status(seat, 0)["height"] == 0 for seat in first.seats[:2]),
                "destination advanced without quorum")
        measurements["below_quorum_pending_ms"] = round(1000 * (monotonic() - began))
        require(cut("unavailable_destination")["in_transit"] == FUNDING * (count - 1),
                "interruption changed reserved value")
        first.network.start(first.seats[2:])
        require(not set(stopped) & {first.network.members[seat].pid for seat in first.seats[2:]},
                "destination test did not start fresh role processes")
        membership = tuple(zip(domains[1:], transfers, strict=True))

        def claim(assignment):
            receiver, terms = assignment
            block = receiver.seal(pending) if receiver is first else receiver.execute("domain_claim", SPONSOR, terms)
            return {"entitlement": terms["entitlement"], "receipt": federation.receipt(receiver.chain, block)}

        confirmations = list(pool.map(claim, membership))
        claimed = cut("destination_spendable_source_ack_pending")
        require(claimed["in_transit"] == 0 and claimed["entitlements"]["claimed"] == count - 1,
                "claimed value was counted twice")
        controls["certified_claim_cannot_authorize_refund"] = origin.refuse(
            "domain_refund", SPONSOR, confirmations[0], "different transition")
        controls["fresh_nonce_duplicate_claim"] = first.refuse(
            "domain_claim", SPONSOR, transfers[0], "already has a certified decision")
        controls["late_cancellation_after_claim"] = first.refuse(
            "domain_cancel", SPONSOR, transfers[0], "already has a certified decision")
        for ack in confirmations:
            origin.execute("domain_settle", SPONSOR, ack)

        for payee in (WORKER, REVIEWER):
            list(pool.map(lambda d: d.execute("transfer", SPONSOR, {"to": payee, "amount": 20}), domains))
        timings = {}
        start_job = monotonic()
        for phase in jobs.PHASES:
            require(all(p.is_alive() for domain in domains for p in domain.network.members.values()),
                    "productive TEST cohorts lost a participating process")
            timings[phase] = list(pool.map(lambda d: d.job(phase), domains))
            point = cut(phase)
            require(point["application_escrow"] == (0 if phase == "job_settle" else jobs.REWARD * count),
                    "shared-supply Job escrow differs from certified economic work")
        measurements["productive_job_wall_ms"] = round(1000 * (monotonic() - start_job))
        measurements["parallel_job_phase_timings"] = timings
        require(all(d.chain.state["compute"]["jobs"]["verification-0"]["status"] == "settled" for d in domains),
                "native funded work did not settle")

        cancellation, = origin.reserve(({"to": 1, "recipient": SPONSOR, "amount": DECLINED},))
        require(cut("cancellation_requested")["in_transit"] == DECLINED, "new reservation was not locked")
        refused = first.execute("domain_cancel", SPONSOR, cancellation)
        require(cut("cancelled_awaiting_refund")["in_transit"] == DECLINED, "destination cancellation issued spendable funds")
        controls["late_claim_after_cancellation"] = first.refuse(
            "domain_claim", SPONSOR, cancellation, "already has a certified decision")
        refund = {"entitlement": cancellation["entitlement"], "receipt": federation.receipt(first.chain, refused)}
        origin.execute("domain_refund", SPONSOR, refund)
        controls["fresh_nonce_duplicate_refund"] = origin.refuse(
            "domain_refund", SPONSOR, refund, "no unresolved source reservation")
        terminal = cut("terminal")
        require(terminal["spendable"] == SUPPLY and terminal["in_transit"] == terminal["application_escrow"] == 0
                and terminal["entitlements"]["refunded"] == 1 and terminal["entitlements"]["settled"] == count - 1,
                "terminal TEST conservation did not close all liabilities")
        measurements["initial_cohort_window_ms"] = round(1000 * (monotonic() - live_since))
        measurements["maximum_native_block_body_bytes"] = max(d.max_body_bytes for d in domains)
        measurements["observer_incomplete_proof_retries"] = sum(d.network.observer_incomplete_proofs for d in domains)
    end = loopback_bytes()
    measurements.update(wall_ms=round(1000 * (monotonic() - started)),
                        children_cpu_ms=resource_cost(getrusage(RUSAGE_CHILDREN)) - resource_cost(start_cpu),
                        controller_cpu_ms=resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(start_control),
                        loopback_rx_bytes=None if before is None or end is None else end - before)
    require(source_identity() == (source, tree), "native federation source changed during execution")
    pin = {"registry": registry, "cuts": cuts}
    wallet.write_json(output / "public-pins.json", pin)
    report = {"source": source, "tree": tree, "hosts": 1, "administrative_domains": 1,
              "adaptive_idle_poll": not fixed_poll,
              "idle_poll_ms": 40 if fixed_poll else idle_poll_ms,
              "concurrent_role_processes": 4 * count, "funded_jobs_settled": count,
              "native_blocks": sum(row["height"] for row in cuts["terminal"]["checkpoints"]),
              "public_pin": digest("test-federation-checkpoints-v1", pin), "controls": controls,
              "libcrypto_sha256": sha256(provider.read_bytes()).hexdigest(), "measurements": measurements, **pin}
    wallet.write_json(output / "report.json", report)
    return report


def replay(output, provider, expected):
    pin = wallet.read_json(output / "public-pins.json")
    require(digest("test-federation-checkpoints-v1", pin) == expected, "public pin differs from the retained input")
    registry, cuts = pin["registry"], pin["cuts"]
    window = (federation_partition_window.PartitionWindow(pin["partition_window"], cuts["isolated"], registry["domains"])
              if "partition_window" in pin else None)
    points = []
    keys = set()
    for slot, terminal in enumerate(cuts["terminal"]["checkpoints"]):
        public = output / f"domain-{slot:04}"
        genesis = wallet.read_json(public / "genesis.json")
        chain = StandardNativeLedger(genesis, ComponentCrypto(provider))
        require(federation.slot(chain) == slot and chain.chain_id == terminal["chain_id"], "pinned domain differs")
        roster = {key for policy in genesis["validators"].values() for key in policy["keys"].values()}
        require(not keys & roster, "public genesis ceremonies reused a validator key across domains")
        keys.update(roster)
        by_height = {rows["checkpoints"][slot]["height"] for rows in cuts.values()}
        snapshots = {0: chain} if 0 in by_height else {}
        with TemporaryDirectory(prefix="shared-native-readback-", dir=output.parent) as tmp:
            with closing(Store(Path(tmp) / "observer", genesis)) as store:
                for height in range(1, terminal["height"] + 1):
                    prepared = proofs.load(public / "seals" / f"{height:08}", "seal", proofs.anchor(chain))
                    seal = prepared["seal"]
                    advanced = verify_certified(chain, seal)
                    if window is not None:
                        window.observe(slot, chain, seal, advanced.tip)
                    chain = advanced
                    store.commit(seal["native_block"])
                    if height in by_height:
                        snapshots[height] = chain
                require(checkpoint(store.ledger) == checkpoint(chain) == terminal and store._pinned_validator is None,
                        "observer failed exact keyless replay")
        points.append(snapshots)
    observations = {}
    for name, target in cuts.items():
        chains = [rows[requested["height"]] for rows, requested in zip(points, target["checkpoints"], strict=True)]
        require([checkpoint(chain) for chain in chains] == target["checkpoints"], "pinned intermediate checkpoint differs")
        value = federation.reconcile(chains, registry)
        require(value == target["conservation"], "independently replayed global accounting differs")
        observations[name] = value
    terminal = [rows[target["height"]] for rows, target in zip(points, cuts["terminal"]["checkpoints"], strict=True)]
    try:
        federation.reconcile([points[0][0], *terminal[1:]], registry)
    except ledger.LedgerError as error:
        inconsistent_cut = str(error)
    else:
        raise ledger.LedgerError("reconciliation accepted a destination claim without its source history")
    result = {"keyless": True, "public_pin": expected, "registry": registry, "cuts": observations,
              "inconsistent_cut_refusal": inconsistent_cut}
    if window is not None:
        result["partition_window"] = window.report()
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--domains", type=int, default=3)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--pin")
    parser.add_argument("--separate-reservations", action="store_true")
    parser.add_argument("--fixed-poll", action="store_true")
    parser.add_argument("--idle-poll-ms", type=int, default=160)
    args = parser.parse_args()
    provider = args.libcrypto.resolve(strict=True)
    if args.mode == "run":
        outcome = run(args.output, provider, args.domains, separate_reservations=args.separate_reservations,
                      fixed_poll=args.fixed_poll, idle_poll_ms=args.idle_poll_ms)
        print(canonical({key: value for key, value in outcome.items() if key not in ("cuts", "measurements")}).decode())
    else:
        if not args.pin:
            parser.error("replay requires the independently retained --pin")
        print(canonical(replay(args.output, provider, args.pin)).decode())


if __name__ == "__main__":
    main()
