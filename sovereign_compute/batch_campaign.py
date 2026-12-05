"""Compare certified single-action settlement with explicitly ordered native batches."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import Follower, page_name
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

from . import native
from .native_campaign import AS_OF, _snapshot


COUNT = 4
REWARD = 15
SPEC = digest("batch-campaign-acceptance-v1", "Verify one frozen certificate route per Job.")
PLAN = Path(__file__).with_name("batch-plan.json")


def material(crypto=None, *, key_for=None):
    crypto = StandardCrypto() if crypto is None else crypto
    validators = tuple(f"validator-{i}" for i in range(COUNT))
    governors = tuple(f"governor-{i}" for i in range(COUNT))
    commission_roles = [f"{role}-{index}" for role in ("sponsor", "worker", "reviewer") for index in range(COUNT)]
    accounts = (*commission_roles, "arbiter", "collector")
    if key_for is None:
        def key_for(name):
            return wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
    keys = {name: key_for(name) for name in (*validators, *governors, *accounts)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    base = ledger.make_genesis(
        {name: {"balance": 20000 if name != "collector" else 0, "policy": policy(name)} for name in accounts},
        {name: policy(name) for name in validators}, "SOVEREIGN Compute qualification",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={name: policy(name) for name in governors},
        native_fees={"collector": "collector", "registration": 3, "transfer": 2},
    )
    return crypto, validators, keys, base


def commands(phase, index, genesis):
    job = f"verification-{index}"
    common = {"job": job, "spec": SPEC}
    # Evidence references role public policies from the actual signed genesis.
    evidence = digest("batch-campaign-genesis-evidence-v1", genesis["validators"][f"validator-{index}"])
    verdict = digest("batch-campaign-local-verdict-v1", evidence)
    if phase == "job_commission":
        return f"sponsor-{index}", {**common, "worker": f"worker-{index}", "reviewer": f"reviewer-{index}",
                                     "arbiter": "arbiter", "amount": REWARD, "expires": 250}
    if phase == "job_submit":
        return f"worker-{index}", {**common, "evidence": evidence}
    if phase == "job_review":
        return f"reviewer-{index}", {**common, "evidence": evidence, "verdict": verdict, "approve": True}
    if phase == "job_accept":
        return f"sponsor-{index}", {**common, "evidence": evidence, "verdict": verdict}
    if phase == "job_settle":
        return f"worker-{index}", {"job": job}
    raise ValueError("unknown workload phase")


PHASES = ("job_commission", "job_submit", "job_review", "job_accept", "job_settle")


def run_arm(output, selected, crypto, validators, keys, base):
    output.mkdir()
    (output / "seals").mkdir()
    compute = {"profile": native.BATCH_PROFILE if selected else native.PROFILE, "base_fee": 3, "fuel_price": 1}
    if selected:
        compute.update(batch={"actions": COUNT, "bytes": ledger.MAX_NATIVE_BATCH_BYTES, "fuel": native.MAX_FUEL,
                              "collect_ms": 1000},
                       storage={"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE})
    genesis = {**base, "native_compute": compute}
    initial = StandardNativeLedger(genesis, crypto)
    wallet.write_json(output / "genesis.json", genesis)
    start = monotonic()
    usage = getrusage(RUSAGE_CHILDREN)
    wire = 0
    trace = []
    with TemporaryDirectory() as scratch, LiveNetwork(
            Path(scratch) / "peers", initial, {name: keys[name] for name in validators}, tls=True,
            governed=True) as peers, ThreadPoolExecutor(max_workers=COUNT) as producers:
        peers.start(validators)
        for phase in PHASES:
            started = monotonic()
            pending = {}
            for index in range(COUNT):
                actor, inputs = commands(phase, index, genesis)
                payload = {"action": phase, "input": inputs}
                if selected:
                    payload["batch"] = True
                body = peers.ledger.transaction("compute", actor, payload)
                envelope = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
                wire += len(canonical(envelope))
                pending[actor] = envelope
            offered = [producers.submit(submit, peers.root / validators[index], item, standard=True)
                       for index, item in enumerate(pending.values())]
            for future in offered:
                response = future.result()
                if response.get("accepted") is not True:
                    raise AssertionError(response)
            start_height = peers.ledger.height
            sizes = []
            while pending:
                height = peers.ledger.height + 1
                seal = peers.collect(height, validators, allow_ahead=True)
                wallet.write_json(output / "seals" / f"{height:08}.json", seal)
                transactions = seal["native_block"]["body"]["transactions"]
                for item in transactions:
                    if item != pending.pop(item["body"]["actor"]):
                        raise AssertionError("certificate contains different input bytes")
                sizes.append(len(canonical(seal)))
            trace.append({"phase": phase, "elapsed_ms": round((monotonic() - started) * 1000),
                          "height_range": [start_height + 1, peers.ledger.height], "seal_bytes": sizes})
        final = peers.ledger
    elapsed = round((monotonic() - start) * 1000)
    end = getrusage(RUSAGE_CHILDREN)
    report = {"chain_id": final.chain_id, "tip": final.tip, "root": final.state_commitment(), "height": final.height,
              "envelope_bytes": wire, "elapsed_ms": elapsed, "trace": trace,
              "child_cpu_ms": round(1000 * (end.ru_utime + end.ru_stime - usage.ru_utime - usage.ru_stime)),
              "settlements": final.state["compute"]["jobs"],
              "balances": {name: entry["balance"] for name, entry in final.state["accounts"].items()}}
    if any(item["status"] != "settled" or item["amount"] != REWARD or item["escrow"] != 0
           for item in report["settlements"].values()):
        raise AssertionError("incorrect final escrow outcomes")
    if selected:
        report["witness_pin"] = _snapshot(final, peers.seals, output)
    wallet.write_json(output / "report.json", report)
    return report


def replay_arm(folder):
    report = wallet.read_json(folder / "report.json")
    history = NativeHistory(wallet.read_json(folder / "genesis.json"), report["chain_id"],
                            seal_reader(folder / "seals"))
    current, blocks = history.advance(report["height"], report["tip"])
    if (current.state_commitment() != report["root"] or current.state["compute"]["jobs"] != report["settlements"]
            or sum(len(block["body"]["transactions"]) for block in blocks) != COUNT * len(PHASES)):
        raise AssertionError("replay disagrees with the certified workload")
    if "witness_pin" in report:
        policy = wallet.read_json(folder / "witness-policy.json")
        bundle = wallet.read_json(folder / "checkpoint.json")
        manifest = wallet.read_json(folder / "snapshot/manifest.json")

        def fetch(commitment):
            return wallet.read_json(folder / "snapshot/pages" / page_name(commitment))

        with TemporaryDirectory() as scratch:
            with Follower(Path(scratch) / "observer", current.genesis, current.chain_id,
                          policy, report["witness_pin"]) as follower:
                follower.bootstrap(bundle, manifest, fetch, at_unix=AS_OF)
                if follower.ledger.tip != current.tip or follower.ledger.state != current.state:
                    raise AssertionError("pooled checkpoint did not recover the exact certified state")
    return report


def check(single, batch):
    if single["height"] != COUNT * len(PHASES) or batch["height"] >= single["height"]:
        raise AssertionError("the two profiles did not exercise different block packing")
    if single["balances"] != batch["balances"] or single["settlements"] != batch["settlements"]:
        raise AssertionError("ordered batching changed economic outcomes")
    return {name: {"blocks": item["height"], "envelope_bytes": item["envelope_bytes"],
                   "seal_bytes": sum(sum(step["seal_bytes"]) for step in item["trace"]),
                   "elapsed_ms": item["elapsed_ms"], "child_cpu_ms": item["child_cpu_ms"], "root": item["root"]}
            for name, item in (("single", single), ("batch", batch))}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    single, batch = (args.output / name for name in ("single", "batch"))
    if args.action == "run":
        args.output.mkdir()
        wallet.write_json(args.output / "plan.json", wallet.read_json(PLAN))
        inputs = material()
        # Read the plan before generating any signatures or measurements.
        run_arm(single, False, *inputs)
        run_arm(batch, True, *inputs)
    results = check(replay_arm(single), replay_arm(batch))
    if args.action == "run":
        wallet.write_json(args.output / "comparison.json", results)
    print(canonical(results).decode("ascii"))


if __name__ == "__main__":
    main()
