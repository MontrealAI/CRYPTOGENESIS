"""Build a distinct, signed TEST-only transfer chain and compare keyless verifiers."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.wallet_journey import SealingFixture
from qualification.agijobmanager_head_to_head.native_lifecycle import elapsed_resources, process_resources

from profile_replay import Profile


PROFILES = ("stock", "evp")
VALIDATORS = tuple(f"validator-{seat}" for seat in range(4))
GOVERNORS = tuple(f"governor-{seat}" for seat in range(4))
AMOUNTS = (1, 17, 140, 2, 56, 190, 33, 4, 57, 21, 81, 23)
FUNDING = 1_000


def build(folder):
    folder.mkdir()
    seals = folder / "seals"
    seals.mkdir()
    stock = StandardCrypto()
    keys = {name: wallet.new_keys(stock, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*VALIDATORS, *GOVERNORS, "source", "recipient")}
    policies = {name: ledger.make_policy(pair.values()) for name, pair in keys.items()}
    genesis = ledger.make_genesis(
        {"source": {"balance": FUNDING, "policy": policies["source"]},
         "recipient": {"balance": 0, "policy": policies["recipient"]}},
        {name: policies[name] for name in VALIDATORS},
        name="SOVEREIGN acceleration isolated transfer control",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policies[name] for name in GOVERNORS})
    wallet.write_json(folder / "genesis.json", genesis)
    initial = NativeHistory(genesis, ledger.Ledger(genesis, stock).chain_id, seal_reader(seals), backend=stock)
    fixture = SealingFixture(initial.ledger, VALIDATORS, keys)
    profile = Profile()
    with ExitStack() as stack:
        profile.run(stack)
        profile.phase = "sign-and-seal"
        for owner, name, label in (
            (OpenSSLCrypto, "sign", "pq.sign"),
            (wallet, "sign_message", "signature-bundle"),
            (wallet, "write_json", "storage.seal-write"),
            (ledger.Ledger, "prepare_block", "block.prepare"),
        ):
            stack.enter_context(profile.observe(owner, name, label))
        tick, resource_at = perf_counter_ns(), process_resources()
        for index, amount in enumerate(AMOUNTS, 1):
            body = fixture.ledger.transaction("transfer", "source", {"to": "recipient", "amount": amount})
            packet = ledger.envelope(body, wallet.sign_message(stock, keys["source"], ledger.tx_message(body)))
            fixture.include(packet)
            wallet.write_json(seals / f"{index:08d}.json", fixture.seals.pop())
        used = elapsed_resources(tick, resource_at)
    checkpoint = state_head(fixture.ledger)
    wallet.write_json(folder / "terminal.json", checkpoint)
    return {"sign_and_seal": used, **profile.results()}


def replay(folder, libcrypto, repetitions, destination):
    genesis = wallet.read_json(folder / "genesis.json")
    pin = wallet.read_json(folder / "terminal.json")
    read = seal_reader(folder / "seals")
    rows = []
    for number in range(repetitions):
        for label in PROFILES if number % 2 == 0 else PROFILES[::-1]:
            tick, resource_at = perf_counter_ns(), process_resources()
            crypto = StandardCrypto() if label == "stock" else StandardCrypto(memory_library=libcrypto)
            with closing(NativeHistory(genesis, pin["chain_id"], read, retain_blocks=False, backend=crypto)) as history:
                history.advance(pin["height"], pin["block_id"])
                check_terminal(history.ledger, pin)
            rows.append({"round": number + 1, "backend": label, **elapsed_resources(tick, resource_at)})
    restore_rows = {}
    for label in PROFILES:
        crypto = StandardCrypto() if label == "stock" else StandardCrypto(memory_library=libcrypto)
        tick, resource_at = perf_counter_ns(), process_resources()
        with closing(NativeHistory(genesis, pin["chain_id"], read, retain_blocks=False, backend=crypto)) as history:
            restore(history, pin["height"], pin["block_id"], destination / label)
            check_terminal(history.ledger, pin)
        restore_rows[label] = elapsed_resources(tick, resource_at)
    return {"terminal": pin, "samples": rows, "restoration": restore_rows,
            "median_ns": {label: median(row["elapsed_ns"] for row in rows if row["backend"] == label)
                          for label in PROFILES},
            "negative_controls": negative_controls(genesis, pin, read, libcrypto)}


def check_terminal(result, pin):
    accounts = result.state["accounts"]
    if (state_head(result) != pin or accounts["recipient"]["balance"] != sum(AMOUNTS)
            or accounts["source"]["balance"] != FUNDING - sum(AMOUNTS)
            or accounts["source"]["nonce"] != len(AMOUNTS)):
        raise ValueError("transfer ownership, balance, nonce or checkpoint differs")


def negative_controls(genesis, pin, read, libcrypto):
    first_tip = ledger.block_id(read(1)["native_block"]["body"])
    def remove_signer(auth):
        auth.pop(sorted(auth)[0])

    def remove_family(auth):
        signatures = auth[sorted(auth)[0]]
        signatures.pop("ml-dsa-65")

    def edit_precommits(seal):
        remove_signer(seal["precommits"]["signatures"])

    def edit_certificate(seal):
        remove_family(seal["native_block"]["certificate"])

    def edit_body(seal):
        seal["native_block"]["body"]["state_root"] = "0" * len(seal["native_block"]["body"]["state_root"])

    report = {}
    for name, edit in (("insufficient_precommits", edit_precommits),
                       ("missing_pq_family", edit_certificate), ("modified_state_root", edit_body)):
        report[name] = {}
        for label in PROFILES:
            crypto = StandardCrypto() if label == "stock" else StandardCrypto(memory_library=libcrypto)

            def altered(height):
                value = deepcopy(read(height))
                if height == 1:
                    edit(value)
                return value

            with closing(NativeHistory(genesis, pin["chain_id"], altered, retain_blocks=False, backend=crypto)) as hist:
                try:
                    hist.advance(1, first_tip)
                except ledger.LedgerError as error:
                    if hist.ledger.height != 0 or str(error) == "verified native history differs from the required terminal commitment":
                        raise
                    report[name][label] = str(error)
                else:
                    raise ValueError(f"failed to refuse {name} under {label}")
    if not all(row["stock"] == row["evp"] for row in report.values()):
        raise ValueError("backend decisions or rejection reasons differ")
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=5, choices=range(1, 21))
    args = parser.parse_args()
    args.directory.mkdir()
    chain = args.directory / "public"
    preparation = build(chain)
    destination = args.directory / "fresh-restorations"
    destination.mkdir()
    result = replay(chain, args.libcrypto.resolve(strict=True), args.repetitions, destination)
    report = {"schema": "sovereign.acceleration-transfer-control/v1",
              "scope": "fresh 12-certificate valueless transfers; common administration; no EVM or network peers",
              "amounts": AMOUNTS, "public_genesis_sha256": sha256(canonical(wallet.read_json(chain / "genesis.json"))).hexdigest(),
              "producer": preparation, **result}
    with (args.directory / "results.json").open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"median_ns": result["median_ns"], "negative_controls": result["negative_controls"]}))


if __name__ == "__main__":
    main()
