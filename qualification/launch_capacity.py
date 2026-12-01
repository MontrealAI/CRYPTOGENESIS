"""Measure native capacity under identical valueless loads and assess an explicit launch workload."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def run(*, validators, senders, waves, batched):
    seats = tuple(f"validator-{n}" for n in range(validators))
    governors = tuple(f"governor-{n}" for n in range(validators))
    accounts = tuple(f"sender-{n}" for n in range(senders))
    identities = ("receiver", "treasury", *accounts, *seats, *governors)
    backend = StandardCrypto()
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in identities}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {name: {"balance": 10_000 if name in accounts else 0, "policy": policy(name)}
         for name in ("receiver", "treasury", *accounts)},
        {name: policy(name) for name in seats}, "SOVEREIGN valueless capacity measurement",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policy(name) for name in governors},
        native_fees={"collector": "treasury", "transfer": 2, "registration": 3},
        native_batch={"max_transfers": senders, "collect_ms": 2_400} if batched else None,
    )
    chain = StandardNativeLedger(genesis, backend)
    sizes, latencies, lengths = [], [], []
    duration = 0
    with TemporaryDirectory(prefix="sov-capacity-") as root, ThreadPoolExecutor(max_workers=validators) as intake:
        with LiveNetwork(Path(root) / "peers", chain, {name: keys[name] for name in seats}, tls=True) as network:
            network.start(seats)
            for _ in range(waves):
                pending = []
                for index, name in enumerate(accounts):
                    tx = network.ledger.transaction("transfer", name, {"to": "receiver", "amount": 1})
                    item = ledger.envelope(tx, wallet.sign_message(backend, keys[name], ledger.tx_message(tx)))
                    pending.append((network.root / seats[index % validators], item))
                expected = {transaction_id(item) for _, item in pending}
                start = monotonic()
                jobs = [intake.submit(submit, role, item, standard=True) for role, item in pending]
                if not all(job.result()["accepted"] for job in jobs):
                    raise RuntimeError("at least one controlled load transaction was refused")
                while expected:
                    if len(lengths) >= senders * waves:
                        raise RuntimeError("progress failed to consume the offered load")
                    sealed = network.collect(network.ledger.height + 1, seats)
                    matched = {transaction_id(item) for item in sealed["native_block"]["body"]["transactions"]}
                    if not matched or not matched <= expected:
                        raise RuntimeError("unexpected certified payment under the configured load")
                    elapsed = monotonic() - start
                    latencies.extend([round(elapsed * 1000)] * len(matched))
                    lengths.append(len(matched))
                    sizes.append(len(canonical(sealed)))
                    expected -= matched
                duration += elapsed
            if network.ledger.state["accounts"]["receiver"]["balance"] != senders * waves:
                raise RuntimeError("certified receiver balance differs from the offered load")
            if network.ledger.state["accounts"]["treasury"]["balance"] != senders * waves * 2:
                raise RuntimeError("certified fee accounting differs from the offered load")
    latencies.sort()
    return {"profile": "sustained-batched" if batched else "sustained-single-intent",
            "validators": validators, "concurrent_senders": senders, "waves": waves,
            "certified_transfers": senders * waves, "transactions_per_block": lengths,
            "peak_seal_bytes": max(sizes), "p95_observed_finality_ms": latencies[math.ceil(len(latencies) * .95) - 1],
            "observed_transfers_per_minute": round(60 * senders * waves / duration, 2),
            "valueless": True, "scope": "One administrator and one host. Actual mTLS peers and signed native finality."}


def assess(requirements, measurement):
    fields = {"funded_accounts", "concurrent_senders", "peak_transfers_per_minute", "peak_sponsorships_per_minute",
              "p95_finality_ms", "validator_count"}
    ledger._object(requirements, fields, "intended launch workload")
    for name, value in requirements.items():
        ledger._integer(value, 0 if name == "peak_sponsorships_per_minute" else 1, label=name)
    if requirements["validator_count"] not in (4, 7):
        raise ValueError("choose a four- or seven-validator launch")
    checks = {
        "within_protocol_account_capacity": requirements["funded_accounts"] <= ledger.state_pages.MAX_ACCOUNTS,
        "measured_at_requested_validator_count": requirements["validator_count"] == measurement["validators"],
        "measured_at_requested_sender_concurrency": requirements["concurrent_senders"] <= measurement["concurrent_senders"],
        "observed_transfer_rate_met": requirements["peak_transfers_per_minute"] <= measurement["observed_transfers_per_minute"],
        "observed_finality_met": requirements["p95_finality_ms"] >= measurement["p95_observed_finality_ms"],
        "sponsorship_mix_covered": requirements["peak_sponsorships_per_minute"] == 0,
    }
    return {"requirements": requirements, "checks": checks, "local_screen_met": all(checks.values()),
            "independent_launch_capacity": "requires production topology and a sustained mixed-workload trial"}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--validators", type=int, choices=(4, 7), required=True)
    parser.add_argument("--concurrent-senders", type=int, required=True)
    parser.add_argument("--waves", type=int, required=True)
    parser.add_argument("--workload", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    ledger._integer(args.concurrent_senders, 2, args.validators, "simultaneous fixture senders")
    ledger._integer(args.waves, 1, 50, "load waves")
    report = {variant: run(validators=args.validators, senders=args.concurrent_senders, waves=args.waves,
                           batched=(variant == "batched")) for variant in ("single", "batched")}
    if args.workload:
        report["launch_screen"] = assess(wallet.read_json(args.workload), report["batched"])
    else:
        report["launch_screen"] = "Awaiting the intended launch workload. Measurements are controls."
    # Canonical protocol JSON disallows floats. Keep displayed rates as decimal text.
    for variant in ("single", "batched"):
        report[variant]["observed_transfers_per_minute"] = str(report[variant]["observed_transfers_per_minute"])
    wallet.write_json(args.output, report)
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
