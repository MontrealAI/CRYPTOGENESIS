"""Measure a below-quorum halt and keyless recovery on disposable TEST peers."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import platform
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.diagnostic_review import NO_AUTHORITY
from cryptogenesis.node import Store
from cryptogenesis.research_storage import read_bounded

from .consensus_scale_ramp import SUPPLY, checkpoint, source_identity, verify_block
from .live_admission import GOVERNED_ROUND_WAIT, submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, restore, seal_reader
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


ROLES = tuple(f"validator-{i:02}" for i in range(1, 5))
GOVERNORS = tuple(f"governor-{i:02}" for i in range(1, 5))
TEST_ASSET = {"symbol": "TEST", "decimals": 0}
TRANSFER = 7
MINIMUM_HOLD = GOVERNED_ROUND_WAIT + 0.5
INTAKE_DOMAIN = "unified-live-transfer-v1"
SEAL_FILES = tuple(f"seals/{height:08}.json" for height in (1, 2))
PUBLIC_FILES = ("genesis.json", *SEAL_FILES)
SCOPE = "one host; loopback mTLS; disposable valueless TEST; no independent review claimed"
REVIEW = {
    "review_status": "awaiting-independent-review", "promotion_authority": False,
    "reward_authority": False, "financial_activation": False, **NO_AUTHORITY,
}


def _hashes(directory):
    return {name: sha256(read_bounded(directory / name, MAX_BYTES)).hexdigest() for name in PUBLIC_FILES}


def _certify(network, output, intent, peers):
    parent = network.ledger
    seal = network.collect(parent.height + 1, peers)
    verify_block(seal, parent, network.ledger, intent)
    wallet.write_json(output / SEAL_FILES[parent.height], seal)
    return len(canonical(seal))


def _offer(network, keys):
    chain = network.ledger
    body = chain.transaction("transfer", "alice", {"to": "bob", "amount": TRANSFER})
    intent = ledger.envelope(body, wallet.sign_message(chain.crypto, keys["alice"], ledger.tx_message(body)))
    result = submit(network.root / ROLES[0], intent, standard=True)
    require(result["accepted"] and result["id"] == digest(INTAKE_DOMAIN, intent), "exact TEST intent did not queue")
    return intent


def run(output):
    source, tree = source_identity()
    crypto = StandardCrypto()
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in ("alice", "bob", *ROLES, *GOVERNORS)}
    allocations = {name: {"balance": amount, "policy": ledger.make_policy(keys[name].values())}
                   for name, amount in (("alice", SUPPLY), ("bob", 0))}
    genesis = ledger.make_genesis(
        allocations, {role: ledger.make_policy(keys[role].values()) for role in ROLES},
        "SOVEREIGN signer availability TEST", pq_only=True, native_asset=TEST_ASSET,
        native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={role: ledger.make_policy(keys[role].values()) for role in GOVERNORS},
    )
    chain = StandardNativeLedger(genesis, crypto)
    require(chain.validator_count == 4 and chain.quorum == 3, "unexpected TEST roster or quorum")
    output.mkdir(mode=0o700)
    (output / "seals").mkdir(mode=0o700)
    wallet.write_json(output / "genesis.json", genesis)
    started = monotonic()
    with TemporaryDirectory(prefix="signer-availability-test-") as private:
        voted, held = ROLES[:3], ROLES[:2]
        with LiveNetwork(Path(private), chain, {role: keys[role] for role in ROLES}, tls=True) as network:
            network.start(voted)
            before = monotonic()
            first = _offer(network, keys)
            first_bytes = _certify(network, output, first, voted)
            control_ms = elapsed_ms(before)
            first_checkpoint = checkpoint(network.ledger)

            network.stop(voted[-1])
            pending = _offer(network, keys)
            polls = 0
            held_since = monotonic()
            while monotonic() - held_since < MINIMUM_HOLD:
                states = [network.status(role, first_checkpoint["height"]) for role in held]
                require(all(item["active"] and item["height"] == first_checkpoint["height"]
                            and item["tip"] == first_checkpoint["tip"] for item in states),
                        "a TEST peer advanced below the enrolled quorum")
                polls += 1
                sleep(0.15)
            held_ms = elapsed_ms(held_since)

            before = monotonic()
            network.start((voted[-1],))
            restart_ms = elapsed_ms(before)
            next_bytes = _certify(network, output, pending, voted)
            resume_ms = elapsed_ms(before)
            terminal = checkpoint(network.ledger)
            network.start((ROLES[-1],))
            require(network.status(ROLES[-1], terminal["height"])["tip"] == terminal["tip"],
                    "the fourth enrolled TEST signer could not replay the same terminal checkpoint")
    require(source_identity() == (source, tree), "the TEST source changed during the experiment")
    runtime = {"python": platform.python_version(), "machine": platform.machine(),
               "openssl": check_output(["openssl", "version"], text=True).strip()}
    report = {
        "schema": "sovereign.test-signer-availability.v1", "scope": SCOPE,
        "source": source, "tree": tree, "runtime": runtime,
        "native_asset": TEST_ASSET, "supply": SUPPLY, "enrolled_signers": 4, "quorum": 3,
        "signing_algorithms": sorted(ledger.PQ_ONLY_ALGORITHMS),
        "control": {"signers": 3, "submit_to_certified_ms": control_ms, "seal_bytes": first_bytes,
                    "checkpoint": first_checkpoint},
        "halt": {"signers": 2, "minimum_ms": round(MINIMUM_HOLD * 1000),
                 "elapsed_ms": held_ms, "checks": polls, "certified_blocks": 0,
                 "queued_transaction": digest(INTAKE_DOMAIN, pending)},
        "resume": {"signers": 3, "restart_ms": restart_ms, "restart_to_certified_ms": resume_ms,
                   "seal_bytes": next_bytes, "certified_transaction": digest(INTAKE_DOMAIN, pending)},
        "terminal": terminal, "wall_ms": elapsed_ms(started), "files": _hashes(output), **REVIEW,
    }
    wallet.write_json(output / "report.json", report)
    return sha256(read_bounded(output / "report.json", MAX_BYTES)).hexdigest()


def replay(output, report_sha256, destination):
    started = monotonic()
    raw = read_bounded(output / "report.json", MAX_BYTES)
    require(sha256(raw).hexdigest() == report_sha256, "TEST report differs from its retained pin")
    report = loads(raw)
    require(source_identity() == (report["source"], report["tree"]), "TEST replay requires the exact source and tree")
    require(all(report[key] == value for key, value in REVIEW.items()), "TEST evidence carries an authority claim")
    require({path.name for path in output.iterdir()} == {"genesis.json", "report.json", "seals"}
            and not (output / "seals").is_symlink()
            and {path.name for path in (output / "seals").iterdir()} == {Path(name).name for name in SEAL_FILES}
            and report["files"] == _hashes(output), "TEST recovery bundle differs from the pinned public inventory")
    genesis = wallet.read_json(output / "genesis.json")
    require(genesis.keys() == {"accounts", "validators", "governors", "protocol", "name", "retirement_rule",
                               "launch_profile", "native_asset", "round_protocol", "validator_membership"}
            and genesis["native_asset"] == TEST_ASSET,
            "TEST recovery requires the isolated valueless profile")
    pin = report["terminal"]
    require(pin["height"] == 2, "the retained TEST checkpoint must end at the second certificate")
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(output / "seals"))) as history:
        restore(history, pin["height"], pin["tip"], destination)
        transactions = [block["body"]["transactions"] for block in history.blocks]
        require(all(len(batch) == 1 for batch in transactions)
                and digest(INTAKE_DOMAIN, transactions[-1][0]) == report["halt"]["queued_transaction"]
                == report["resume"]["certified_transaction"], "the keyless history did not settle the queued TEST intent")
    with closing(Store(destination, genesis)) as store:
        chain = store.ledger
        balances = {name: item["balance"] for name, item in chain.state["accounts"].items()}
        require(store._pinned_validator is None and checkpoint(chain) == pin
                and chain.quorum == 3 and chain.validator_count == 4
                and balances == {"alice": SUPPLY - 2 * TRANSFER, "bob": 2 * TRANSFER},
                "the keyless TEST reader disagrees with the pinned checkpoint or opening supply")
    return {"schema": "sovereign.test-signer-availability-replay.v1", "source": report["source"], "tree": report["tree"],
            "report_sha256": report_sha256, "keyless": True, "balances": balances, "checkpoint": pin,
            "elapsed_ms": elapsed_ms(started), **REVIEW}


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    producer = commands.add_parser("run")
    producer.add_argument("output", type=Path)
    reader = commands.add_parser("replay")
    reader.add_argument("output", type=Path)
    reader.add_argument("--report-sha256", required=True)
    reader.add_argument("--restore", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "run":
        print(run(args.output))
    else:
        print(canonical(replay(args.output, args.report_sha256, args.restore)).decode("ascii"))


if __name__ == "__main__":
    main()
