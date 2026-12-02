"""Measure native capacity under identical valueless loads and assess an explicit launch workload."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns, sleep

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def run(*, validators, senders, waves, batched, sponsorships=0):
    seats = tuple(f"validator-{n}" for n in range(validators))
    governors = tuple(f"governor-{n}" for n in range(validators))
    accounts = tuple(f"sender-{n}" for n in range(senders))
    sponsors = tuple(f"sponsor-{n}" for n in range(sponsorships))
    registrations = tuple(f"new-{n}" for n in range(sponsorships * waves))
    funded = (*accounts, *sponsors)
    identities = ("receiver", "treasury", *funded, *seats, *governors, *registrations)
    backend = StandardCrypto()
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in identities}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    def offer(lane):
        blocked = 0
        for role, item in lane:
            deadline = monotonic() + 60
            while True:
                receipt = submit(role, item, standard=True)
                if receipt["accepted"]:
                    break
                reason = receipt.get("reason", "unknown refusal")
                if reason != "live transfer queue is full" or monotonic() >= deadline:
                    raise RuntimeError(f"native intake refused the controlled workload: {reason}")
                blocked += 1
                sleep(0.15)
        return blocked

    genesis = ledger.make_genesis(
        {name: {"balance": 0 if name in ("receiver", "treasury") else waves * 4, "policy": policy(name)}
         for name in ("receiver", "treasury", *funded)},
        {name: policy(name) for name in seats}, "SOVEREIGN valueless capacity measurement",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policy(name) for name in governors},
        native_fees={"collector": "treasury", "transfer": 2, "registration": 3},
        native_batch={"max_transfers": min(senders, ledger.MAX_TRANSACTIONS), "collect_ms": 2_400} if batched else None,
    )
    chain = StandardNativeLedger(genesis, backend)
    sizes, latencies, lengths = [], [], []
    duration_ns = backpressure = 0
    minimum_funded_accounts = len(funded)
    transfer_count, sponsor_count = senders * waves, sponsorships * waves
    with TemporaryDirectory(prefix="sov-capacity-") as root, ThreadPoolExecutor(max_workers=validators) as intake:
        with LiveNetwork(Path(root) / "peers", chain, {name: keys[name] for name in seats}, tls=True) as network:
            network.start(seats)
            for wave in range(waves):
                positive_balances = sum(account["balance"] > 0 for account in network.ledger.state["accounts"].values())
                minimum_funded_accounts = min(minimum_funded_accounts, positive_balances)
                pending = []
                for index, name in enumerate(accounts):
                    tx = network.ledger.transaction("transfer", name, {"to": "receiver", "amount": 1})
                    item = ledger.envelope(tx, wallet.sign_message(backend, keys[name], ledger.tx_message(tx)))
                    pending.append((network.root / seats[index % validators], item))
                for index, name in enumerate(sponsors):
                    account = registrations[wave * sponsorships + index]
                    tx = network.ledger.transaction("sponsor_account", name,
                        {"account": account, "policy": policy(account), "amount": 1})
                    item = ledger.envelope(tx, wallet.sign_message(backend, keys[name], ledger.tx_message(tx)),
                        proof=wallet.sign_message(backend, keys[account], ledger.proof_message(tx)))
                    pending.append((network.root / seats[(senders + index) % validators], item))
                expected = {transaction_id(item) for _, item in pending}
                start = monotonic_ns()
                # The operator-local intake journal serializes writers per peer.
                # Exercise parallel peers without losing a client's pending intent on lock contention.
                jobs = [intake.submit(offer, pending[index::validators]) for index in range(validators)]
                backpressure += sum(job.result() for job in jobs)
                while expected:
                    if len(lengths) >= transfer_count + sponsor_count:
                        raise RuntimeError("progress failed to consume the offered load")
                    sealed = network.collect(network.ledger.height + 1, seats, allow_ahead=True)
                    matched = {transaction_id(item) for item in sealed["native_block"]["body"]["transactions"]}
                    if not matched or not matched <= expected:
                        raise RuntimeError("unexpected certified payment under the configured load")
                    elapsed_ns = monotonic_ns() - start
                    latencies.extend([(elapsed_ns + 999_999) // 1_000_000] * len(matched))
                    lengths.append(len(matched))
                    sizes.append(len(canonical(sealed)))
                    expected -= matched
                duration_ns += elapsed_ns
            balances = network.ledger.state["accounts"]
            if balances["receiver"]["balance"] != transfer_count:
                raise RuntimeError("certified receiver balance differs from the offered load")
            if any(balances[name]["balance"] != 1 for name in registrations):
                raise RuntimeError("certified sponsorship balances differ from the offered load")
            if balances["treasury"]["balance"] != transfer_count * 2 + sponsor_count * 3:
                raise RuntimeError("certified fee accounting differs from the offered load")
    latencies.sort()
    return {"profile": "sustained-batched" if batched else "sustained-single-intent",
            "validators": validators, "concurrent_senders": senders, "waves": waves,
            "certified_transfers": transfer_count, "certified_sponsorships": sponsor_count, "transactions_per_block": lengths,
            "backpressure_retries": backpressure, "minimum_funded_accounts_at_wave_start": minimum_funded_accounts,
            "measured_duration_ns": duration_ns,
            "peak_seal_bytes": max(sizes), "p95_observed_finality_ms": latencies[math.ceil(len(latencies) * .95) - 1],
            "observed_transfers_per_minute": round(60_000_000_000 * transfer_count / duration_ns, 2),
            "observed_sponsorships_per_minute": round(60_000_000_000 * sponsor_count / duration_ns, 2),
            "valueless": True, "scope": "One administrator and one host. Actual mTLS peers and signed native finality."}


def assess(requirements, measurement):
    fields = {"funded_accounts", "concurrent_senders", "peak_transfers_per_minute", "peak_sponsorships_per_minute",
              "p95_finality_ms", "validator_count"}
    ledger._object(requirements, fields, "intended launch workload")
    for name, value in requirements.items():
        ledger._integer(value, 0 if name == "peak_sponsorships_per_minute" else 1, label=name)
    if requirements["validator_count"] not in (4, 7):
        raise ValueError("choose a four- or seven-validator launch")
    duration = measurement.get("measured_duration_ns")
    def covers_rate(count_field, requirement):
        if requirements[requirement] == 0:
            return True
        count = measurement.get(count_field)
        return (type(duration) is int and duration > 0 and type(count) is int and count >= 0
                and count * 60_000_000_000 >= requirements[requirement] * duration)

    population = measurement.get("minimum_funded_accounts_at_wave_start")
    checks = {
        "within_protocol_account_capacity": requirements["funded_accounts"] <= ledger.state_pages.MAX_ACCOUNTS,
        "measured_at_requested_funded_population": (type(population) is int and population >= requirements["funded_accounts"]),
        "measured_at_requested_validator_count": requirements["validator_count"] == measurement["validators"],
        "measured_at_requested_sender_concurrency": requirements["concurrent_senders"] <= measurement["concurrent_senders"],
        "observed_transfer_rate_met": covers_rate("certified_transfers", "peak_transfers_per_minute"),
        "observed_finality_met": requirements["p95_finality_ms"] >= measurement["p95_observed_finality_ms"],
        "sponsorship_mix_covered": covers_rate("certified_sponsorships", "peak_sponsorships_per_minute"),
    }
    return {"requirements": requirements, "checks": checks, "local_screen_met": all(checks.values()),
            "independent_launch_capacity": "requires production topology and a sustained mixed-workload trial"}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--validators", type=int, choices=(4, 7), required=True)
    parser.add_argument("--concurrent-senders", type=int, required=True)
    parser.add_argument("--waves", type=int, required=True)
    parser.add_argument("--sponsorships-per-wave", type=int, default=0)
    parser.add_argument("--workload", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    capacity = ledger.state_pages.MAX_ACCOUNTS - 2
    ledger._integer(args.concurrent_senders, 2, capacity, "simultaneous fixture senders")
    ledger._integer(args.waves, 1, 50, "load waves")
    ledger._integer(args.sponsorships_per_wave, 0, (capacity - args.concurrent_senders) // (args.waves + 1),
                    "fixture sponsorships per wave")
    report = {variant: run(validators=args.validators, senders=args.concurrent_senders, waves=args.waves,
                           batched=(variant == "batched"), sponsorships=args.sponsorships_per_wave)
              for variant in ("single", "batched")}
    if args.workload:
        report["launch_screen"] = assess(wallet.read_json(args.workload), report["batched"])
    else:
        report["launch_screen"] = "Awaiting the intended launch workload. Measurements are controls."
    # Canonical protocol JSON disallows floats. Keep displayed rates as decimal text.
    for variant in ("single", "batched"):
        for kind in ("transfers", "sponsorships"):
            field = f"observed_{kind}_per_minute"
            report[variant][field] = str(report[variant][field])
    wallet.write_json(args.output, report)
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
